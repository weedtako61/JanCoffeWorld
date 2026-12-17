from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.models import DrinkRecipe
from app.schemas import DrinkCostRequest, DrinkCostOut
from app.services.calculator import calculate_drink_cost, recipe_detail


router = APIRouter(prefix="/api/calculator", tags=["Калькулятор"])


@router.get("/recipes")
async def recipes(
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, object]]:
    result = await session.execute(
        select(DrinkRecipe).where(DrinkRecipe.is_active.is_(True)).order_by(DrinkRecipe.name)
    )
    return [
        {
            "id": recipe.id,
            "name": recipe.name,
            "slug": recipe.slug,
            "suggested_markup_percent": recipe.suggested_markup_percent,
        }
        for recipe in result.scalars()
    ]


@router.get("/recipes/{recipe_id}")
async def recipe(
    recipe_id: int,
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    try:
        return await recipe_detail(session, recipe_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/cost", response_model=DrinkCostOut)
async def cost(
    payload: DrinkCostRequest,
    session: AsyncSession = Depends(get_session),
) -> DrinkCostOut:
    try:
        return await calculate_drink_cost(session, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
