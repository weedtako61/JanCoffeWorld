from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.dependencies import current_user
from app.inn import validate_account, validate_bik, validate_inn
from app.models import CompanyProfile, CustomerAddress, User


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


class CustomerAddressInput(BaseModel):
    label: str = Field(default="Основной", min_length=1, max_length=80)
    recipient_name: str = Field(min_length=1, max_length=180)
    phone: str = Field(min_length=5, max_length=32)
    city: str = Field(min_length=1, max_length=180)
    address: str = Field(min_length=1, max_length=500)
    postal_code: str | None = Field(default=None, max_length=12)
    comment: str = Field(default="", max_length=1000)
    is_default: bool = False


class CustomerAddressPatch(BaseModel):
    label: str | None = Field(default=None, min_length=1, max_length=80)
    recipient_name: str | None = Field(default=None, min_length=1, max_length=180)
    phone: str | None = Field(default=None, min_length=5, max_length=32)
    city: str | None = Field(default=None, min_length=1, max_length=180)
    address: str | None = Field(default=None, min_length=1, max_length=500)
    postal_code: str | None = Field(default=None, max_length=12)
    comment: str | None = Field(default=None, max_length=1000)
    is_default: bool | None = None


def _address_dict(item: CustomerAddress) -> dict[str, object]:
    return {
        "id": item.id,
        "label": item.label,
        "recipient_name": item.recipient_name,
        "phone": item.phone,
        "city": item.city,
        "address": item.address,
        "postal_code": item.postal_code,
        "comment": item.comment,
        "is_default": item.is_default,
    }


@router.get("/addresses")
async def list_addresses(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(current_user),
) -> list[dict[str, object]]:
    result = await session.execute(
        select(CustomerAddress)
        .where(CustomerAddress.user_id == user.id)
        .order_by(CustomerAddress.is_default.desc(), CustomerAddress.updated_at.desc())
    )
    return [_address_dict(item) for item in result.scalars()]


@router.post("/addresses", status_code=201)
async def create_address(
    payload: CustomerAddressInput,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(current_user),
) -> dict[str, object]:
    count = await session.scalar(
        select(func.count(CustomerAddress.id)).where(CustomerAddress.user_id == user.id)
    )
    make_default = payload.is_default or not count
    if make_default:
        await session.execute(
            update(CustomerAddress)
            .where(CustomerAddress.user_id == user.id)
            .values(is_default=False)
        )
    address = CustomerAddress(
        user_id=user.id,
        **payload.model_dump(exclude={"is_default"}),
        is_default=make_default,
    )
    session.add(address)
    await session.commit()
    await session.refresh(address)
    return _address_dict(address)


@router.patch("/addresses/{address_id}")
async def update_address(
    address_id: int,
    payload: CustomerAddressPatch,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(current_user),
) -> dict[str, object]:
    address = await session.scalar(
        select(CustomerAddress).where(
            CustomerAddress.id == address_id,
            CustomerAddress.user_id == user.id,
        )
    )
    if address is None:
        raise HTTPException(status_code=404, detail="Адрес не найден")
    changes = payload.model_dump(exclude_unset=True)
    if changes.get("is_default") is True:
        await session.execute(
            update(CustomerAddress)
            .where(CustomerAddress.user_id == user.id)
            .values(is_default=False)
        )
    required_fields = {"label", "recipient_name", "phone", "city", "address"}
    for key, value in changes.items():
        if key == "is_default":
            continue
        if key in required_fields and value is None:
            raise HTTPException(status_code=422, detail=f"Поле {key} не может быть пустым")
        setattr(address, key, value)
    if "is_default" in changes:
        address.is_default = bool(changes["is_default"])
    await session.commit()
    await session.refresh(address)
    return _address_dict(address)


@router.delete("/addresses/{address_id}", status_code=204)
async def delete_address(
    address_id: int,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(current_user),
) -> None:
    address = await session.scalar(
        select(CustomerAddress).where(
            CustomerAddress.id == address_id,
            CustomerAddress.user_id == user.id,
        )
    )
    if address is None:
        raise HTTPException(status_code=404, detail="Адрес не найден")
    was_default = address.is_default
    await session.delete(address)
    await session.flush()
    if was_default:
        replacement = await session.scalar(
            select(CustomerAddress)
            .where(CustomerAddress.user_id == user.id)
            .order_by(CustomerAddress.updated_at.desc(), CustomerAddress.id.desc())
            .limit(1)
        )
        if replacement is not None:
            replacement.is_default = True
    await session.commit()
