from __future__ import annotations

from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import DrinkRecipe, DrinkRecipeItem, Product
from app.schemas import DrinkCostLine, DrinkCostOut, DrinkCostRequest


UNIT_FACTORS: dict[str, Decimal] = {
    "г": Decimal("1"),
    "кг": Decimal("1000"),
    "мл": Decimal("1"),
    "л": Decimal("1000"),
    "шт": Decimal("1"),
}


def convert_consumption(quantity: Decimal, supplied_unit: str, base_unit: str) -> Decimal:
    if supplied_unit not in UNIT_FACTORS or base_unit not in UNIT_FACTORS:
        raise ValueError(f"Неизвестная единица измерения: {supplied_unit} / {base_unit}")
    family = "mass" if supplied_unit in {"г", "кг"} else (
        "volume" if supplied_unit in {"мл", "л"} else "count"
    )
    base_family = "mass" if base_unit in {"г", "кг"} else (
        "volume" if base_unit in {"мл", "л"} else "count"
    )
    if family != base_family:
        raise ValueError("Единицы измерения ингредиента несовместимы")
    canonical = quantity * UNIT_FACTORS[supplied_unit]
    return canonical / UNIT_FACTORS[base_unit]


async def calculate_drink_cost(
    session: AsyncSession, request: DrinkCostRequest
) -> DrinkCostOut:
    lines: list[DrinkCostLine] = []
    total_cost = 0
    for item in request.items:
        product = await session.get(Product, item.product_id)
        if product is None or not product.is_active:
            raise ValueError(f"Ингредиент {item.product_id} недоступен")
        supplied_unit = item.unit or product.base_unit
        consumption = convert_consumption(item.quantity, supplied_unit, product.base_unit)
        pack_units = Decimal(product.units_per_pack)
        if pack_units <= 0:
            raise ValueError(f"У товара {product.sku} неверно задана фасовка")
        cost = int(
            (Decimal(product.price_kop) * consumption / pack_units).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP
            )
        )
        unit_cost = int(
            (Decimal(product.price_kop) / pack_units).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP
            )
        )
        total_cost += cost
        lines.append(
            DrinkCostLine(
                product_id=product.id,
                name=product.name,
                quantity=item.quantity,
                unit_cost_kop=unit_cost,
                cost_kop=cost,
            )
        )
    selling = int(
        (Decimal(total_cost) * (Decimal("100") + request.markup_percent) / Decimal("100")).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP
        )
    )
    margin = selling - total_cost
    margin_percent = (
        (Decimal(margin) * Decimal("100") / Decimal(selling)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        if selling
        else Decimal("0")
    )
    return DrinkCostOut(
        items=lines,
        cost_kop=total_cost,
        selling_price_kop=selling,
        margin_kop=margin,
        margin_percent=margin_percent,
    )


async def recipe_detail(session: AsyncSession, recipe_id: int) -> dict[str, object]:
    recipe = await session.get(DrinkRecipe, recipe_id)
    if recipe is None or not recipe.is_active:
        raise ValueError("Шаблон напитка не найден")
    rows = await session.execute(
        select(DrinkRecipeItem, Product)
        .join(Product, Product.id == DrinkRecipeItem.product_id)
        .where(DrinkRecipeItem.recipe_id == recipe_id)
    )
    return {
        "id": recipe.id,
        "name": recipe.name,
        "slug": recipe.slug,
        "suggested_markup_percent": recipe.suggested_markup_percent,
        "items": [
            {
                "product_id": product.id,
                "quantity": entry.quantity,
                "unit": entry.unit,
            }
            for entry, product in rows
        ],
    }


def packs_needed(consumption: Decimal, units_per_pack: Decimal) -> int:
    if consumption <= 0 or units_per_pack <= 0:
        raise ValueError("Расход и фасовка должны быть положительными")
    return int((consumption / units_per_pack).to_integral_value(rounding=ROUND_CEILING))
