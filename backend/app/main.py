from __future__ import annotations

import os
from typing import Any

from fastapi import FastAPI


COMPANY_NAME = os.getenv("COMPANY_NAME", "JanCoffeWorld")

app = FastAPI(
    title=COMPANY_NAME,
    description="API интернет-магазина JanCoffeWorld.",
    version="0.1.0",
)


@app.get("/", tags=["system"])
def root() -> dict[str, str]:
    return {
        "service": COMPANY_NAME,
        "status": "bootstrap",
        "message": "Сервис JanCoffeWorld запущен.",
    }


@app.get("/health", tags=["system"])
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": COMPANY_NAME,
    }
