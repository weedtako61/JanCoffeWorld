from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.inn import validate_inn
from app.models import (
    AuditLog,
    CompanyProfile,
    Consent,
    Order,
    OrderItem,
    OrderStatusHistory,
    Product,
    PriceTier,
    User,
)
from app.pricing import calculate_vat_included, price_for_quantity
from app.schemas import OrderCreateRequest
from app.services.outbox import enqueue
from app.services.stock import (
    consume_order_stock,
    release_order_reservations,
    reserve_product,
    restore_consumed_order_stock,
)


STATUS_TRANSITIONS: dict[str, set[str]] = {
    "new": {"waiting_delivery_calculation", "invoice_issued", "awaiting_payment", "cancelled"},
    "waiting_delivery_calculation": {"invoice_issued", "awaiting_payment", "cancelled"},
    "invoice_issued": {"paid", "cancelled"},
    "awaiting_payment": {"paid", "cancelled"},
    "paid": {"ready_for_pickup", "handed_to_carrier", "cancelled"},
    "ready_for_pickup": {"completed", "cancelled"},
    "handed_to_carrier": {"completed"},
    "completed": set(),
    "cancelled": set(),
}


def add_business_days(start: datetime, count: int) -> datetime:
    current = start
    added = 0
    while added < count:
        current += timedelta(days=1)
        if current.weekday() < 5:
            added += 1
    return current


async def create_order(
    session: AsyncSession,
    request: OrderCreateRequest,
    user: User | None,
    *,
    ip: str | None = None,
    user_agent: str | None = None,
) -> Order:
    if not request.personal_data_consent or not request.offer_consent:
        raise ValueError("Необходимо подтвердить согласие на обработку данных и оферту")
    if request.payment_method == "invoice" and request.customer_type != "company":
        raise ValueError("Оплата по счёту доступна только юридическому лицу или ИП")

    profile = None
    if user and request.customer_type == "company":
        profile = await session.get(CompanyProfile, user.id)
    effective_inn = profile.inn if profile else request.company_inn
    effective_company_name = profile.name if profile else request.company_name
    if request.customer_type == "company":
        if not effective_inn or not validate_inn(effective_inn):
            raise ValueError("Укажите корректный ИНН организации или ИП")
        if not effective_company_name:
            raise ValueError("Укажите наименование организации или ИП")

    products_by_id: dict[int, Product] = {}
    tiers_by_id: dict[int, list[PriceTier]] = {}
    subtotal = 0
    vat_total = 0
    for item in request.items:
        product = await session.get(Product, item.product_id)
        if product is None or not product.is_active:
            raise ValueError(f"Товар с ID {item.product_id} недоступен")
        if item.product_id in products_by_id:
            raise ValueError("Один товар не должен повторяться в списке корзины")
        products_by_id[item.product_id] = product
        tier_result = await session.execute(
            select(PriceTier).where(PriceTier.product_id == product.id)
        )
        tiers = list(tier_result.scalars())
        tiers_by_id[product.id] = tiers
        unit_price = price_for_quantity(product, item.quantity, tiers)
        line_total = int(
            (Decimal(unit_price) * item.quantity).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        )
        subtotal += line_total
        vat_total += calculate_vat_included(line_total, product.vat_rate)

    now = datetime.now(timezone.utc)
    order = Order(
        customer_type=request.customer_type,
        user_id=user.id if user else None,
        contact_name=request.contact_name.strip(),
        phone=request.phone.strip(),
        email=str(request.email).lower(),
        company_inn=(profile.inn if profile else request.company_inn),
        company_kpp=(profile.kpp if profile else request.company_kpp),
        company_name=(profile.name if profile else request.company_name),
        company_legal_address=(
            profile.legal_address if profile else request.company_legal_address
        ),
        delivery_method=request.delivery_method,
        delivery_city=request.delivery_city.strip(),
        delivery_address=request.delivery_address.strip(),
        delivery_cost_kop=0 if request.delivery_method == "pickup" else None,
        delivery_cost_status=(
            "calculated" if request.delivery_method == "pickup" else "waiting_manager"
        ),
        payment_method=request.payment_method,
        payment_status="pending",
        status=(
            "waiting_delivery_calculation"
            if request.delivery_method in {"cdek", "dellin", "pek", "manual"}
            else ("invoice_issued" if request.payment_method == "invoice" else "awaiting_payment")
        ),
        subtotal_kop=subtotal,
        vat_total_kop=vat_total,
        total_kop=subtotal,
        customer_comment=request.customer_comment.strip(),
        stock_reserved_until=(
            add_business_days(now, settings.invoice_reservation_business_days)
            if request.payment_method == "invoice"
            else now + timedelta(minutes=settings.online_reservation_minutes)
        ),
    )
    session.add(order)
    await session.flush()
    order.order_number = f"ВК-{now.year}-{order.id:06d}"

    for item in request.items:
        product = products_by_id[item.product_id]
        await reserve_product(session, product, item.quantity)
        unit_price = price_for_quantity(product, item.quantity, tiers_by_id[product.id])
        session.add(
            OrderItem(
                order_id=order.id,
                product_id=product.id,
                sku_snapshot=product.sku,
                name_snapshot=product.name,
                quantity=item.quantity,
                price_kop_at_purchase=unit_price,
                vat_rate_snapshot=product.vat_rate,
            )
        )

    session.add_all(
        [
            Consent(
                user_id=user.id if user else None,
                email=str(request.email).lower(),
                type="personal_data",
                document_version="1",
                ip=ip,
                user_agent=user_agent,
            ),
            Consent(
                user_id=user.id if user else None,
                email=str(request.email).lower(),
                type="offer",
                document_version="1",
                ip=ip,
                user_agent=user_agent,
            ),
            OrderStatusHistory(
                order_id=order.id,
                from_status=None,
                to_status=order.status,
                user_id=user.id if user else None,
                comment="Заказ создан",
            ),
            AuditLog(
                user_id=user.id if user else None,
                action="order.created",
                entity_type="order",
                entity_id=str(order.id),
                changes={"order_number": order.order_number, "total_kop": total_safe(subtotal)},
            ),
        ]
    )
    await enqueue(
        session,
        "email",
        order.email,
        subject=f"Заказ {order.order_number} принят — JanCoffeWorld",
        payload={
            "text": (
                f"Здравствуйте, {order.contact_name}!\n"
                f"Ваш заказ {order.order_number} принят. "
                f"Сумма товаров: {order.subtotal_kop / 100:.2f} ₽. "
                "Если доставка требует расчёта, менеджер сообщит её стоимость отдельно."
            )
        },
    )
    if settings.telegram_bot_token and settings.telegram_manager_chat_id:
        await enqueue(
            session,
            "telegram",
            settings.telegram_manager_chat_id,
            subject="Новый заказ",
            payload={
                "text": (
                    f"Новый заказ {order.order_number}\n"
                    f"Покупатель: {order.contact_name}\n"
                    f"Сумма: {order.subtotal_kop / 100:.2f} ₽"
                )
            },
        )
    return order


def total_safe(value: int) -> int:
    return int(value)


async def transition_order(
    session: AsyncSession,
    order: Order,
    new_status: str,
    *,
    user_id: int | None,
    comment: str = "",
    tracking_number: str | None = None,
) -> Order:
    if new_status not in STATUS_TRANSITIONS.get(order.status, set()):
        raise ValueError(f"Недопустимый переход статуса: {order.status} → {new_status}")
    old_status = order.status
    items_result = await session.execute(
        select(OrderItem, Product)
        .join(Product, Product.id == OrderItem.product_id)
        .where(OrderItem.order_id == order.id)
    )
    items = [(product, Decimal(order_item.quantity)) for order_item, product in items_result]
    if new_status == "cancelled":
        if order.payment_status == "paid":
            await restore_consumed_order_stock(session, order.id, items)
            order.payment_status = "refunded"
        else:
            await release_order_reservations(session, order.id, items)
            order.payment_status = "pending"
        order.stock_reserved_until = None
    if new_status == "paid":
        if order.payment_status != "paid":
            await consume_order_stock(session, order.id, items)
        order.payment_status = "paid"
        order.paid_at = datetime.now(timezone.utc)
    if new_status == "completed":
        order.stock_reserved_until = None
    if new_status == "handed_to_carrier" and not tracking_number:
        raise ValueError("Для передачи в транспортную компанию нужен трек-номер")
    if tracking_number:
        order.tracking_number = tracking_number
    order.status = new_status
    session.add(
        OrderStatusHistory(
            order_id=order.id,
            from_status=old_status,
            to_status=new_status,
            user_id=user_id,
            comment=comment,
        )
    )
    session.add(
        AuditLog(
            user_id=user_id,
            action="order.status_changed",
            entity_type="order",
            entity_id=str(order.id),
            changes={"from": old_status, "to": new_status},
        )
    )
    status_names = {
        "new": "Новый",
        "waiting_delivery_calculation": "Ожидает расчёта доставки",
        "invoice_issued": "Счёт выставлен",
        "awaiting_payment": "Ожидает оплаты",
        "paid": "Оплачен",
        "ready_for_pickup": "Готов к выдаче",
        "handed_to_carrier": "Передан в транспортную компанию",
        "completed": "Выполнен",
        "cancelled": "Отменён",
    }
    await enqueue(
        session,
        "email",
        order.email,
        subject=f"Обновление заказа {order.order_number} — JanCoffeWorld",
        payload={
            "text": (
                f"Статус заказа {order.order_number}: "
                f"{status_names.get(new_status, new_status)}.\n{comment}"
            )
        },
    )
    return order
