from __future__ import annotations

from decimal import Decimal, ROUND_FLOOR, ROUND_HALF_UP

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import BundleItem, PriceTier, Product
from app.pricing import calculate_vat_included, price_for_quantity
from app.schemas import CartLineOut, CartOut, CartRecalculateRequest


async def available_quantity(session: AsyncSession, product: Product) -> Decimal:
    if product.is_service:
        return Decimal("999999")
    if not product.is_bundle:
        return max(
            Decimal("0"),
            Decimal(product.stock_quantity) - Decimal(product.reserved_quantity),
        )
    result = await session.execute(
        select(Product, BundleItem.quantity)
        .join(BundleItem, BundleItem.component_id == Product.id)
        .where(BundleItem.bundle_id == product.id)
    )
    rows = list(result)
    if not rows:
        return Decimal("0")
    possible: list[Decimal] = []
    for component, required in rows:
        if component.is_service:
            continue
        balance = Decimal(component.stock_quantity) - Decimal(component.reserved_quantity)
        divisor = Decimal(required)
        possible.append((balance / divisor).to_integral_value(rounding=ROUND_FLOOR))
    return min(possible) if possible else Decimal("999999")


async def recalculate_cart(
    session: AsyncSession, request: CartRecalculateRequest
) -> CartOut:
    lines: list[CartLineOut] = []
    subtotal = 0
    vat_total = 0
    seen: set[int] = set()
    for item in request.items:
        if item.product_id in seen:
            raise ValueError("Повторяющиеся товары в корзине")
        seen.add(item.product_id)
        product = await session.get(Product, item.product_id)
        if product is None or not product.is_active:
            raise ValueError(f"Товар {item.product_id} не найден или выключен")
        tiers_result = await session.execute(
            select(PriceTier).where(PriceTier.product_id == product.id)
        )
        tiers = list(tiers_result.scalars())
        price = price_for_quantity(product, item.quantity, tiers)
        total = int((Decimal(price) * item.quantity).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        vat = calculate_vat_included(total, product.vat_rate)
        available = await available_quantity(session, product)
        warning = None
        if available < item.quantity and product.availability == "in_stock":
            warning = "Недостаточно товара в наличии"
        elif product.availability == "preorder":
            warning = product.lead_time_text or "Товар доступен под заказ"
        lines.append(
            CartLineOut(
                product_id=product.id,
                sku=product.sku,
                name=product.name,
                quantity=item.quantity,
                unit_price_kop=price,
                line_total_kop=total,
                vat_kop=vat,
                available_quantity=available,
                availability=product.availability,
                warning=warning,
            )
        )
        subtotal += total
        vat_total += vat
    return CartOut(
        items=lines,
        subtotal_kop=subtotal,
        vat_total_kop=vat_total,
        total_kop=subtotal,
    )
