from __future__ import annotations

import csv
import json
import os
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import settings
from app.models import (
    BundleItem,
    Category,
    CategoryAttribute,
    DrinkRecipe,
    DrinkRecipeItem,
    Page,
    Product,
    ProductImage,
    Setting,
    User,
)
from app.security import hash_password


ROOT = Path(__file__).resolve().parent
NOMENCLATURE = ROOT / "data" / "nomenclature.csv"


CATEGORIES = [
    ("Открыть кофейню под ключ", "sets", None, 10, True),
    ("Кофе, чай и основа для напитков", "drinks", None, 20, True),
    ("Зерновой кофе HoReCa", "coffee", "drinks", 21, True),
    ("Чай, матча и какао", "tea", "drinks", 22, True),
    ("Сиропы, пюре и молоко", "syrups", None, 30, True),
    ("Профессиональное оборудование и водоподготовка", "equipment", None, 40, True),
    ("Аксессуары и инвентарь баристы", "accessories", None, 50, True),
    ("Одноразовая посуда и упаковка To-Go", "togo", None, 60, True),
    ("Химия, сервис и ремкомплекты для регионов", "service", None, 70, True),
    ("Вывески, мебель и интерьер", "future-signage", None, 99, False),
]


ATTRIBUTE_DEFINITIONS = {
    "coffee": [
        ("composition", "Состав", "enum", None, ["100% арабика", "смесь арабики и робусты"]),
        ("roast", "Тип обжарки", "enum", None, ["светлая", "средняя", "тёмная"]),
    ],
    "togo": [
        ("diameter_mm", "Диаметр", "enum", "мм", [80, 90, 95]),
    ],
    "accessories": [
        ("holder_diameter_mm", "Диаметр холдера", "number", "мм", None),
    ],
}


DEFAULT_SETTINGS = {
    "seller_name": "",
    "seller_inn": "",
    "seller_ogrn": "",
    "seller_address": "",
    "seller_bank_name": "",
    "seller_bik": "",
    "seller_account": "",
    "seller_corr_account": "",
    "vat_mode": "not_configured",
    "vat_rates": {"none": 0, "5": 5, "7": 7, "10": 10, "22": 22},
    "free_delivery_threshold_kop": 0,
    "company_min_order_kop": 0,
    "invoice_valid_business_days": settings.invoice_reservation_business_days,
    "online_reservation_minutes": settings.online_reservation_minutes,
    "low_stock_notification_enabled": True,
    "currency": "RUB",
    "timezone": "Europe/Moscow",
    "legal_review_required": True,
    "seller_tax_system_code": None,
}


LEGAL_PAGES = [
    ("privacy", "Политика конфиденциальности"),
    ("personal-data-consent", "Согласие на обработку персональных данных"),
    ("cookies", "Политика cookie"),
    ("offer", "Публичная оферта"),
    ("delivery-payment", "Доставка и оплата"),
    ("returns", "Возврат"),
    ("contacts", "Контакты и реквизиты продавца"),
]


BUNDLES = {
    "SET-001": {
        "EQP-001": 1, "EQP-002": 1, "EQP-003": 1, "EQP-004": 1,
        "ACC-001": 1, "ACC-002": 1, "COF-001": 6, "CUP-001": 1, "LID-001": 1,
    },
    "SET-002": {
        "EQP-001": 1, "EQP-002": 2, "EQP-005": 1, "EQP-004": 1,
        "ACC-001": 2, "ACC-002": 2, "COF-001": 12, "CUP-001": 2, "LID-001": 2,
    },
    "SET-003": {
        "EQP-001": 1, "EQP-007": 1, "EQP-003": 1, "EQP-004": 1,
        "ACC-001": 1, "ACC-002": 1, "COF-001": 5, "CUP-002": 1, "LID-002": 1,
    },
}


def _category_slug(raw: str) -> str:
    return raw.strip().lower()


async def _upsert_category(session: AsyncSession) -> dict[str, Category]:
    by_slug: dict[str, Category] = {}
    for name, slug, parent_slug, sort_order, active in CATEGORIES:
        parent_id = by_slug[parent_slug].id if parent_slug else None
        category = await session.scalar(select(Category).where(Category.slug == slug))
        if category is None:
            category = Category(
                name=name,
                slug=slug,
                parent_id=parent_id,
                sort_order=sort_order,
                is_active=active,
            )
            session.add(category)
        else:
            category.name = name
            category.parent_id = parent_id
            category.sort_order = sort_order
            category.is_active = active
        await session.flush()
        by_slug[slug] = category
    return by_slug


async def _seed_attributes(session: AsyncSession, categories: dict[str, Category]) -> None:
    for slug, definitions in ATTRIBUTE_DEFINITIONS.items():
        for key, label, kind, unit, options in definitions:
            record = await session.scalar(
                select(CategoryAttribute).where(
                    CategoryAttribute.category_id == categories[slug].id,
                    CategoryAttribute.key == key,
                )
            )
            if record is None:
                record = CategoryAttribute(
                    category_id=categories[slug].id,
                    key=key,
                    label=label,
                    type=kind,
                    unit=unit,
                    options=options,
                    is_filterable=True,
                )
                session.add(record)
            else:
                record.label = label
                record.type = kind
                record.unit = unit
                record.options = options
                record.is_filterable = True


async def _seed_products(
    session: AsyncSession, categories: dict[str, Category]
) -> dict[str, Product]:
    products: dict[str, Product] = {}
    with NOMENCLATURE.open("r", encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        required = {"sku", "category", "name", "price_rub", "units_per_pack", "base_unit"}
        if not required.issubset(reader.fieldnames or set()):
            raise RuntimeError("В nomenclature.csv отсутствуют обязательные столбцы")
        rows = list(reader)
    if len(rows) != 75:
        raise RuntimeError(f"Стартовый каталог должен содержать 75 позиций, найдено: {len(rows)}")
    for row in rows:
        sku = row["sku"].strip().upper()
        category_slug = _category_slug(row["category"])
        if category_slug == "coffee":
            category_slug = "coffee"
        if category_slug == "tea":
            category_slug = "tea"
        category = categories.get(category_slug)
        if category is None:
            raise RuntimeError(f"Неизвестная категория {category_slug} у {sku}")
        price_kop = int((Decimal(row["price_rub"]) * 100).quantize(Decimal("1")))
        product = await session.scalar(select(Product).where(Product.sku == sku))
        attributes = json.loads(row.get("attributes_json") or "{}")
        fields = {
            "category_id": category.id,
            "name": row["name"].strip(),
            "slug": sku.lower().replace("-", "-"),
            "short_description": row.get("pack_description", "").strip(),
            "description_html": "",
            "price_kop": price_kop,
            "purchase_price_kop": None,
            "vat_rate": row.get("vat_rate", "22").strip(),
            "base_unit": row.get("base_unit", "шт").strip(),
            "units_per_pack": Decimal(row.get("units_per_pack") or "1"),
            "stock_quantity": Decimal(row.get("stock") or "0"),
            "reserved_quantity": Decimal("0"),
            "low_stock_threshold": Decimal("5"),
            "availability": "in_stock" if Decimal(row.get("stock") or "0") > 0 else "preorder",
            "lead_time_text": "7–10 дней",
            "is_service": False,
            "is_bundle": sku.startswith("SET-"),
            "weight_g": int(row["weight_g"]) if row.get("weight_g") else None,
            "length_mm": int(row["length_mm"]) if row.get("length_mm") else None,
            "width_mm": int(row["width_mm"]) if row.get("width_mm") else None,
            "height_mm": int(row["height_mm"]) if row.get("height_mm") else None,
            "is_marked": row.get("is_marked", "").lower() in {"true", "1", "yes"},
            "gtin": None,
            "attributes": attributes,
            "is_active": True,
            "is_demo": True,
        }
        if product is None:
            product = Product(sku=sku, **fields)
            session.add(product)
        else:
            for key, value in fields.items():
                setattr(product, key, value)
        await session.flush()
        products[sku] = product
    return products


async def _seed_bundles(session: AsyncSession, products: dict[str, Product]) -> None:
    for bundle_sku, contents in BUNDLES.items():
        bundle = products[bundle_sku]
        for component_sku, quantity in contents.items():
            component = products[component_sku]
            item = await session.scalar(
                select(BundleItem).where(
                    BundleItem.bundle_id == bundle.id,
                    BundleItem.component_id == component.id,
                )
            )
            if item is None:
                session.add(
                    BundleItem(
                        bundle_id=bundle.id,
                        component_id=component.id,
                        quantity=Decimal(quantity),
                    )
                )
            else:
                item.quantity = Decimal(quantity)


async def _seed_images(session: AsyncSession, products: dict[str, Product]) -> None:
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return
    placeholder = settings.media_dir / "placeholders" / "product.webp"
    placeholder.parent.mkdir(parents=True, exist_ok=True)
    if not placeholder.exists():
        image = Image.new("RGB", (640, 640), (239, 232, 224))
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((80, 80, 560, 560), radius=36, fill=(82, 53, 40))
        draw.text((190, 285), "JanCoffeWorld", fill=(255, 255, 255))
        image.save(placeholder, "WEBP", quality=85)
    relative_path = str(placeholder.relative_to(settings.media_dir))
    for product in products.values():
        existing = await session.scalar(
            select(ProductImage).where(
                ProductImage.product_id == product.id,
                ProductImage.is_main.is_(True),
            )
        )
        if existing is None:
            session.add(
                ProductImage(
                    product_id=product.id,
                    file_path=relative_path,
                    is_main=True,
                    sort_order=0,
                    alt=product.name,
                )
            )


async def _seed_recipes(session: AsyncSession, products: dict[str, Product]) -> None:
    definitions = [
        ("Эспрессо", "espresso", [("COF-001", "18", "г")], "200"),
        (
            "Капучино",
            "cappuccino",
            [("COF-001", "18", "г"), ("MLK-001", "150", "мл")],
            "250",
        ),
        (
            "Латте",
            "latte",
            [("COF-001", "18", "г"), ("MLK-001", "220", "мл")],
            "250",
        ),
    ]
    for name, slug, items, markup in definitions:
        recipe = await session.scalar(select(DrinkRecipe).where(DrinkRecipe.slug == slug))
        if recipe is None:
            recipe = DrinkRecipe(
                name=name,
                slug=slug,
                suggested_markup_percent=Decimal(markup),
                is_active=True,
            )
            session.add(recipe)
            await session.flush()
        else:
            recipe.name = name
            recipe.suggested_markup_percent = Decimal(markup)
        for sku, quantity, unit in items:
            product = products[sku]
            recipe_item = await session.scalar(
                select(DrinkRecipeItem).where(
                    DrinkRecipeItem.recipe_id == recipe.id,
                    DrinkRecipeItem.product_id == product.id,
                )
            )
            if recipe_item is None:
                session.add(
                    DrinkRecipeItem(
                        recipe_id=recipe.id,
                        product_id=product.id,
                        quantity=Decimal(quantity),
                        unit=unit,
                    )
                )
            else:
                recipe_item.quantity = Decimal(quantity)
                recipe_item.unit = unit


async def _seed_settings_pages(session: AsyncSession) -> None:
    for key, value in DEFAULT_SETTINGS.items():
        setting = await session.get(Setting, key)
        if setting is None:
            session.add(Setting(key=key, value=value))
    legal_html = (
        "<p><strong>Шаблон документа. Обязательно проверить у юриста перед публикацией.</strong></p>"
        "<p>Продавец: {{ seller_name }}. ИНН: {{ seller_inn }}. "
        "Адрес: {{ seller_address }}.</p>"
        "<p>Заполните сведения о продавце, сроки, порядок и основания обработки данных, "
        "контакт для обращений и иные условия, применимые к деятельности JanCoffeWorld.</p>"
    )
    for slug, title in LEGAL_PAGES:
        page = await session.scalar(select(Page).where(Page.slug == slug))
        if page is None:
            session.add(
                Page(
                    slug=slug,
                    title=title,
                    content_html=legal_html,
                    version="template-1",
                    is_published=False,
                )
            )


async def _seed_admin(session: AsyncSession) -> None:
    email = os.getenv("ADMIN_EMAIL", "").strip().lower()
    password = os.getenv("ADMIN_PASSWORD", "")
    if not email or not password:
        print("ADMIN_EMAIL/ADMIN_PASSWORD не заданы: создание администратора пропущено.")
        return
    if len(password) < 12:
        raise RuntimeError("ADMIN_PASSWORD должен содержать минимум 12 символов")
    user = await session.scalar(select(User).where(User.email == email))
    if user is None:
        session.add(
            User(
                email=email,
                name="Администратор",
                password_hash=hash_password(password),
                role="admin",
                is_active=True,
                must_change_password=True,
            )
        )
    else:
        user.role = "admin"
        user.is_active = True


async def seed(session: AsyncSession) -> None:
    categories = await _upsert_category(session)
    await _seed_attributes(session, categories)
    products = await _seed_products(session, categories)
    await _seed_bundles(session, products)
    await _seed_images(session, products)
    await _seed_recipes(session, products)
    await _seed_settings_pages(session)
    await _seed_admin(session)
    await session.commit()
    print(f"Seed JanCoffeWorld завершён: {len(products)} demo-позиций.")


async def main() -> None:
    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    async_session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    try:
        async with async_session() as session:
            await seed(session)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())
