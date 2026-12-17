from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.models import Page


router = APIRouter(prefix="/api/pages", tags=["Информационные страницы"])


@router.get("/{slug}")
async def page(
    slug: str,
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    record = await session.scalar(
        select(Page).where(Page.slug == slug, Page.is_published.is_(True))
    )
    if record is None:
        raise HTTPException(status_code=404, detail="Страница не найдена")
    return {
        "slug": record.slug,
        "title": record.title,
        "content_html": record.content_html,
        "version": record.version,
    }
