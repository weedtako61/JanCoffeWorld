from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.models import (
    BundleItem,
    Category,
    CategoryAttribute,
    PriceTier,
    Product,
    ProductImage,
    ProductRelation,
)
from app.schemas import ProductOut
from app.search import build_fts_query


router = APIRouter(prefix="/api/catalog", tags=["Каталог"])


@router.get("/categories")
async def categories(
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    result = await session.execute(
        select(Category).where(Category.is_active.is_(True)).order_by(Category.sort_order, Category.name)
    )
    return [
        {
            "id": row.id,
            "name": row.name,
            "slug": row.slug,
            "parent_id": row.parent_id,
            "description": row.description,
            "seo_title": row.seo_title,
            "seo_description": row.seo_description,
        }
        for row in result.scalars()
    ]


@router.get("/categories/{slug}/attributes")
async def category_attributes(
    slug: str,
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    category = await session.scalar(
        select(Category).where(Category.slug == slug, Category.is_active.is_(True))
    )
    if category is None:
        raise HTTPException(status_code=404, detail="Категория не найдена")
    result = await session.execute(
        select(CategoryAttribute)
        .where(CategoryAttribute.category_id == category.id)
        .order_by(CategoryAttribute.sort_order)
    )
    return [
        {
            "key": item.key,
            "label": item.label,
            "type": item.type,
            "unit": item.unit,
            "options": item.options,
            "is_filterable": item.is_filterable,
        }
        for item in result.scalars()
    ]


@router.get("/product-cards")
async def product_cards(
    request: Request,
    category: str | None = None,
    q: str | None = Query(default=None, max_length=120),
    in_stock: bool | None = None,
    min_price_kop: int | None = Query(default=None, ge=0),
    max_price_kop: int | None = Query(default=None, ge=0),
    sort: str = Query(default="newest", pattern="^(newest|price_asc|price_desc|name)$"),
    limit: int = Query(default=24, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    statement = select(Product).where(Product.is_active.is_(True))
    if category:
        statement = statement.join(Category, Category.id == Product.category_id).where(
            Category.slug == category, Category.is_active.is_(True)
        )
    if in_stock is True:
        statement = statement.where(Product.stock_quantity > Product.reserved_quantity)
    elif in_stock is False:
        statement = statement.where(Product.stock_quantity <= Product.reserved_quantity)
    if min_price_kop is not None:
        statement = statement.where(Product.price_kop >= min_price_kop)
    if max_price_kop is not None:
        statement = statement.where(Product.price_kop <= max_price_kop)
    if q:
        pattern = f"%{q.replace('%', '').replace('_', '')}%"
        statement = statement.where(
            Product.name.ilike(pattern)
            | Product.short_description.ilike(pattern)
            | Product.sku.ilike(pattern)
        )
    for key, value in request.query_params.items():
        if key.startswith("attr_") and value:
            statement = statement.where(Product.attributes[key[5:]].as_string() == value)
    ordering = {
        "newest": Product.created_at.desc(),
        "price_asc": Product.price_kop.asc(),
        "price_desc": Product.price_kop.desc(),
        "name": Product.name.asc(),
    }[sort]
    result = await session.execute(statement.order_by(ordering).limit(limit).offset(offset))
    rows = list(result.scalars())
    if not rows:
        return []
    ids = [row.id for row in rows]
    image_result = await session.execute(
        select(ProductImage)
        .where(ProductImage.product_id.in_(ids))
        .order_by(ProductImage.is_main.desc(), ProductImage.sort_order, ProductImage.id)
    )
    tier_result = await session.execute(
        select(PriceTier)
        .where(PriceTier.product_id.in_(ids))
        .order_by(PriceTier.min_qty)
    )
    images: dict[int, ProductImage] = {}
    tiers: dict[int, list[PriceTier]] = {product_id: [] for product_id in ids}
    for image in image_result.scalars():
        images.setdefault(image.product_id, image)
    for tier in tier_result.scalars():
        tiers.setdefault(tier.product_id, []).append(tier)
    response: list[dict[str, Any]] = []
    for product in rows:
        payload = ProductOut.model_validate(product).model_dump(mode="json")
        image = images.get(product.id)
        payload.update({
            "main_image": image.file_path if image else None,
            "image_alt": image.alt if image else product.name,
            "price_tiers": [
                {"min_qty": tier.min_qty, "price_kop": tier.price_kop}
                for tier in tiers.get(product.id, [])
            ],
        })
        response.append(payload)
    return response


@router.get("/products", response_model=list[ProductOut])
async def products(
    category: str | None = None,
    in_stock: bool | None = None,
    min_price_kop: int | None = Query(default=None, ge=0),
    max_price_kop: int | None = Query(default=None, ge=0),
    sort: str = Query(default="newest", pattern="^(newest|price_asc|price_desc|name)$"),
    limit: int = Query(default=24, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_session),
) -> list[Product]:
    statement = select(Product).where(Product.is_active.is_(True))
    if category:
        statement = statement.join(Category, Category.id == Product.category_id).where(
            Category.slug == category,
            Category.is_active.is_(True),
        )
    if in_stock is True:
        statement = statement.where(Product.stock_quantity > Product.reserved_quantity)
    if in_stock is False:
        statement = statement.where(Product.stock_quantity <= Product.reserved_quantity)
    if min_price_kop is not None:
        statement = statement.where(Product.price_kop >= min_price_kop)
    if max_price_kop is not None:
        statement = statement.where(Product.price_kop <= max_price_kop)
    ordering = {
        "newest": Product.created_at.desc(),
        "price_asc": Product.price_kop.asc(),
        "price_desc": Product.price_kop.desc(),
        "name": Product.name.asc(),
    }[sort]
    result = await session.execute(statement.order_by(ordering).limit(limit).offset(offset))
    return list(result.scalars())


@router.get("/products/{slug}", response_model=ProductOut)
async def product_detail(
    slug: str,
    session: AsyncSession = Depends(get_session),
) -> Product:
    product = await session.scalar(
        select(Product).where(Product.slug == slug, Product.is_active.is_(True))
    )
    if product is None:
        raise HTTPException(status_code=404, detail="Товар не найден")
    return product


@router.get("/products/{slug}/details")
async def product_details(
    slug: str,
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    product = await session.scalar(
        select(Product).where(Product.slug == slug, Product.is_active.is_(True))
    )
    if product is None:
        raise HTTPException(status_code=404, detail="Товар не найден")
    image_result = await session.execute(
        select(ProductImage).where(ProductImage.product_id == product.id).order_by(
            ProductImage.sort_order
        )
    )
    tier_result = await session.execute(
        select(PriceTier).where(PriceTier.product_id == product.id).order_by(PriceTier.min_qty)
    )
    bundle_result = await session.execute(
        select(BundleItem, Product)
        .join(Product, Product.id == BundleItem.component_id)
        .where(BundleItem.bundle_id == product.id)
    )
    relations = await session.execute(
        select(ProductRelation, Product)
        .join(Product, Product.id == ProductRelation.related_id)
        .where(ProductRelation.product_id == product.id)
        .order_by(ProductRelation.sort_order)
    )
    return {
        "product": ProductOut.model_validate(product).model_dump(mode="json"),
        "images": [
            {"file_path": image.file_path, "is_main": image.is_main, "alt": image.alt}
            for image in image_result.scalars()
        ],
        "price_tiers": [
            {"min_qty": tier.min_qty, "price_kop": tier.price_kop}
            for tier in tier_result.scalars()
        ],
        "bundle_items": [
            {
                "product_id": component.id,
                "sku": component.sku,
                "name": component.name,
                "quantity": item.quantity,
            }
            for item, component in bundle_result
        ],
        "related": [
            {"id": related.id, "name": related.name, "slug": related.slug, "type": relation.type}
            for relation, related in relations
        ],
    }


@router.get("/search", response_model=list[ProductOut])
async def search_products(
    q: str = Query(min_length=1, max_length=120),
    limit: int = Query(default=24, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
) -> list[Product]:
    fts_query = build_fts_query(q)
    if not fts_query:
        return []
    if session.bind and session.bind.dialect.name == "sqlite":
        statement = text(
            """
            SELECT p.id FROM product_search
            JOIN products p ON p.id = CAST(product_search.product_id AS INTEGER)
            WHERE product_search MATCH :query AND p.is_active = 1
            ORDER BY bm25(product_search), p.id DESC LIMIT :limit
            """
        )
        try:
            ids_result = await session.execute(
                statement, {"query": fts_query, "limit": limit}
            )
            ids = [int(value) for value in ids_result.scalars()]
            if ids:
                products_result = await session.execute(
                    select(Product).where(Product.id.in_(ids), Product.is_active.is_(True))
                )
                by_id = {item.id: item for item in products_result.scalars()}
                return [by_id[item_id] for item_id in ids if item_id in by_id]
            return []
        except Exception:
            # Search remains available if FTS5 is unavailable on the SQLite build.
            pass
    pattern = f"%{q.replace('%', '').replace('_', '')}%"
    result = await session.execute(
        select(Product)
        .where(
            Product.is_active.is_(True),
            (Product.name.ilike(pattern))
            | (Product.short_description.ilike(pattern))
            | (Product.sku.ilike(pattern)),
        )
        .limit(limit)
    )
    return list(result.scalars())
