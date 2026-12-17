from decimal import Decimal
import asyncio

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.models import Base, BundleItem, Category, Product
from app.services.stock import (
    StockUnavailableError,
    consume_order_stock,
    reserve_product,
    restore_consumed_order_stock,
)


@pytest.mark.asyncio
async def test_bundle_reservation_is_limited_by_components() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    async with sessions() as session:
        category = Category(name="Оборудование", slug="equipment-test")
        session.add(category)
        await session.flush()
        machine = Product(
            sku="EQP-T-001", category_id=category.id, name="Machine", slug="machine-t",
            price_kop=1000, units_per_pack=Decimal("1"), stock_quantity=Decimal("3"),
            reserved_quantity=Decimal("0"), is_active=True,
        )
        grinder = Product(
            sku="EQP-T-002", category_id=category.id, name="Grinder", slug="grinder-t",
            price_kop=1000, units_per_pack=Decimal("1"), stock_quantity=Decimal("5"),
            reserved_quantity=Decimal("0"), is_active=True,
        )
        bundle = Product(
            sku="SET-T-001", category_id=category.id, name="Bundle", slug="bundle-t",
            price_kop=1000, units_per_pack=Decimal("1"), stock_quantity=Decimal("0"),
            reserved_quantity=Decimal("0"), is_bundle=True, is_active=True,
        )
        session.add_all([machine, grinder, bundle])
        await session.flush()
        session.add_all([
            BundleItem(bundle_id=bundle.id, component_id=machine.id, quantity=Decimal("1")),
            BundleItem(bundle_id=bundle.id, component_id=grinder.id, quantity=Decimal("2")),
        ])
        await session.commit()
        await reserve_product(session, bundle, Decimal("2"))
        await session.commit()
        await session.refresh(machine)
        await session.refresh(grinder)
        assert machine.reserved_quantity == Decimal("2.000")
        assert grinder.reserved_quantity == Decimal("4.000")
        with pytest.raises(StockUnavailableError):
            await reserve_product(session, bundle, Decimal("2"))
        await session.rollback()
        await session.refresh(bundle)

        await consume_order_stock(
            session, 7, [(bundle, Decimal("2"))]
        )
        await session.commit()
        await session.refresh(machine)
        await session.refresh(grinder)
        assert machine.stock_quantity == Decimal("1.000")
        assert grinder.stock_quantity == Decimal("1.000")
        assert machine.reserved_quantity == Decimal("0.000")
        assert grinder.reserved_quantity == Decimal("0.000")

        await restore_consumed_order_stock(
            session, 7, [(bundle, Decimal("2"))]
        )
        await session.commit()
        await session.refresh(machine)
        await session.refresh(grinder)
        assert machine.stock_quantity == Decimal("3.000")
        assert grinder.stock_quantity == Decimal("5.000")
    await engine.dispose()


@pytest.mark.asyncio
async def test_two_orders_cannot_reserve_the_last_unit(tmp_path) -> None:
    database_path = tmp_path / "concurrent-reservation.db"
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{database_path}",
        connect_args={"timeout": 20},
    )
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    async with sessions() as session:
        category = Category(name="Кофе", slug="coffee-concurrent")
        session.add(category)
        await session.flush()
        product = Product(
            sku="COF-T-001", category_id=category.id, name="Coffee",
            slug="coffee-concurrent-1", price_kop=1000,
            units_per_pack=Decimal("1"), stock_quantity=Decimal("1"),
            reserved_quantity=Decimal("0"), is_active=True,
        )
        session.add(product)
        await session.commit()
        product_id = product.id

    async def attempt_reservation() -> bool:
        async with sessions() as session:
            product = await session.get(Product, product_id)
            try:
                await reserve_product(session, product, Decimal("1"))
                await session.commit()
                return True
            except StockUnavailableError:
                await session.rollback()
                return False

    results = await asyncio.gather(attempt_reservation(), attempt_reservation())
    assert sum(results) == 1
    async with sessions() as session:
        product = await session.get(Product, product_id)
        assert product is not None
        assert product.reserved_quantity == Decimal("1.000")
        assert product.stock_quantity - product.reserved_quantity == Decimal("0.000")
    await engine.dispose()
