from __future__ import annotations

from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_session
from app.dependencies import require_roles
from app.html import sanitize_html
from app.models import (
    AuditLog,
    Category,
    Order,
    OrderItem,
    Product,
    StockLog,
    User,
)
from app.schemas import StatusUpdateRequest, StockAdjustmentRequest
from app.services.orders import transition_order
from app.services.outbox import enqueue


router = APIRouter(prefix="/api/admin", tags=["Администрирование"])


class ProductCreateRequest(BaseModel):
    sku: str = Field(min_length=1, max_length=64)
    category_id: int
    name: str = Field(min_length=1, max_length=255)
    slug: str = Field(min_length=1, max_length=255)
    short_description: str = ""
    description_html: str = ""
    price_kop: int = Field(ge=0)
    purchase_price_kop: int | None = Field(default=None, ge=0)
    vat_rate: str = "22"
    base_unit: str = "шт"
    units_per_pack: Decimal = Field(default=Decimal("1"), gt=0)
    stock_quantity: Decimal = Field(default=Decimal("0"), ge=0)
    low_stock_threshold: Decimal = Field(default=Decimal("0"), ge=0)
    availability: str = "in_stock"
    lead_time_text: str | None = None
    is_service: bool = False
    is_bundle: bool = False
    weight_g: int | None = Field(default=None, ge=0)
    length_mm: int | None = Field(default=None, ge=0)
    width_mm: int | None = Field(default=None, ge=0)
    height_mm: int | None = Field(default=None, ge=0)
    is_marked: bool = False
    gtin: str | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)
    is_active: bool = True
    is_demo: bool = False
    seo_title: str | None = None
    seo_description: str | None = None


@router.get("/orders")
async def admin_orders(
    status: str | None = None,
    customer_type: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(require_roles("admin", "manager")),
) -> list[dict[str, Any]]:
    statement = select(Order).order_by(Order.created_at.desc()).limit(limit)
    if status:
        statement = statement.where(Order.status == status)
    if customer_type:
        statement = statement.where(Order.customer_type == customer_type)
    result = await session.execute(statement)
    return [
        {
            "id": order.id,
            "order_number": order.order_number,
            "contact_name": order.contact_name,
            "phone": order.phone,
            "email": order.email,
            "customer_type": order.customer_type,
            "delivery_method": order.delivery_method,
            "delivery_cost_status": order.delivery_cost_status,
            "status": order.status,
            "payment_status": order.payment_status,
            "total_kop": order.total_kop,
            "created_at": order.created_at,
        }
        for order in result.scalars()
    ]


@router.get("/orders/{order_id}")
async def admin_order_detail(
    order_id: int,
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(require_roles("admin", "manager")),
) -> dict[str, Any]:
    order = await session.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    result = await session.execute(
        select(OrderItem).where(OrderItem.order_id == order.id)
    )
    return {
        "order": {
            "id": order.id,
            "order_number": order.order_number,
            "status": order.status,
            "payment_status": order.payment_status,
            "contact_name": order.contact_name,
            "phone": order.phone,
            "email": order.email,
            "company_inn": order.company_inn,
            "company_name": order.company_name,
            "delivery_method": order.delivery_method,
            "delivery_city": order.delivery_city,
            "delivery_address": order.delivery_address,
            "tracking_number": order.tracking_number,
            "subtotal_kop": order.subtotal_kop,
            "vat_total_kop": order.vat_total_kop,
            "total_kop": order.total_kop,
            "delivery_cost_status": order.delivery_cost_status,
            "delivery_cost_kop": order.delivery_cost_kop,
            "customer_comment": order.customer_comment,
            "manager_comment": order.manager_comment,
        },
        "items": [
            {
                "product_id": item.product_id,
                "sku": item.sku_snapshot,
                "name": item.name_snapshot,
                "quantity": item.quantity,
                "price_kop": item.price_kop_at_purchase,
                "vat_rate": item.vat_rate_snapshot,
            }
            for item in result.scalars()
        ],
    }


@router.post("/orders/{order_id}/status")
async def change_order_status(
    order_id: int,
    payload: StatusUpdateRequest,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin", "manager")),
) -> dict[str, object]:
    order = await session.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    try:
        await transition_order(
            session,
            order,
            payload.status,
            user_id=user.id,
            comment=payload.comment,
            tracking_number=payload.tracking_number,
        )
        await session.commit()
        return {"id": order.id, "order_number": order.order_number, "status": order.status}
    except ValueError as exc:
        await session.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/products", status_code=201)
async def create_product(
    payload: ProductCreateRequest,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin", "manager")),
) -> dict[str, object]:
    category = await session.get(Category, payload.category_id)
    if category is None:
        raise HTTPException(status_code=400, detail="Категория не найдена")
    product = Product(
        **payload.model_dump(exclude={"description_html"}),
        description_html=sanitize_html(payload.description_html),
        reserved_quantity=Decimal("0"),
    )
    session.add(product)
    await session.flush()
    session.add(
        AuditLog(
            user_id=user.id,
            action="product.created",
            entity_type="product",
            entity_id=str(product.id),
            changes={"sku": product.sku, "name": product.name},
        )
    )
    await session.commit()
    return {"id": product.id, "sku": product.sku, "slug": product.slug}


@router.patch("/products/{product_id}")
async def update_product(
    product_id: int,
    payload: dict[str, Any],
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin", "manager")),
) -> dict[str, object]:
    allowed = {
        "category_id", "name", "slug", "short_description", "description_html",
        "price_kop", "purchase_price_kop", "vat_rate", "base_unit",
        "units_per_pack", "low_stock_threshold", "availability",
        "lead_time_text", "weight_g", "length_mm", "width_mm", "height_mm",
        "is_marked", "gtin", "attributes", "is_active", "is_service", "is_bundle", "is_demo", "seo_title", "seo_description",
    }
    unknown = set(payload) - allowed
    if unknown:
        raise HTTPException(status_code=422, detail=f"Недопустимые поля: {', '.join(sorted(unknown))}")
    product = await session.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Товар не найден")
    before = {
        key: getattr(product, key)
        for key in payload
        if key in allowed
    }
    for key, value in payload.items():
        if key == "description_html":
            value = sanitize_html(str(value))
        setattr(product, key, value)
    session.add(
        AuditLog(
            user_id=user.id,
            action="product.updated",
            entity_type="product",
            entity_id=str(product.id),
            changes={"before": {key: str(value) for key, value in before.items()},
                     "after": {key: str(value) for key, value in payload.items()}},
        )
    )
    await session.commit()
    return {"id": product.id, "sku": product.sku, "updated": True}


@router.post("/products/{product_id}/stock")
async def adjust_stock(
    product_id: int,
    payload: StockAdjustmentRequest,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin", "manager")),
) -> dict[str, object]:
    product = await session.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Товар не найден")
    current = Decimal(product.stock_quantity)
    target = payload.quantity if payload.reason == "inventory" else current + payload.quantity
    if target < Decimal(product.reserved_quantity):
        raise HTTPException(
            status_code=409,
            detail="Нельзя установить остаток ниже уже зарезервированного количества",
        )
    change = target - current
    product.stock_quantity = target
    session.add(
        StockLog(
            product_id=product.id,
            change_amount=change,
            balance_after=target,
            reason=payload.reason,
            user_id=user.id,
            comment=payload.comment,
        )
    )
    threshold = Decimal(product.low_stock_threshold)
    if (
        threshold > 0
        and current >= threshold
        and target < threshold
        and settings.telegram_bot_token
        and settings.telegram_manager_chat_id
    ):
        await enqueue(
            session,
            "telegram",
            settings.telegram_manager_chat_id,
            subject="Критический остаток",
            payload={
                "text": (
                    f"Критический остаток: {product.sku} — {product.name}. "
                    f"Осталось {target}."
                )
            },
        )
    session.add(
        AuditLog(
            user_id=user.id,
            action="stock.adjusted",
            entity_type="product",
            entity_id=str(product.id),
            changes={"before": str(current), "after": str(target)},
        )
    )
    await session.commit()
    return {"product_id": product.id, "stock_quantity": str(target), "change": str(change)}


@router.post("/orders/{order_id}/delivery-cost")
async def set_delivery_cost(
    order_id: int,
    payload: dict[str, Any],
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin", "manager")),
) -> dict[str, object]:
    amount = payload.get("cost_kop")
    if not isinstance(amount, int) or amount < 0:
        raise HTTPException(status_code=422, detail="cost_kop должен быть целым числом копеек")
    order = await session.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    if order.payment_status == "paid" or order.status in {"cancelled", "completed", "handed_to_carrier"}:
        raise HTTPException(status_code=409, detail="Нельзя менять доставку для этого заказа")
    previous = order.delivery_cost_kop
    order.delivery_cost_kop = amount
    order.delivery_cost_status = "calculated"
    order.total_kop = order.subtotal_kop + amount
    if order.status == "waiting_delivery_calculation":
        next_status = "invoice_issued" if order.payment_method == "invoice" else "awaiting_payment"
        try:
            await transition_order(
                session, order, next_status, user_id=user.id,
                comment="Менеджер рассчитал стоимость доставки",
            )
        except ValueError as exc:
            await session.rollback()
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    session.add(
        AuditLog(
            user_id=user.id,
            action="order.delivery_cost_changed",
            entity_type="order",
            entity_id=str(order.id),
            changes={"before": previous, "after": amount},
        )
    )
    if order.payment_method == "invoice" and order.customer_type == "company":
        from app.services.invoices import issue_invoice

        try:
            invoice = await issue_invoice(session, order)
            invoice_number = invoice.number
        except Exception as exc:
            await session.rollback()
            raise HTTPException(status_code=503, detail="Не удалось сформировать PDF-счёт") from exc
    else:
        invoice_number = None
    await session.commit()
    return {
        "order_id": order.id,
        "delivery_cost_kop": order.delivery_cost_kop,
        "total_kop": order.total_kop,
        "status": order.status,
        "invoice_number": invoice_number,
    }


@router.post("/orders/{order_id}/invoice")
async def issue_order_invoice(
    order_id: int,
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(require_roles("admin", "manager")),
) -> dict[str, object]:
    order = await session.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    if order.customer_type != "company":
        raise HTTPException(status_code=400, detail="Счёт предназначен для юрлица или ИП")
    if order.delivery_cost_status != "calculated":
        raise HTTPException(status_code=409, detail="Сначала рассчитайте доставку")
    from app.services.invoices import issue_invoice

    try:
        invoice = await issue_invoice(session, order)
        await session.commit()
    except Exception as exc:
        await session.rollback()
        raise HTTPException(status_code=503, detail="Не удалось сформировать счёт") from exc
    return {"invoice_number": invoice.number, "pdf_path": invoice.pdf_path}


@router.get("/orders/{order_id}/invoice")
async def download_order_invoice(
    order_id: int,
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(require_roles("admin", "manager")),
):
    from fastapi.responses import FileResponse
    from app.config import settings
    from app.models import Invoice

    invoice = await session.scalar(
        select(Invoice).where(Invoice.order_id == order_id).order_by(Invoice.issued_at.desc())
    )
    if invoice is None or not invoice.pdf_path:
        raise HTTPException(status_code=404, detail="PDF-счёт не найден")
    root = settings.media_dir.resolve()
    path = (root / invoice.pdf_path).resolve()
    if root not in path.parents or not path.is_file():
        raise HTTPException(status_code=404, detail="Файл счёта не найден")
    return FileResponse(path, media_type="application/pdf", filename=f"{invoice.number}.pdf")


@router.post("/orders/{order_id}/mark-paid")
async def mark_order_paid(
    order_id: int,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin", "manager")),
) -> dict[str, object]:
    order = await session.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    try:
        await transition_order(
            session, order, "paid", user_id=user.id, comment="Оплата отмечена менеджером"
        )
        await session.commit()
    except ValueError as exc:
        await session.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"order_number": order.order_number, "payment_status": order.payment_status, "status": order.status}



@router.get("/products/{product_id}/stock/logs")
async def product_stock_logs(
    product_id: int,
    limit: int = Query(default=100, ge=1, le=500),
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(require_roles("admin", "manager")),
) -> list[dict[str, object]]:
    product = await session.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Товар не найден")
    result = await session.execute(
        select(StockLog)
        .where(StockLog.product_id == product_id)
        .order_by(StockLog.created_at.desc())
        .limit(limit)
    )
    return [
        {
            "id": item.id,
            "change_amount": item.change_amount,
            "balance_after": item.balance_after,
            "reason": item.reason,
            "order_id": item.order_id,
            "comment": item.comment,
            "created_at": item.created_at,
        }
        for item in result.scalars()
    ]
