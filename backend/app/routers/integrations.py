from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.dependencies import optional_user
from app.models import Order, OrderItem, Product, User
from app.services.orders import transition_order
from app.services.providers import (
    CdekProvider,
    DadataClient,
    DellinProvider,
    ManualProvider,
    ProviderError,
    YooKassaProvider,
    VAT_RECEIPT_CODES,
)


router = APIRouter(prefix="/api/integrations", tags=["Внешние интеграции"])


@router.post("/company/suggest")
async def company_suggest(
    payload: dict[str, str],
    _user: User | None = Depends(optional_user),
) -> list[dict[str, object]]:
    query = payload.get("query", "").strip()
    if len(query) < 3 or len(query) > 120:
        raise HTTPException(status_code=422, detail="Введите не менее 3 символов")
    try:
        return await DadataClient().suggest_party(query)
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Подсказки DaData временно недоступны. Заполните реквизиты вручную.",
        ) from exc


@router.post("/delivery/{provider}/calculate")
async def calculate_delivery(
    provider: str,
    payload: dict[str, object],
    _user: User = Depends(optional_user),
) -> dict[str, object]:
    implementations = {
        "manual": ManualProvider(),
        "cdek": CdekProvider(),
        "dellin": DellinProvider(),
    }
    selected = implementations.get(provider)
    if selected is None:
        raise HTTPException(status_code=400, detail="Неизвестный перевозчик")
    try:
        quote = await selected.calculate(payload)
        return {
            "provider": quote.provider,
            "status": quote.status,
            "cost_kop": quote.cost_kop,
            "details": quote.details,
        }
    except Exception as exc:
        if provider in {"cdek", "dellin"}:
            return {
                "provider": "manual",
                "status": "waiting_manager",
                "cost_kop": None,
                "message": "Автоматический расчёт недоступен; стоимость рассчитает менеджер.",
                "provider_error": str(exc)[:300],
            }
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/payments/yookassa/order/{order_id}")
async def create_yookassa_payment(
    order_id: int,
    request: Request,
    session: AsyncSession = Depends(get_session),
    user: User | None = Depends(optional_user),
) -> dict[str, object]:
    from app.security import verify_guest_order_token

    order = await session.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    if user is None or order.user_id != user.id:
        guest_token = request.headers.get("X-Order-Access-Token", "")
        if not verify_guest_order_token(
            guest_token, order.id, order.email, order.guest_access_token_hash
        ):
            raise HTTPException(status_code=404, detail="Заказ не найден")
    if order.payment_method != "online" or order.payment_status != "pending":
        raise HTTPException(status_code=409, detail="Для заказа нельзя создать онлайн-платёж")
    if order.delivery_cost_status != "calculated":
        raise HTTPException(status_code=409, detail="Сначала необходимо рассчитать доставку")
    items_result = await session.execute(
        select(OrderItem, Product)
        .join(Product, Product.id == OrderItem.product_id)
        .where(OrderItem.order_id == order.id)
    )
    receipt_items = []
    for item, _product in items_result:
        amount = Decimal(item.price_kop_at_purchase) * Decimal(item.quantity) / 100
        quantity = Decimal(item.quantity)
        receipt_items.append(
            {
                "description": item.name_snapshot[:128],
                "quantity": str(quantity),
                "amount": {"value": f"{amount:.2f}", "currency": "RUB"},
                "vat_code": VAT_RECEIPT_CODES.get(item.vat_rate_snapshot, 1),
                "payment_subject": "commodity",
                "payment_mode": "full_payment",
                "measure": "piece",
            }
        )
    if order.delivery_cost_kop:
        receipt_items.append(
            {
                "description": "Доставка",
                "quantity": "1.00",
                "amount": {
                    "value": f"{Decimal(order.delivery_cost_kop) / 100:.2f}",
                    "currency": "RUB",
                },
                "vat_code": 1,
                "payment_subject": "service",
                "payment_mode": "full_payment",
                "measure": "service",
            }
        )
    provider = YooKassaProvider()
    if order.payment_provider_id:
        try:
            existing_payment = await provider.get_payment(order.payment_provider_id)
        except Exception as exc:
            raise HTTPException(
                status_code=503,
                detail="Не удалось проверить ранее созданный платёж",
            ) from exc
        if existing_payment.get("status") in {"pending", "succeeded"}:
            return {
                "payment_id": existing_payment.get("id"),
                "status": existing_payment.get("status"),
                "confirmation_url": (
                    existing_payment.get("confirmation") or {}
                ).get("confirmation_url"),
            }
        raise HTTPException(
            status_code=409,
            detail="Предыдущий платёж завершён. Создайте новый заказ.",
        )
    try:
        payment = await provider.create_payment(
            order.id,
            order.total_kop,
            order.email,
            receipt_items=receipt_items,
            idempotence_key=request.headers.get("Idempotence-Key"),
            payment_method_type=request.query_params.get("method", "sbp"),
        )
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Не удалось создать платёж") from exc
    order.payment_provider_id = str(payment.get("id", ""))
    await session.commit()
    return {
        "payment_id": payment.get("id"),
        "status": payment.get("status"),
        "confirmation_url": (payment.get("confirmation") or {}).get("confirmation_url"),
    }


@router.post("/payments/yookassa/webhook")
async def yookassa_webhook(
    payload: dict[str, object],
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    event = str(payload.get("event", ""))
    payment_object = payload.get("object")
    if not isinstance(payment_object, dict):
        raise HTTPException(status_code=400, detail="Некорректное уведомление")
    payment_id = str(payment_object.get("id", ""))
    if not payment_id:
        raise HTTPException(status_code=400, detail="Отсутствует идентификатор платежа")
    provider = YooKassaProvider()
    try:
        verified = await provider.get_payment(payment_id)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Не удалось проверить платёж в ЮKassa") from exc
    metadata = verified.get("metadata") or {}
    order_id = metadata.get("order_id")
    if not order_id:
        return {"status": "ignored"}
    order = await session.get(Order, int(order_id))
    if order is None or order.payment_provider_id != payment_id:
        return {"status": "ignored"}
    payment_status = str(verified.get("status", ""))
    if event == "payment.succeeded" and payment_status == "succeeded":
        if order.payment_status != "paid":
            await transition_order(
                session, order, "paid", user_id=None, comment="Подтверждение ЮKassa API"
            )
    elif event == "payment.canceled" and payment_status == "canceled":
        if order.status not in {"cancelled", "completed", "handed_to_carrier"}:
            await transition_order(
                session, order, "cancelled", user_id=None, comment="Платёж отменён в ЮKassa"
            )
    await session.commit()
    return {"status": "processed"}


@router.get("/payments/yookassa/{order_id}/status")
async def verify_yookassa_payment(
    order_id: int,
    request: Request,
    session: AsyncSession = Depends(get_session),
    user: User | None = Depends(optional_user),
) -> dict[str, object]:
    from app.security import verify_guest_order_token

    order = await session.get(Order, order_id)
    if order is None or not order.payment_provider_id:
        raise HTTPException(status_code=404, detail="Платёж не найден")
    if user is None or order.user_id != user.id:
        guest_token = request.headers.get("X-Order-Access-Token", "")
        if not verify_guest_order_token(
            guest_token, order.id, order.email, order.guest_access_token_hash
        ):
            raise HTTPException(status_code=404, detail="Платёж не найден")
    try:
        result = await YooKassaProvider().get_payment(order.payment_provider_id)
    except ProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {"payment_id": result.get("id"), "status": result.get("status")}
