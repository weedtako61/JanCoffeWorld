from __future__ import annotations

from datetime import datetime, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import select

from app.config import settings
from app.database import SessionLocal
from app.models import Order
from app.services.orders import transition_order
from app.services.outbox import process_outbox_batch


scheduler = AsyncIOScheduler(timezone=settings.timezone)


async def expire_reservations() -> int:
    now = datetime.now(timezone.utc)
    processed = 0
    async with SessionLocal() as session:
        result = await session.execute(
            select(Order).where(
                Order.payment_status == "pending",
                Order.stock_reserved_until.is_not(None),
                Order.stock_reserved_until <= now,
                Order.status.in_(
                    ["new", "waiting_delivery_calculation", "invoice_issued", "awaiting_payment"]
                ),
            )
        )
        orders = list(result.scalars())
        for order in orders:
            try:
                await transition_order(
                    session,
                    order,
                    "cancelled",
                    user_id=None,
                    comment="Автоматическая отмена: истёк срок резерва",
                )
                processed += 1
            except ValueError:
                await session.rollback()
        await session.commit()
    return processed


async def run_outbox() -> int:
    return await process_outbox_batch()


def start_scheduler() -> None:
    if scheduler.running:
        return
    scheduler.add_job(
        expire_reservations,
        "interval",
        seconds=30,
        id="expire_reservations",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    scheduler.add_job(
        run_outbox,
        "interval",
        seconds=settings.outbox_poll_seconds,
        id="process_outbox",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    scheduler.start()


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
