from __future__ import annotations

from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict[str, Any]


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    name: str = Field(min_length=1, max_length=180)
    phone: str | None = Field(default=None, max_length=32)


class ProductOut(ORMModel):
    id: int
    sku: str
    category_id: int
    name: str
    slug: str
    short_description: str
    description_html: str = ""
    price_kop: int
    vat_rate: str
    base_unit: str
    units_per_pack: Decimal
    stock_quantity: Decimal
    reserved_quantity: Decimal
    availability: str
    lead_time_text: str | None
    is_service: bool = False
    is_bundle: bool
    is_marked: bool
    attributes: dict[str, Any]
    seo_title: str | None = None
    seo_description: str | None = None
    is_demo: bool


class CartItemIn(BaseModel):
    product_id: int
    quantity: Decimal = Field(gt=0, le=Decimal("9999"))


class CartRecalculateRequest(BaseModel):
    items: list[CartItemIn] = Field(min_length=1, max_length=100)


class CartLineOut(BaseModel):
    product_id: int
    sku: str
    name: str
    quantity: Decimal
    unit_price_kop: int
    line_total_kop: int
    vat_kop: int
    available_quantity: Decimal
    availability: str
    warning: str | None = None


class CartOut(BaseModel):
    items: list[CartLineOut]
    subtotal_kop: int
    vat_total_kop: int
    total_kop: int


class OrderCreateItem(BaseModel):
    product_id: int
    quantity: Decimal = Field(gt=0, le=Decimal("9999"))


class OrderCreateRequest(BaseModel):
    items: list[OrderCreateItem] = Field(min_length=1, max_length=100)
    customer_type: Literal["person", "company"] = "person"
    contact_name: str = Field(min_length=1, max_length=180)
    phone: str = Field(min_length=5, max_length=32)
    email: EmailStr
    company_inn: str | None = Field(default=None, max_length=12)
    company_kpp: str | None = Field(default=None, max_length=9)
    company_name: str | None = Field(default=None, max_length=255)
    company_legal_address: str | None = Field(default=None, max_length=500)
    delivery_method: Literal["pickup", "cdek", "dellin", "pek", "manual"] = "pickup"
    delivery_city: str = Field(default="", max_length=180)
    delivery_address: str = Field(default="", max_length=500)
    payment_method: Literal["online", "invoice"] = "online"
    customer_comment: str = Field(default="", max_length=3000)
    personal_data_consent: bool = False
    offer_consent: bool = False

    @field_validator("company_inn")
    @classmethod
    def normalize_inn(cls, value: str | None) -> str | None:
        return "".join(character for character in value if character.isdigit()) if value else None


class OrderOut(ORMModel):
    id: int
    order_number: str | None
    status: str
    payment_status: str
    subtotal_kop: int
    vat_total_kop: int
    total_kop: int
    delivery_cost_kop: int | None
    delivery_cost_status: str
    created_at: Any


class DrinkIngredientIn(BaseModel):
    product_id: int
    quantity: Decimal = Field(gt=0, le=Decimal("9999"))
    unit: str | None = Field(default=None, max_length=12)


class DrinkCostRequest(BaseModel):
    items: list[DrinkIngredientIn] = Field(min_length=1, max_length=50)
    markup_percent: Decimal = Field(default=Decimal("250"), ge=0, le=10000)


class DrinkCostLine(BaseModel):
    product_id: int
    name: str
    quantity: Decimal
    unit_cost_kop: int
    cost_kop: int


class DrinkCostOut(BaseModel):
    items: list[DrinkCostLine]
    cost_kop: int
    selling_price_kop: int
    margin_kop: int
    margin_percent: Decimal


class StatusUpdateRequest(BaseModel):
    status: str
    comment: str = ""
    tracking_number: str | None = None


class StockAdjustmentRequest(BaseModel):
    quantity: Decimal
    reason: Literal["receipt", "manual_correction", "inventory"]
    comment: str = ""



class ClaimOrderRequest(BaseModel):
    order_number: str = Field(min_length=1, max_length=32)
    guest_token: str = Field(min_length=20, max_length=2048)
    email: EmailStr
    name: str = Field(min_length=1, max_length=180)
    password: str = Field(min_length=12, max_length=128)


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)
