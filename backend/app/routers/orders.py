from __future__ import annotations

import hashlib

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_session
from app.dependencies import current_user, optional_user
from app.models import Order, OrderItem, Outbox, User
from app.schemas import OrderCreateRequest, OrderOut
from app.security import create_guest_order_token
from app.services.invoices import issue_invoice
from app.services.orders import create_order


router = APIRouter(prefix="/api/orders", tags=["Заказы"])


@router.post("", status_code=201)
async def place_order(
    payload: OrderCreateRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
    user: User | None = Depends(optional_user),
) -> dict[str, object]:
    try:
        order = await create_order(
            session,
            payload,
            user,
            ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent", "")[:500],
        )
        guest_token = None
        if order.user_id is None:
            guest_token = create_guest_order_token(order.id, order.email)
            order.guest_access_token_hash = hashlib.sha256(
                guest_token.encode("utf-8")
            ).hexdigest()
            session.add(
                Outbox(
                    channel="email",
                    recipient=order.email,
                    subject=f"Доступ к заказу {order.order_number} — JanCoffeWorld",
                    payload={
                        "text": (
                            f"Для просмотра и оплаты заказа {order.order_number} "
                            f"используйте ссылку: {settings.storefront_url}/zakaz/"
                            f"{order.order_number}?token={guest_token}\n"
                            "Не передавайте эту ссылку третьим лицам."
                        )
                    },
                )
            )
        if (
            order.customer_type == "company"
            and order.payment_method == "invoice"
            and order.delivery_cost_status == "calculated"
        ):
            await issue_invoice(session, order)
        await session.commit()
        await session.refresh(order)
        result = OrderOut.model_validate(order).model_dump(mode="json")
        if guest_token:
            result["guest_access_token"] = guest_token
        return result
    except (ValueError, RuntimeError) as exc:
        await session.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception:
        await session.rollback()
        raise


@router.get("", response_model=list[OrderOut])
async def my_orders(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(current_user),
) -> list[Order]:
    result = await session.execute(
        select(Order).where(Order.user_id == user.id).order_by(Order.created_at.desc())
    )
    return list(result.scalars())


@router.get("/{order_number}", response_model=OrderOut)
async def get_my_order(
    order_number: str,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(current_user),
) -> Order:
    order = await session.scalar(
        select(Order).where(
            Order.order_number == order_number,
            Order.user_id == user.id,
        )
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    return order


@router.get("/{order_number}/items")
async def my_order_items(
    order_number: str,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(current_user),
) -> list[dict[str, object]]:
    order = await session.scalar(
        select(Order).where(
            Order.order_number == order_number,
            Order.user_id == user.id,
        )
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    result = await session.execute(
        select(OrderItem).where(OrderItem.order_id == order.id)
    )
    return [
        {
            "sku": item.sku_snapshot,
            "name": item.name_snapshot,
            "quantity": item.quantity,
            "price_kop": item.price_kop_at_purchase,
            "vat_rate": item.vat_rate_snapshot,
        }
        for item in result.scalars()
    ]



@router.get("/{order_number}/guest", response_model=OrderOut)
async def guest_order_status(
    order_number: str,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> Order:
    from app.security import verify_guest_order_token

    token = (
        request.headers.get("X-Order-Access-Token")
        or request.query_params.get("token", "")
    )
    order = await session.scalar(select(Order).where(Order.order_number == order_number))
    if order is None or not verify_guest_order_token(
        token, order.id, order.email, order.guest_access_token_hash
    ):
        raise HTTPException(status_code=404, detail="Заказ не найден")
    return order



@router.get("/{order_number}/invoice")
async def customer_invoice(
    order_number: str,
    request: Request,
    session: AsyncSession = Depends(get_session),
    user: User | None = Depends(optional_user),
):
    from pathlib import Path

    from fastapi.responses import FileResponse

    from app.config import settings
    from app.models import Invoice
    from app.security import verify_guest_order_token

    order = await session.scalar(
        select(Order).where(Order.order_number == order_number)
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    if user is None or order.user_id != user.id:
        token = (
            request.headers.get("X-Order-Access-Token")
            or request.query_params.get("token", "")
        )
        if not verify_guest_order_token(
            token, order.id, order.email, order.guest_access_token_hash
        ):
            raise HTTPException(status_code=404, detail="Заказ не найден")
    invoice = await session.scalar(
        select(Invoice)
        .where(Invoice.order_id == order.id)
        .order_by(Invoice.issued_at.desc())
    )
    if invoice is None or not invoice.pdf_path:
        raise HTTPException(status_code=404, detail="Счёт ещё не сформирован")
    root = Path(settings.media_dir).resolve()
    path = (root / invoice.pdf_path).resolve()
    if root not in path.parents or not path.is_file():
        raise HTTPException(status_code=404, detail="Файл счёта не найден")
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=f"{invoice.number}.pdf",
    )
