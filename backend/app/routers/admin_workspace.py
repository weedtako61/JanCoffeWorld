from __future__ import annotations

import csv
import io
import json
import zipfile
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_session
from app.dependencies import require_roles
from app.html import sanitize_html
from app.models import (
    AuditLog,
    BundleItem,
    Category,
    DrinkRecipe,
    DrinkRecipeItem,
    Invoice,
    Order,
    OrderItem,
    OrderStatusHistory,
    Page,
    PriceTier,
    Product,
    ProductImage,
    ProductRelation,
    Setting,
    StockLog,
    User,
)
from app.security import hash_password
from app.services.outbox import enqueue


router = APIRouter(prefix="/api/admin", tags=["Рабочее место администратора"])
STAFF = ("admin", "manager")
PAID_STATUSES = ("paid", "ready_for_pickup", "handed_to_carrier", "completed")
PRODUCT_FIELDS = {
    "category_id", "name", "slug", "short_description", "description_html",
    "price_kop", "purchase_price_kop", "vat_rate", "base_unit", "units_per_pack",
    "low_stock_threshold", "availability", "lead_time_text", "is_service", "is_bundle",
    "weight_g", "length_mm", "width_mm", "height_mm", "is_marked", "gtin",
    "attributes", "is_active", "is_demo", "seo_title", "seo_description",
}
SETTING_KEYS = {
    "seller_name", "seller_inn", "seller_ogrn", "seller_address",
    "seller_bank_name", "seller_bik", "seller_account", "seller_corr_account",
    "vat_mode", "vat_rates", "free_delivery_threshold_kop", "company_min_order_kop",
    "invoice_valid_business_days", "online_reservation_minutes", "seller_tax_system_code",
    "delivery_methods", "payment_methods", "default_seo_title", "default_seo_description",
}


def _product_dict(product: Product, images: list[ProductImage] | None = None,
                  tiers: list[PriceTier] | None = None) -> dict[str, Any]:
    return {
        "id": product.id, "sku": product.sku, "category_id": product.category_id,
        "name": product.name, "slug": product.slug,
        "short_description": product.short_description, "description_html": product.description_html,
        "price_kop": product.price_kop, "purchase_price_kop": product.purchase_price_kop,
        "vat_rate": product.vat_rate, "base_unit": product.base_unit,
        "units_per_pack": str(product.units_per_pack),
        "stock_quantity": str(product.stock_quantity),
        "reserved_quantity": str(product.reserved_quantity),
        "low_stock_threshold": str(product.low_stock_threshold),
        "availability": product.availability, "lead_time_text": product.lead_time_text,
        "is_service": product.is_service, "is_bundle": product.is_bundle,
        "weight_g": product.weight_g, "length_mm": product.length_mm,
        "width_mm": product.width_mm, "height_mm": product.height_mm,
        "is_marked": product.is_marked, "gtin": product.gtin,
        "attributes": product.attributes or {}, "is_active": product.is_active,
        "is_demo": product.is_demo, "seo_title": product.seo_title,
        "seo_description": product.seo_description,
        "images": [
            {"id": image.id, "file_path": image.file_path, "is_main": image.is_main,
             "sort_order": image.sort_order, "alt": image.alt}
            for image in (images or [])
        ],
        "price_tiers": [
            {"id": tier.id, "min_qty": str(tier.min_qty), "price_kop": tier.price_kop}
            for tier in (tiers or [])
        ],
    }


def _dt(value: str | None, *, end: bool = False) -> datetime | None:
    if not value:
        return None
    try:
        parsed_date = date.fromisoformat(value[:10])
        return datetime.combine(
            parsed_date + (timedelta(days=1) if end else timedelta()),
            time.min, tzinfo=timezone.utc,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Дата должна быть в формате ГГГГ-ММ-ДД") from exc


def _bucket(value: datetime, group_by: str) -> str:
    stamp = value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value
    if group_by == "month":
        return stamp.strftime("%Y-%m")
    if group_by == "week":
        iso = stamp.isocalendar()
        return f"{iso.year}-W{iso.week:02d}"
    return stamp.strftime("%Y-%m-%d")


def _percent(current: int | float, previous: int | float) -> float | None:
    if previous == 0:
        return 100.0 if current > 0 else 0.0
    return round((current - previous) / previous * 100, 1)


@router.get("/analytics")
async def analytics(
    from_date: str = Query(...),
    to_date: str = Query(...),
    group_by: str = Query("day", pattern="^(day|week|month)$"),
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(require_roles(*STAFF)),
) -> dict[str, Any]:
    start, end = _dt(from_date), _dt(to_date, end=True)
    if start is None or end is None or start >= end:
        raise HTTPException(status_code=422, detail="Некорректный период аналитики")
    duration = end - start
    previous_start, previous_end = start - duration, start

    async def load_period(begin: datetime, finish: datetime) -> tuple[list[Order], list[tuple[OrderItem, Product, Category]]]:
        order_result = await session.execute(
            select(Order).where(
                Order.status.in_(PAID_STATUSES),
                Order.paid_at.is_not(None),
                Order.paid_at >= begin,
                Order.paid_at < finish,
            ).order_by(Order.paid_at)
        )
        orders = list(order_result.scalars())
        if not orders:
            return [], []
        item_result = await session.execute(
            select(OrderItem, Product, Category)
            .join(Product, Product.id == OrderItem.product_id)
            .join(Category, Category.id == Product.category_id)
            .where(OrderItem.order_id.in_([order.id for order in orders]))
        )
        return orders, list(item_result)

    orders, item_rows = await load_period(start, end)
    previous_orders, previous_items = await load_period(previous_start, previous_end)

    def summarize(order_rows: list[Order], lines: list[tuple[OrderItem, Product, Category]]) -> dict[str, Any]:
        revenue = sum(order.total_kop for order in order_rows)
        units = sum(Decimal(item.quantity) for item, _, _ in lines)
        product_totals: dict[int, dict[str, Any]] = {}
        category_profit: dict[int, dict[str, Any]] = {}
        missing_purchase = 0
        known_profit = 0
        for item, product, category in lines:
            quantity = Decimal(item.quantity)
            line_revenue = int(Decimal(item.price_kop_at_purchase) * quantity)
            current = product_totals.setdefault(product.id, {
                "product_id": product.id, "sku": product.sku, "name": product.name,
                "quantity": Decimal("0"), "revenue_kop": 0,
            })
            current["quantity"] += quantity
            current["revenue_kop"] += line_revenue
            if product.purchase_price_kop is None:
                missing_purchase += 1
                continue
            profit = line_revenue - int(Decimal(product.purchase_price_kop) * quantity)
            known_profit += profit
            cat = category_profit.setdefault(category.id, {
                "category_id": category.id, "category": category.name, "profit_kop": 0,
            })
            cat["profit_kop"] += profit
        top = sorted(product_totals.values(), key=lambda value: value["revenue_kop"], reverse=True)[:5]
        for row in top:
            row["quantity"] = str(row["quantity"])
        profitable = max(category_profit.values(), key=lambda value: value["profit_kop"], default=None)
        return {
            "revenue_kop": revenue, "orders": len(order_rows),
            "average_check_kop": round(revenue / len(order_rows)) if order_rows else 0,
            "units_sold": str(units), "top_products": top,
            "most_profitable_category": profitable, "profit_kop": known_profit,
            "missing_purchase_price_lines": missing_purchase,
        }

    current = summarize(orders, item_rows)
    previous = summarize(previous_orders, previous_items)
    trends: dict[str, dict[str, int]] = {}
    for order in orders:
        stamp = order.paid_at or order.created_at
        key = _bucket(stamp, group_by)
        bucket = trends.setdefault(key, {"revenue_kop": 0, "orders": 0})
        bucket["revenue_kop"] += order.total_kop
        bucket["orders"] += 1
    product_result = await session.execute(select(Product))
    products = list(product_result.scalars())
    low_stock = [
        {"id": row.id, "sku": row.sku, "name": row.name,
         "available": str(Decimal(row.stock_quantity) - Decimal(row.reserved_quantity)),
         "threshold": str(row.low_stock_threshold)}
        for row in products
        if Decimal(row.low_stock_threshold) > 0
        and Decimal(row.stock_quantity) - Decimal(row.reserved_quantity) <= Decimal(row.low_stock_threshold)
    ]
    missing_purchase_products = [
        {"id": row.id, "sku": row.sku, "name": row.name}
        for row in products if row.is_active and row.purchase_price_kop is None
    ][:30]
    now = datetime.now(timezone.utc)
    attention_result = await session.execute(
        select(Order).where(
            Order.status.in_(("new", "awaiting_payment", "invoice_issued", "waiting_delivery_calculation")),
        ).order_by(Order.created_at)
    )
    overdue = []
    waiting_delivery = []
    for order in attention_result.scalars():
        created = order.created_at.replace(tzinfo=timezone.utc) if order.created_at.tzinfo is None else order.created_at
        if order.status == "waiting_delivery_calculation":
            waiting_delivery.append({"id": order.id, "order_number": order.order_number, "created_at": order.created_at})
        elif order.status in {"new", "awaiting_payment", "invoice_issued"} and (
            (order.stock_reserved_until and (
                order.stock_reserved_until.replace(tzinfo=timezone.utc)
                if order.stock_reserved_until.tzinfo is None else order.stock_reserved_until
            ) < now) or (not order.stock_reserved_until and created < now - timedelta(hours=24))
        ):
            overdue.append({"id": order.id, "order_number": order.order_number, "status": order.status})
    return {
        "period": {"from": from_date, "to": to_date, "group_by": group_by},
        "current": current, "previous": previous,
        "changes": {
            **{
                key: _percent(current[key], previous[key])
                for key in ("revenue_kop", "orders", "average_check_kop")
            },
            "units_sold": _percent(
                float(Decimal(current["units_sold"])),
                float(Decimal(previous["units_sold"])),
            ),
        },
        "chart": [{"period": key, **value} for key, value in sorted(trends.items())],
        "attention": {
            "overdue_orders": overdue, "waiting_delivery": waiting_delivery,
            "low_stock": low_stock, "missing_purchase_price": missing_purchase_products,
        },
    }


@router.get("/products")
async def list_products(
    search: str | None = Query(None, max_length=120),
    category_id: int | None = None,
    active: bool | None = None,
    in_stock: bool | None = None,
    limit: int = Query(500, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(require_roles(*STAFF)),
) -> list[dict[str, Any]]:
    statement = select(Product).order_by(Product.name).limit(limit).offset(offset)
    if search:
        needle = f"%{search.strip()}%"
        statement = statement.where(or_(Product.name.ilike(needle), Product.sku.ilike(needle)))
    if category_id is not None:
        statement = statement.where(Product.category_id == category_id)
    if active is not None:
        statement = statement.where(Product.is_active.is_(active))
    if in_stock is True:
        statement = statement.where(Product.stock_quantity > Product.reserved_quantity)
    elif in_stock is False:
        statement = statement.where(Product.stock_quantity <= Product.reserved_quantity)
    products = list((await session.execute(statement)).scalars())
    ids = [product.id for product in products]
    if not ids:
        return []
    image_rows = await session.execute(
        select(ProductImage).where(ProductImage.product_id.in_(ids))
        .order_by(ProductImage.is_main.desc(), ProductImage.sort_order)
    )
    tier_rows = await session.execute(
        select(PriceTier).where(PriceTier.product_id.in_(ids)).order_by(PriceTier.min_qty)
    )
    images: dict[int, list[ProductImage]] = {product_id: [] for product_id in ids}
    tiers: dict[int, list[PriceTier]] = {product_id: [] for product_id in ids}
    for image in image_rows.scalars():
        images[image.product_id].append(image)
    for tier in tier_rows.scalars():
        tiers[tier.product_id].append(tier)
    return [_product_dict(row, images[row.id], tiers[row.id]) for row in products]


@router.get("/products/{product_id}/pim")
async def product_pim(
    product_id: int,
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(require_roles(*STAFF)),
) -> dict[str, Any]:
    product = await session.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Товар не найден")
    images = list((await session.execute(
        select(ProductImage).where(ProductImage.product_id == product_id)
        .order_by(ProductImage.sort_order, ProductImage.id)
    )).scalars())
    tiers = list((await session.execute(
        select(PriceTier).where(PriceTier.product_id == product_id).order_by(PriceTier.min_qty)
    )).scalars())
    bundle_rows = await session.execute(
        select(BundleItem, Product).join(Product, Product.id == BundleItem.component_id)
        .where(BundleItem.bundle_id == product_id)
    )
    relation_rows = await session.execute(
        select(ProductRelation, Product).join(Product, Product.id == ProductRelation.related_id)
        .where(ProductRelation.product_id == product_id).order_by(ProductRelation.sort_order)
    )
    return {
        "product": _product_dict(product, images, tiers),
        "bundle_items": [
            {"product_id": component.id, "sku": component.sku, "name": component.name,
             "quantity": str(item.quantity)}
            for item, component in bundle_rows
        ],
        "related": [
            {"id": related.id, "sku": related.sku, "name": related.name,
             "type": relation.type, "sort_order": relation.sort_order}
            for relation, related in relation_rows
        ],
    }


@router.put("/products/{product_id}/pim")
async def save_product_pim(
    product_id: int,
    payload: dict[str, Any],
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles(*STAFF)),
) -> dict[str, Any]:
    product = await session.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Товар не найден")
    fields = {key: value for key, value in payload.items() if key in PRODUCT_FIELDS}
    unknown = set(payload) - PRODUCT_FIELDS - {"price_tiers", "bundle_items", "related"}
    if unknown:
        raise HTTPException(status_code=422, detail=f"Недопустимые поля: {', '.join(sorted(unknown))}")
    if "description_html" in fields:
        fields["description_html"] = sanitize_html(str(fields["description_html"]))
    for key, value in fields.items():
        setattr(product, key, value)
    if "price_tiers" in payload:
        await session.execute(PriceTier.__table__.delete().where(PriceTier.product_id == product_id))
        for row in payload["price_tiers"]:
            quantity = Decimal(str(row["min_qty"]))
            price = int(row["price_kop"])
            if quantity <= 0 or price < 0:
                raise HTTPException(status_code=422, detail="Некорректная оптовая ступень цены")
            session.add(PriceTier(product_id=product_id, min_qty=quantity, price_kop=price))
    if "bundle_items" in payload:
        await session.execute(BundleItem.__table__.delete().where(BundleItem.bundle_id == product_id))
        for row in payload["bundle_items"]:
            component_id = int(row["product_id"])
            quantity = Decimal(str(row["quantity"]))
            if component_id == product_id or quantity <= 0 or await session.get(Product, component_id) is None:
                raise HTTPException(status_code=422, detail="Некорректный состав комплекта")
            session.add(BundleItem(bundle_id=product_id, component_id=component_id, quantity=quantity))
    if "related" in payload:
        await session.execute(ProductRelation.__table__.delete().where(ProductRelation.product_id == product_id))
        for index, row in enumerate(payload["related"]):
            related_id = int(row["id"])
            if related_id == product_id or await session.get(Product, related_id) is None:
                raise HTTPException(status_code=422, detail="Некорректный связанный товар")
            session.add(ProductRelation(
                product_id=product_id, related_id=related_id,
                type=str(row.get("type", "cross_sell")), sort_order=index,
            ))
    session.add(AuditLog(
        user_id=user.id, action="product.pim_updated", entity_type="product",
        entity_id=str(product_id), changes={"fields": sorted(fields)},
    ))
    await session.commit()
    return {"id": product_id, "updated": True}


@router.post("/products/bulk")
async def bulk_products(
    payload: dict[str, Any],
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles(*STAFF)),
) -> dict[str, Any]:
    ids = [int(value) for value in payload.get("ids", [])]
    action = str(payload.get("action", ""))
    if not ids or len(ids) > 500:
        raise HTTPException(status_code=422, detail="Выберите от 1 до 500 товаров")
    products = list((await session.execute(select(Product).where(Product.id.in_(ids)))).scalars())
    if action in {"hide", "show"}:
        for product in products:
            product.is_active = action == "show"
    elif action == "price_percent":
        percent = Decimal(str(payload.get("percent", "0")))
        if percent < -90 or percent > 500:
            raise HTTPException(status_code=422, detail="Изменение цены должно быть от -90% до 500%")
        for product in products:
            product.price_kop = max(0, int((Decimal(product.price_kop) * (100 + percent) / 100).quantize(Decimal("1"))))
    elif action == "category":
        category_id = int(payload.get("category_id", 0))
        if await session.get(Category, category_id) is None:
            raise HTTPException(status_code=422, detail="Категория не найдена")
        for product in products:
            product.category_id = category_id
    else:
        raise HTTPException(status_code=422, detail="Неизвестное массовое действие")
    session.add(AuditLog(
        user_id=user.id, action="products.bulk_" + action, entity_type="product",
        entity_id=",".join(str(value) for value in ids),
        changes={"count": len(products), "payload": {k: str(v) for k, v in payload.items() if k != "ids"}},
    ))
    await session.commit()
    return {"updated": len(products)}


def _import_rows(filename: str, content: bytes) -> list[dict[str, Any]]:
    suffix = Path(filename).suffix.lower()
    if suffix == ".csv":
        decoded = content.decode("utf-8-sig")
        sample = decoded[:4096]
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        reader = csv.DictReader(io.StringIO(decoded), dialect=dialect)
        return [dict(row) for row in reader]
    if suffix in {".xlsx", ".xlsm"}:
        from openpyxl import load_workbook
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        sheet = workbook.active
        values = sheet.iter_rows(values_only=True)
        header = [str(value or "").strip() for value in next(values, ())]
        rows = []
        for cells in values:
            rows.append({header[index]: cells[index] for index in range(min(len(header), len(cells))) if header[index]})
        workbook.close()
        return rows
    raise HTTPException(status_code=415, detail="Поддерживаются только CSV и XLSX")


@router.post("/products/import")
async def import_products(
    file: UploadFile = File(...),
    dry_run: bool = Query(True),
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles(*STAFF)),
) -> dict[str, Any]:
    raw = await file.read(10 * 1024 * 1024 + 1)
    if len(raw) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Файл импорта не должен превышать 10 МБ")
    try:
        rows = _import_rows(file.filename or "import.csv", raw)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Не удалось прочитать файл импорта. Проверьте CSV/XLSX и заголовки столбцов.") from exc
    category_rows = list((await session.execute(select(Category))).scalars())
    categories = {item.slug: item.id for item in category_rows}
    categories.update({item.name.lower(): item.id for item in category_rows})
    report = []
    valid_rows = []
    seen_skus: set[str] = set()
    for index, source in enumerate(rows, start=2):
        row = {str(key).strip(): value for key, value in source.items() if key}
        errors = []
        sku = str(row.get("sku") or "").strip()
        name = str(row.get("name") or "").strip()
        category = str(row.get("category") or row.get("category_slug") or row.get("category_id") or "").strip()
        if not sku:
            errors.append("Не указан SKU")
        elif sku in seen_skus:
            errors.append("SKU повторяется в этом файле")
        else:
            seen_skus.add(sku)
        if not name:
            errors.append("Не указано название")
        category_id = categories.get(category) or categories.get(category.lower())
        if category_id is None:
            try:
                candidate = int(category)
                category_id = candidate if await session.get(Category, candidate) else None
            except ValueError:
                category_id = None
        if category_id is None:
            errors.append("Не найдена категория")
        try:
            purchase_price = (
                int(Decimal(str(row["purchase_price_kop"])))
                if row.get("purchase_price_kop") not in (None, "") else None
            )
        except (InvalidOperation, ValueError):
            purchase_price = None
            errors.append("Некорректная закупочная цена")
        try:
            attributes = json.loads(str(row["attributes_json"])) if row.get("attributes_json") else {}
            if not isinstance(attributes, dict):
                raise ValueError("Атрибуты должны быть объектом JSON")
        except (json.JSONDecodeError, ValueError, TypeError):
            attributes = {}
            errors.append("Некорректные характеристики JSON")
        try:
            if row.get("price_kop") not in (None, ""):
                price_kop = int(Decimal(str(row["price_kop"])))
            else:
                price_kop = int((Decimal(str(row.get("price_rub") or "0")) * 100).quantize(Decimal("1")))
            if price_kop < 0:
                errors.append("Цена не может быть отрицательной")
        except (InvalidOperation, ValueError):
            price_kop = 0
            errors.append("Некорректная цена")
        try:
            units = Decimal(str(row.get("units_per_pack") or "1"))
            stock = Decimal(str(row.get("stock") or row.get("stock_quantity") or "0"))
            threshold = Decimal(str(row.get("low_stock_threshold") or "0"))
            if units <= 0 or stock < 0 or threshold < 0:
                errors.append("Фасовка должна быть положительной, остатки и порог неотрицательны")
        except InvalidOperation:
            units, stock, threshold = Decimal("1"), Decimal("0"), Decimal("0")
            errors.append("Некорректная фасовка, остаток или порог")
        dimensions: dict[str, int | None] = {}
        for field in ("weight_g", "length_mm", "width_mm", "height_mm"):
            try:
                dimensions[field] = int(row[field]) if row.get(field) not in (None, "") else None
                if dimensions[field] is not None and dimensions[field] < 0:
                    raise ValueError
            except (ValueError, TypeError):
                dimensions[field] = None
                errors.append(f"Некорректное значение поля {field}")
        truthy = {"1", "true", "yes", "да", "on"}
        product_slug = str(row.get("slug") or sku.lower().replace(" ", "-"))
        existing_product = await session.scalar(select(Product).where(Product.sku == sku)) if sku else None
        if existing_product is not None and stock < Decimal(existing_product.reserved_quantity):
            errors.append("Остаток не может быть меньше уже зарезервированного количества")
        slug_owner = await session.scalar(
            select(Product.id).where(Product.slug == product_slug, Product.sku != sku)
        ) if product_slug else None
        if slug_owner is not None:
            errors.append("Slug уже используется другим товаром")
        prepared = {
            "sku": sku, "name": name, "category_id": category_id,
            "slug": product_slug,
            "short_description": str(row.get("short_description") or row.get("pack_description") or "")[:500],
            "description_html": sanitize_html(str(row.get("description_html") or "")),
            "price_kop": price_kop, "purchase_price_kop": purchase_price,
            "vat_rate": str(row.get("vat_rate") or "22"),
            "base_unit": str(row.get("base_unit") or "шт"),
            "units_per_pack": units, "stock_quantity": stock,
            "low_stock_threshold": threshold,
            "availability": str(row.get("availability") or "in_stock"),
            "lead_time_text": str(row.get("lead_time_text") or "") or None,
            "is_service": str(row.get("is_service", "")).lower() in truthy,
            "is_bundle": str(row.get("is_bundle", "")).lower() in truthy,
            "weight_g": dimensions["weight_g"], "length_mm": dimensions["length_mm"],
            "width_mm": dimensions["width_mm"], "height_mm": dimensions["height_mm"],
            "is_marked": str(row.get("is_marked", "")).lower() in truthy,
            "gtin": str(row.get("gtin") or "") or None,
            "attributes": attributes,
            "seo_title": str(row.get("seo_title") or "") or None,
            "seo_description": str(row.get("seo_description") or "") or None,
            "is_active": str(row.get("is_active", "true")).lower() in truthy,
            "is_demo": str(row.get("is_demo", "")).lower() in truthy,
        }
        if not errors:
            valid_rows.append(prepared)
        report.append({"row": index, "sku": sku, "name": name, "ok": not errors, "errors": errors})
    if not dry_run and valid_rows:
        for data in valid_rows:
            product = await session.scalar(select(Product).where(Product.sku == data["sku"]))
            if product is None:
                product = Product(**data, reserved_quantity=Decimal("0"))
                session.add(product)
                await session.flush()
                if Decimal(data["stock_quantity"]) > 0:
                    session.add(StockLog(
                        product_id=product.id, change_amount=data["stock_quantity"],
                        balance_after=data["stock_quantity"], reason="receipt",
                        user_id=user.id, comment="Начальный остаток из импорта каталога",
                    ))
            else:
                old_stock = Decimal(product.stock_quantity)
                for key, value in data.items():
                    if key != "sku":
                        setattr(product, key, value)
                new_stock = Decimal(data["stock_quantity"])
                new_threshold = Decimal(data["low_stock_threshold"])
                if (
                    new_threshold > 0
                    and old_stock >= new_threshold
                    and new_stock < new_threshold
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
                                f"Критический остаток после импорта: {product.sku} — "
                                f"{product.name}. Осталось {new_stock}."
                            )
                        },
                    )
                if new_stock != old_stock:
                    session.add(StockLog(
                        product_id=product.id, change_amount=new_stock - old_stock,
                        balance_after=new_stock, reason="manual_correction",
                        user_id=user.id, comment="Изменение остатка при импорте каталога",
                    ))
        session.add(AuditLog(
            user_id=user.id, action="products.imported", entity_type="product",
            entity_id="batch", changes={"rows": len(valid_rows), "file": file.filename},
        ))
        await session.commit()
    return {
        "dry_run": dry_run, "total": len(rows), "valid": len(valid_rows),
        "errors": sum(1 for row in report if not row["ok"]), "rows": report,
    }


@router.get("/products/export")
async def export_products(
    format: str = Query("csv", pattern="^(csv|xlsx)$"),
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(require_roles(*STAFF)),
):
    products = list((await session.execute(select(Product).order_by(Product.sku))).scalars())
    rows = []
    for product in products:
        image = await session.scalar(
            select(ProductImage).where(ProductImage.product_id == product.id, ProductImage.is_main.is_(True))
        )
        rows.append({
            "sku": product.sku, "category_id": product.category_id, "name": product.name,
            "slug": product.slug, "short_description": product.short_description,
            "description_html": product.description_html,
            "price_kop": product.price_kop, "purchase_price_kop": product.purchase_price_kop,
            "vat_rate": product.vat_rate, "base_unit": product.base_unit,
            "units_per_pack": str(product.units_per_pack), "stock_quantity": str(product.stock_quantity),
            "low_stock_threshold": str(product.low_stock_threshold), "availability": product.availability,
            "lead_time_text": product.lead_time_text, "is_service": product.is_service,
            "is_bundle": product.is_bundle, "weight_g": product.weight_g, "length_mm": product.length_mm,
            "width_mm": product.width_mm, "height_mm": product.height_mm, "is_active": product.is_active,
            "is_marked": product.is_marked, "gtin": product.gtin, "attributes_json": json.dumps(product.attributes or {}, ensure_ascii=False),
            "is_demo": product.is_demo, "seo_title": product.seo_title, "seo_description": product.seo_description,
            "main_image_url": f"{settings.storefront_url.rstrip('/')}/media/{image.file_path}" if image else "",
        })
    headers = list(rows[0]) if rows else [
        "sku", "category_id", "name", "slug", "short_description", "description_html",
        "price_kop", "purchase_price_kop", "vat_rate", "base_unit", "units_per_pack",
        "stock_quantity", "low_stock_threshold", "availability", "lead_time_text",
        "is_service", "is_bundle", "weight_g", "length_mm", "width_mm", "height_mm",
        "is_active", "is_marked", "gtin", "attributes_json", "is_demo", "seo_title",
        "seo_description", "main_image_url",
    ]
    if format == "xlsx":
        from openpyxl import Workbook
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Товары"
        sheet.append(headers)
        for row in rows:
            sheet.append([row.get(key) for key in headers])
        output = io.BytesIO()
        workbook.save(output)
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        filename = "products.xlsx"
        data = output.getvalue()
    else:
        output = io.StringIO()
        output.write("\ufeff")
        writer = csv.DictWriter(output, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)
        media_type, filename, data = "text/csv; charset=utf-8", "products.csv", output.getvalue().encode("utf-8")
    return StreamingResponse(
        iter([data]), media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/products/{product_id}/photos.zip")
async def product_photos_zip(
    product_id: int,
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(require_roles(*STAFF)),
):
    product = await session.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Товар не найден")
    return await _photos_archive([product], session, f"{product.sku}-photos.zip")


@router.get("/categories/{category_id}/photos.zip")
async def category_photos_zip(
    category_id: int,
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(require_roles(*STAFF)),
):
    if await session.get(Category, category_id) is None:
        raise HTTPException(status_code=404, detail="Категория не найдена")
    products = list((await session.execute(select(Product).where(Product.category_id == category_id))).scalars())
    return await _photos_archive(products, session, f"category-{category_id}-photos.zip")


async def _photos_archive(products: list[Product], session: AsyncSession, filename: str):
    output = io.BytesIO()
    root = settings.media_dir.resolve()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for product in products:
            images = await session.scalars(
                select(ProductImage).where(ProductImage.product_id == product.id)
                .order_by(ProductImage.sort_order)
            )
            for image in images:
                path = (root / image.file_path).resolve()
                if root in path.parents and path.is_file():
                    archive.write(path, f"{product.sku}/{path.name}")
    return StreamingResponse(
        iter([output.getvalue()]), media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/warehouse/movements")
async def warehouse_movements(
    search: str | None = None,
    reason: str | None = None,
    limit: int = Query(200, ge=1, le=1000),
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(require_roles(*STAFF)),
) -> list[dict[str, Any]]:
    statement = select(StockLog, Product).join(Product, Product.id == StockLog.product_id)
    if reason:
        statement = statement.where(StockLog.reason == reason)
    if search:
        needle = f"%{search}%"
        statement = statement.where(or_(Product.sku.ilike(needle), Product.name.ilike(needle)))
    result = await session.execute(statement.order_by(StockLog.created_at.desc()).limit(limit))
    return [
        {"id": log.id, "product_id": product.id, "sku": product.sku, "name": product.name,
         "change_amount": str(log.change_amount), "balance_after": str(log.balance_after),
         "reason": log.reason, "order_id": log.order_id, "comment": log.comment,
         "created_at": log.created_at}
        for log, product in result
    ]


@router.post("/warehouse/receipt")
async def warehouse_receipt(
    payload: dict[str, Any],
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles(*STAFF)),
) -> dict[str, Any]:
    rows = payload.get("items", [])
    if not rows or len(rows) > 500:
        raise HTTPException(status_code=422, detail="Документ прихода должен содержать от 1 до 500 строк")
    document = str(payload.get("document_number") or "").strip()[:80]
    created = 0
    for row in rows:
        product = await session.get(Product, int(row.get("product_id", 0)))
        amount = Decimal(str(row.get("quantity", "0")))
        if product is None or amount <= 0:
            raise HTTPException(status_code=422, detail="Проверьте товар и положительное количество")
        product.stock_quantity = Decimal(product.stock_quantity) + amount
        session.add(StockLog(
            product_id=product.id, change_amount=amount,
            balance_after=product.stock_quantity, reason="receipt", user_id=user.id,
            comment=("Приход " + document + ". " + str(row.get("comment") or "")).strip(),
        ))
        created += 1
    session.add(AuditLog(
        user_id=user.id, action="warehouse.receipt", entity_type="stock_document",
        entity_id=document or "receipt", changes={"lines": created},
    ))
    await session.commit()
    return {"created": created, "document_number": document}


@router.post("/warehouse/inventory")
async def warehouse_inventory(
    payload: dict[str, Any],
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles(*STAFF)),
) -> dict[str, Any]:
    rows = payload.get("items", [])
    if not rows or len(rows) > 500:
        raise HTTPException(status_code=422, detail="Инвентаризация должна содержать от 1 до 500 строк")
    document = str(payload.get("document_number") or "").strip()[:80]
    changed = []
    for row in rows:
        product = await session.get(Product, int(row.get("product_id", 0)))
        if product is None:
            raise HTTPException(status_code=404, detail="Товар не найден")
        actual = Decimal(str(row.get("actual_quantity", "-1")))
        current = Decimal(product.stock_quantity)
        if actual < Decimal(product.reserved_quantity):
            raise HTTPException(status_code=409, detail=f"Фактический остаток {product.sku} ниже резерва")
        if actual < 0:
            raise HTTPException(status_code=422, detail="Остаток не может быть отрицательным")
        delta = actual - current
        product.stock_quantity = actual
        threshold = Decimal(product.low_stock_threshold)
        if (
            threshold > 0
            and current >= threshold
            and actual < threshold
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
                        f"Критический остаток после инвентаризации: {product.sku} — "
                        f"{product.name}. Осталось {actual}."
                    )
                },
            )
        session.add(StockLog(
            product_id=product.id, change_amount=delta, balance_after=actual,
            reason="inventory", user_id=user.id,
            comment=str(row.get("comment") or (f"Инвентаризация {document}" if document else "Инвентаризация")),
        ))
        changed.append({"product_id": product.id, "delta": str(delta), "balance_after": str(actual)})
    session.add(AuditLog(
        user_id=user.id, action="warehouse.inventory", entity_type="stock_document",
        entity_id=document or str(datetime.now(timezone.utc).date()),
        changes={"lines": len(changed), "document_number": document},
    ))
    await session.commit()
    return {"changed": changed}


@router.get("/orders/export")
async def export_orders(
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(require_roles(*STAFF)),
):
    orders = list((await session.execute(select(Order).order_by(Order.created_at.desc()))).scalars())
    output = io.StringIO()
    output.write(chr(0xFEFF))
    fields = ["order_number", "created_at", "status", "payment_status", "contact_name", "phone",
              "email", "customer_type", "company_inn", "delivery_method", "delivery_cost_status",
              "total_kop", "paid_at"]
    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()
    for order in orders:
        writer.writerow({key: getattr(order, key) for key in fields})
    return StreamingResponse(
        iter([output.getvalue().encode("utf-8")]), media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="orders.csv"'},
    )


@router.get("/orders")
async def list_orders(
    status: str | None = None,
    customer_type: str | None = None,
    delivery_method: str | None = None,
    from_date: str | None = None,
    to_date: str | None = None,
    search: str | None = Query(None, max_length=120),
    limit: int = Query(300, ge=1, le=1000),
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(require_roles(*STAFF)),
) -> list[dict[str, Any]]:
    statement = select(Order)
    if status:
        statement = statement.where(Order.status == status)
    if customer_type:
        statement = statement.where(Order.customer_type == customer_type)
    if delivery_method:
        statement = statement.where(Order.delivery_method == delivery_method)
    start, end = _dt(from_date), _dt(to_date, end=True)
    if start:
        statement = statement.where(Order.created_at >= start)
    if end:
        statement = statement.where(Order.created_at < end)
    if search:
        needle = f"%{search.strip()}%"
        statement = statement.where(or_(
            Order.order_number.ilike(needle), Order.contact_name.ilike(needle),
            Order.phone.ilike(needle), Order.email.ilike(needle), Order.company_inn.ilike(needle),
        ))
    result = await session.execute(statement.order_by(Order.created_at.desc()).limit(limit))
    return [
        {"id": order.id, "order_number": order.order_number, "contact_name": order.contact_name,
         "phone": order.phone, "email": order.email, "customer_type": order.customer_type,
         "company_inn": order.company_inn, "delivery_method": order.delivery_method,
         "delivery_cost_status": order.delivery_cost_status, "status": order.status,
         "payment_status": order.payment_status, "total_kop": order.total_kop,
         "created_at": order.created_at, "paid_at": order.paid_at}
        for order in result.scalars()
    ]


@router.get("/orders/{order_id}")
async def order_detail(
    order_id: int,
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(require_roles(*STAFF)),
) -> dict[str, Any]:
    order = await session.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    items = list((await session.execute(select(OrderItem).where(OrderItem.order_id == order_id))).scalars())
    history = list((await session.execute(
        select(OrderStatusHistory).where(OrderStatusHistory.order_id == order_id)
        .order_by(OrderStatusHistory.created_at)
    )).scalars())
    invoices = list((await session.execute(
        select(Invoice).where(Invoice.order_id == order_id).order_by(Invoice.issued_at.desc())
    )).scalars())
    order_data = {
        key: getattr(order, key) for key in (
            "id", "order_number", "status", "payment_status", "payment_method",
            "contact_name", "phone", "email", "customer_type", "company_inn", "company_kpp",
            "company_name", "company_legal_address", "delivery_method", "delivery_city",
            "delivery_address", "delivery_cost_status", "delivery_cost_kop", "tracking_number",
            "subtotal_kop", "vat_total_kop", "total_kop", "customer_comment", "manager_comment",
            "created_at", "paid_at",
        )
    }
    return {
        "order": order_data,
        "items": [
            {"product_id": item.product_id, "sku": item.sku_snapshot, "name": item.name_snapshot,
             "quantity": str(item.quantity), "price_kop": item.price_kop_at_purchase,
             "vat_rate": item.vat_rate_snapshot}
            for item in items
        ],
        "history": [
            {"from_status": row.from_status, "to_status": row.to_status,
             "comment": row.comment, "created_at": row.created_at}
            for row in history
        ],
        "invoices": [
            {"id": row.id, "number": row.number, "issued_at": row.issued_at,
             "due_date": row.due_date, "pdf_path": row.pdf_path}
            for row in invoices
        ],
    }


@router.patch("/orders/{order_id}/comment")
async def update_order_comment(
    order_id: int,
    payload: dict[str, Any],
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles(*STAFF)),
) -> dict[str, Any]:
    order = await session.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    comment = str(payload.get("manager_comment", ""))[:5000]
    before = order.manager_comment
    order.manager_comment = comment
    session.add(AuditLog(
        user_id=user.id, action="order.comment_updated", entity_type="order",
        entity_id=str(order_id), changes={"before": before, "after": comment},
    ))
    await session.commit()
    return {"saved": True}


@router.post("/orders/{order_id}/email")
async def email_order_customer(
    order_id: int,
    payload: dict[str, Any],
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles(*STAFF)),
) -> dict[str, Any]:
    order = await session.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    subject = str(payload.get("subject") or f"Заказ {order.order_number} — JanCoffeWorld")[:255]
    message = str(payload.get("message") or "Здравствуйте! По вашему заказу есть обновление.")[:5000]
    await enqueue(session, "email", order.email, subject=subject, payload={"text": message})
    session.add(AuditLog(
        user_id=user.id, action="order.email_queued", entity_type="order",
        entity_id=str(order_id), changes={"recipient": order.email, "subject": subject},
    ))
    await session.commit()
    return {"queued": True, "recipient": order.email}


@router.get("/settings")
async def get_settings(
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    result = await session.execute(select(Setting))
    values = {item.key: item.value for item in result.scalars()}
    values["integrations"] = {
        "yookassa": bool(settings.yookassa_shop_id and settings.yookassa_secret_key),
        "cdek": bool(settings.cdek_client_id and settings.cdek_client_secret),
        "dellin": bool(settings.dellin_app_key),
        "dadata": bool(settings.dadata_api_key),
        "smtp": bool(settings.smtp_host and settings.smtp_from),
        "telegram": bool(settings.telegram_bot_token and settings.telegram_manager_chat_id),
    }
    return values


@router.put("/settings")
async def save_settings(
    payload: dict[str, Any],
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    unknown = set(payload) - SETTING_KEYS
    if unknown:
        raise HTTPException(status_code=422, detail=f"Недопустимые настройки: {', '.join(sorted(unknown))}")
    for key, value in payload.items():
        existing = await session.get(Setting, key)
        if existing is None:
            session.add(Setting(key=key, value=value))
        else:
            existing.value = value
    session.add(AuditLog(
        user_id=user.id, action="settings.updated", entity_type="settings",
        entity_id="global", changes={"keys": sorted(payload)},
    ))
    await session.commit()
    return {"saved": True, "keys": sorted(payload)}


@router.get("/pages")
async def list_pages(
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(require_roles("admin")),
) -> list[dict[str, Any]]:
    result = await session.execute(select(Page).order_by(Page.slug))
    return [
        {"id": row.id, "slug": row.slug, "title": row.title, "content_html": row.content_html,
         "version": row.version, "is_published": row.is_published}
        for row in result.scalars()
    ]


@router.post("/pages", status_code=201)
async def create_page(
    payload: dict[str, Any],
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    slug = str(payload.get("slug", "")).strip()[:180]
    title = str(payload.get("title", "")).strip()[:255]
    if not slug or not title:
        raise HTTPException(status_code=422, detail="Укажите заголовок и slug страницы")
    if await session.scalar(select(Page.id).where(Page.slug == slug)):
        raise HTTPException(status_code=409, detail="Страница с таким slug уже существует")
    page = Page(
        slug=slug, title=title,
        content_html=sanitize_html(str(payload.get("content_html", ""))),
        version=str(payload.get("version", "1"))[:40],
        is_published=bool(payload.get("is_published", False)),
    )
    session.add(page)
    await session.flush()
    session.add(AuditLog(
        user_id=user.id, action="page.created", entity_type="page",
        entity_id=str(page.id), changes={"slug": slug, "title": title},
    ))
    await session.commit()
    return {"id": page.id, "slug": page.slug, "saved": True}


@router.put("/pages/{page_id}")
async def update_page(
    page_id: int,
    payload: dict[str, Any],
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    page = await session.get(Page, page_id)
    if page is None:
        raise HTTPException(status_code=404, detail="Страница не найдена")
    before = page.version
    page.title = str(payload.get("title", page.title))[:255]
    page.slug = str(payload.get("slug", page.slug))[:180]
    page.content_html = sanitize_html(str(payload.get("content_html", page.content_html)))
    page.version = str(payload.get("version", str(int(page.version) + 1 if page.version.isdigit() else page.version + ".1")))[:40]
    if "is_published" in payload:
        page.is_published = bool(payload["is_published"])
    session.add(AuditLog(
        user_id=user.id, action="page.updated", entity_type="page",
        entity_id=str(page_id), changes={"version_before": before, "version_after": page.version},
    ))
    await session.commit()
    return {"id": page.id, "version": page.version, "saved": True}


@router.get("/users")
async def list_staff(
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(require_roles("admin")),
) -> list[dict[str, Any]]:
    result = await session.execute(select(User).where(User.role.in_(("admin", "manager"))).order_by(User.email))
    return [
        {"id": row.id, "email": row.email, "name": row.name, "phone": row.phone,
         "role": row.role, "is_active": row.is_active, "must_change_password": row.must_change_password}
        for row in result.scalars()
    ]


@router.post("/users", status_code=201)
async def create_staff(
    payload: dict[str, Any],
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    email = str(payload.get("email", "")).strip().lower()
    name = str(payload.get("name", "")).strip()
    role = str(payload.get("role", "manager"))
    password = str(payload.get("password", ""))
    if not email or "@" not in email or not name or role not in {"admin", "manager"}:
        raise HTTPException(status_code=422, detail="Проверьте email, имя и роль")
    if len(password) < 12:
        raise HTTPException(status_code=422, detail="Пароль должен содержать не менее 12 символов")
    if await session.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(status_code=409, detail="Пользователь с таким email уже существует")
    staff = User(
        email=email, name=name, phone=str(payload.get("phone") or "") or None,
        role=role, password_hash=hash_password(password), is_active=True,
        must_change_password=True,
    )
    session.add(staff)
    await session.flush()
    session.add(AuditLog(
        user_id=user.id, action="staff.created", entity_type="user",
        entity_id=str(staff.id), changes={"email": email, "role": role},
    ))
    await session.commit()
    return {"id": staff.id, "email": staff.email, "role": staff.role}


@router.patch("/users/{user_id}")
async def update_staff(
    user_id: int,
    payload: dict[str, Any],
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    staff = await session.get(User, user_id)
    if staff is None or staff.role not in {"admin", "manager"}:
        raise HTTPException(status_code=404, detail="Сотрудник не найден")
    if staff.id == user.id and payload.get("is_active") is False:
        raise HTTPException(status_code=409, detail="Нельзя деактивировать собственную учётную запись")
    if "role" in payload:
        if payload["role"] not in {"admin", "manager"}:
            raise HTTPException(status_code=422, detail="Допустимые роли: admin и manager")
        staff.role = str(payload["role"])
    if "is_active" in payload:
        staff.is_active = bool(payload["is_active"])
    if payload.get("password"):
        staff.password_hash = hash_password(str(payload["password"]))
        staff.must_change_password = True
    await session.commit()
    return {"id": staff.id, "role": staff.role, "is_active": staff.is_active}


@router.get("/recipes")
async def list_recipes(
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(require_roles("admin")),
) -> list[dict[str, Any]]:
    result = await session.execute(select(DrinkRecipe).order_by(DrinkRecipe.name))
    recipes = list(result.scalars())
    output = []
    for recipe in recipes:
        ingredients = await session.execute(
            select(DrinkRecipeItem, Product)
            .join(Product, Product.id == DrinkRecipeItem.product_id)
            .where(DrinkRecipeItem.recipe_id == recipe.id)
        )
        output.append({
            "id": recipe.id, "name": recipe.name, "slug": recipe.slug,
            "description": recipe.description,
            "suggested_markup_percent": str(recipe.suggested_markup_percent),
            "is_active": recipe.is_active,
            "items": [
                {"product_id": product.id, "sku": product.sku, "name": product.name,
                 "quantity": str(item.quantity), "unit": item.unit}
                for item, product in ingredients
            ],
        })
    return output


@router.put("/recipes/{recipe_id}")
async def update_recipe(
    recipe_id: int,
    payload: dict[str, Any],
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    recipe = await session.get(DrinkRecipe, recipe_id)
    if recipe is None:
        raise HTTPException(status_code=404, detail="Рецепт не найден")
    recipe.name = str(payload.get("name", recipe.name))[:160]
    recipe.slug = str(payload.get("slug", recipe.slug))[:180]
    recipe.description = str(payload.get("description", recipe.description))[:2000]
    recipe.suggested_markup_percent = Decimal(str(payload.get("suggested_markup_percent", recipe.suggested_markup_percent)))
    recipe.is_active = bool(payload.get("is_active", recipe.is_active))
    if "items" in payload:
        await session.execute(DrinkRecipeItem.__table__.delete().where(DrinkRecipeItem.recipe_id == recipe_id))
        for row in payload["items"]:
            product_id = int(row["product_id"])
            quantity = Decimal(str(row["quantity"]))
            if quantity <= 0 or await session.get(Product, product_id) is None:
                raise HTTPException(status_code=422, detail="Проверьте ингредиенты рецепта")
            session.add(DrinkRecipeItem(
                recipe_id=recipe_id, product_id=product_id,
                quantity=quantity, unit=str(row.get("unit") or "г")[:12],
            ))
    await session.commit()
    return {"id": recipe.id, "saved": True}


@router.post("/recipes", status_code=201)
async def create_recipe(
    payload: dict[str, Any],
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    recipe = DrinkRecipe(
        name=str(payload.get("name", "Новый рецепт"))[:160],
        slug=str(payload.get("slug", "recipe-" + str(datetime.now(timezone.utc).timestamp()).replace(".", "-")))[:180],
        description=str(payload.get("description", ""))[:2000],
        suggested_markup_percent=Decimal(str(payload.get("suggested_markup_percent", 250))),
        is_active=bool(payload.get("is_active", True)),
    )
    session.add(recipe)
    await session.commit()
    await session.refresh(recipe)
    return {"id": recipe.id, "slug": recipe.slug}


@router.get("/audit")
async def audit_logs(
    limit: int = Query(300, ge=1, le=1000),
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(require_roles("admin")),
) -> list[dict[str, Any]]:
    result = await session.execute(
        select(AuditLog, User).outerjoin(User, User.id == AuditLog.user_id)
        .order_by(AuditLog.created_at.desc()).limit(limit)
    )
    return [
        {"id": item.id, "created_at": item.created_at, "email": user.email if user else "system",
         "action": item.action, "entity_type": item.entity_type, "entity_id": item.entity_id,
         "changes": item.changes}
        for item, user in result
    ]
