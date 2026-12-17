from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.schemas import CartOut, CartRecalculateRequest
from app.services.cart import recalculate_cart


router = APIRouter(prefix="/api/cart", tags=["Корзина"])


@router.post("/recalculate", response_model=CartOut)
async def recalculate(
    payload: CartRecalculateRequest,
    session: AsyncSession = Depends(get_session),
) -> CartOut:
    try:
        return await recalculate_cart(session, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
