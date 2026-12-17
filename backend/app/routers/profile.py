from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.dependencies import current_user
from app.inn import validate_account, validate_bik, validate_inn
from app.models import CompanyProfile, User


router = APIRouter(prefix="/api/profile", tags=["Профиль покупателя"])


class CompanyProfileInput(BaseModel):
    inn: str = Field(min_length=10, max_length=12)
    kpp: str | None = Field(default=None, max_length=9)
    ogrn: str | None = Field(default=None, max_length=15)
    name: str = Field(min_length=2, max_length=255)
    legal_address: str = Field(default="", max_length=500)
    bank_name: str | None = Field(default=None, max_length=255)
    bik: str | None = Field(default=None, max_length=9)
    account: str | None = Field(default=None, max_length=20)
    corr_account: str | None = Field(default=None, max_length=20)
    director: str | None = Field(default=None, max_length=180)

    @field_validator("inn")
    @classmethod
    def valid_inn(cls, value: str) -> str:
        if not validate_inn(value):
            raise ValueError("Некорректный ИНН")
        return value

    @field_validator("bik")
    @classmethod
    def valid_bik(cls, value: str | None) -> str | None:
        if value and not validate_bik(value):
            raise ValueError("БИК должен содержать 9 цифр")
        return value

    @field_validator("account", "corr_account")
    @classmethod
    def valid_account(cls, value: str | None) -> str | None:
        if value and not validate_account(value):
            raise ValueError("Банковский счёт должен содержать 20 цифр")
        return value


@router.get("/company")
async def get_company_profile(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(current_user),
) -> dict[str, object] | None:
    profile = await session.get(CompanyProfile, user.id)
    if profile is None:
        return None
    return {
        "inn": profile.inn,
        "kpp": profile.kpp,
        "ogrn": profile.ogrn,
        "name": profile.name,
        "legal_address": profile.legal_address,
        "bank_name": profile.bank_name,
        "bik": profile.bik,
        "account": profile.account,
        "corr_account": profile.corr_account,
        "director": profile.director,
    }


@router.put("/company")
async def save_company_profile(
    payload: CompanyProfileInput,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(current_user),
) -> dict[str, object]:
    profile = await session.get(CompanyProfile, user.id)
    fields = payload.model_dump()
    if profile is None:
        profile = CompanyProfile(user_id=user.id, **fields)
        session.add(profile)
    else:
        for key, value in fields.items():
            setattr(profile, key, value)
    await session.commit()
    return {"saved": True, "inn": profile.inn, "name": profile.name}
