from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import BundleItem, Product, StockLog


class StockUnavailableError(Exception):
    pass


async def bundle_components(
    session: AsyncSession, bundle_id: int, quantity: Decimal
) -> list[tuple[Product, Decimal]]:
    rows = await session.execute(
        select(Product, BundleItem.quantity)
        .join(BundleItem, BundleItem.component_id == Product.id)
        .where(BundleItem.bundle_id == bundle_id)
    )
    components = [
        (product, Decimal(per_bundle) * quantity)
        for product, per_bundle in rows
    ]
    if not components:
        raise StockUnavailableError("В комплекте не настроен состав")
    return components


async def reserve_product(
    session: AsyncSession,
    product: Product,
    quantity: Decimal,
) -> list[tuple[int, Decimal]]:
    if product.is_service:
        return []
    components = (
        await bundle_components(session, product.id, quantity)
        if product.is_bundle
        else [(product, quantity)]
    )
    reserved: list[tuple[int, Decimal]] = []
    for component, required in components:
        if component.is_service:
            continue
        available = Decimal(component.stock_quantity) - Decimal(
            component.reserved_quantity
        )
        if component.availability == "preorder" and available < required:
            continue
        result = await session.execute(
            update(Product)
            .where(
                Product.id == component.id,
                Product.stock_quantity - Product.reserved_quantity >= required,
            )
            .values(reserved_quantity=Product.reserved_quantity + required)
            .returning(Product.id)
        )
        if result.scalar_one_or_none() is None:
            raise StockUnavailableError(
                f"Недостаточно остатка товара {component.sku}: требуется {required}"
            )
        reserved.append((component.id, required))
    return reserved


async def release_order_reservations(
    session: AsyncSession,
    order_id: int,
    items: list[tuple[Product, Decimal]],
) -> None:
    for product, quantity in items:
        if product.is_service:
            continue
        components = (
            await bundle_components(session, product.id, quantity)
            if product.is_bundle
            else [(product, quantity)]
        )
        for component, required in components:
            if (
                component.availability == "preorder"
                and Decimal(component.reserved_quantity) < required
            ):
                continue
            result = await session.execute(
                update(Product)
                .where(
                    Product.id == component.id,
                    Product.reserved_quantity >= required,
                )
                .values(reserved_quantity=Product.reserved_quantity - required)
                .returning(Product.id, Product.stock_quantity)
            )
            row = result.one_or_none()
            if row is None:
                raise StockUnavailableError(
                    f"Нарушен резерв товара {component.sku}; требуется ручная сверка"
                )
            session.add(
                StockLog(
                    product_id=component.id,
                    change_amount=Decimal("0"),
                    balance_after=Decimal(row.stock_quantity),
                    reason="order_cancel",
                    order_id=order_id,
                    comment="Освобождение резерва при отмене заказа",
                )
            )


async def consume_order_stock(
    session: AsyncSession,
    order_id: int,
    items: list[tuple[Product, Decimal]],
) -> None:
    for product, quantity in items:
        if product.is_service:
            continue
        components = (
            await bundle_components(session, product.id, quantity)
            if product.is_bundle
            else [(product, quantity)]
        )
        for component, required in components:
            if (
                component.availability == "preorder"
                and Decimal(component.reserved_quantity) < required
            ):
                continue
            result = await session.execute(
                update(Product)
                .where(
                    Product.id == component.id,
                    Product.stock_quantity >= required,
                    Product.reserved_quantity >= required,
                )
                .values(
                    stock_quantity=Product.stock_quantity - required,
                    reserved_quantity=Product.reserved_quantity - required,
                )
                .returning(Product.id, Product.stock_quantity)
            )
            row = result.one_or_none()
            if row is None:
                raise StockUnavailableError(
                    f"Не удалось списать зарезервированный товар {component.sku}"
                )
            session.add(
                StockLog(
                    product_id=component.id,
                    change_amount=-required,
                    balance_after=Decimal(row.stock_quantity),
                    reason="order",
                    order_id=order_id,
                    comment="Списание зарезервированного товара при оплате",
                )
            )


async def restore_consumed_order_stock(
    session: AsyncSession,
    order_id: int,
    items: list[tuple[Product, Decimal]],
) -> None:
    logs = await session.scalars(
        select(StockLog).where(
            StockLog.order_id == order_id,
            StockLog.reason == "order",
            StockLog.change_amount < 0,
        )
    )
    consumed = list(logs)
    for log in consumed:
        quantity = -Decimal(log.change_amount)
        result = await session.execute(
            update(Product)
            .where(Product.id == log.product_id)
            .values(stock_quantity=Product.stock_quantity + quantity)
            .returning(Product.id, Product.stock_quantity)
        )
        row = result.one_or_none()
        if row is None:
            raise StockUnavailableError(
                f"Не удалось вернуть товар ID {log.product_id} на склад"
            )
        session.add(
            StockLog(
                product_id=log.product_id,
                change_amount=quantity,
                balance_after=Decimal(row.stock_quantity),
                reason="order_cancel",
                order_id=order_id,
                comment="Возврат списанного товара при отмене оплаченного заказа",
            )
        )
