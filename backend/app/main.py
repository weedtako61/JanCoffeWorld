from __future__ import annotations

from contextlib import asynccontextmanager
from collections.abc import AsyncIterator
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import engine, get_session
from app.rate_limit import RateLimitMiddleware
from app.routers import (
    admin, admin_workspace, auth, calculator, cart, catalog, health, images,
    integrations, orders, pages, profile,
)
from app.tasks import start_scheduler, stop_scheduler


settings.validate()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    start_scheduler()
    try:
        yield
    finally:
        stop_scheduler()
        await engine.dispose()


app = FastAPI(
    title=settings.company_name,
    description="API интернет-магазина JanCoffeWorld.",
    version="0.3.0",
    lifespan=lifespan,
)
Path(settings.media_dir).mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=str(settings.media_dir), check_dir=False), name="media")
app.add_middleware(RateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Idempotence-Key", "X-Order-Access-Token"],
)


@app.get("/", tags=["system"])
async def root() -> dict[str, str]:
    return {
        "service": settings.company_name,
        "status": "ready",
        "message": "API JanCoffeWorld работает.",
    }


@app.get("/health", tags=["system"])
async def health_check(
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    await session.execute(text("SELECT 1"))
    return {"status": "ok", "service": settings.company_name}


@app.middleware("http")
async def validate_cookie_origin(request: Request, call_next):
    protected = request.url.path in {"/api/auth/refresh", "/api/auth/logout"}
    origin = request.headers.get("origin")
    if protected and origin and origin.rstrip("/") not in settings.cors_origins:
        return JSONResponse(
            status_code=403,
            content={"detail": "Недопустимый источник запроса"},
        )
    return await call_next(request)


app.include_router(auth.router)
app.include_router(profile.router)
app.include_router(catalog.router)
app.include_router(cart.router)
app.include_router(health.router)
app.include_router(orders.router)
app.include_router(admin_workspace.router)
app.include_router(admin.router)
app.include_router(calculator.router)
app.include_router(pages.router)
app.include_router(integrations.router)
app.include_router(images.router)
