from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from app.models import Product


ZERO = Decimal("0")
CENT = Decimal("1")


def money_round(value: Decimal) -> int:
    return int(value.quantize(CENT, rounding=ROUND_HALF_UP))


def calculate_vat_included(amount_kop: int, vat_rate: str) -> int:
    if vat_rate in {"none", "0", ""}:
        return 0
    rate = Decimal(vat_rate)
    return money_round(Decimal(amount_kop) * rate / (Decimal("100") + rate))


def unit_price_kop(product: Product) -> int:
    pack_units = Decimal(product.units_per_pack or 1)
    if pack_units <= ZERO:
        raise ValueError("units_per_pack must be positive")
    return money_round(Decimal(product.price_kop) / pack_units)


def price_for_quantity(product: Product, quantity: Decimal, tiers: list[object]) -> int:
    applicable = [
        tier for tier in tiers
        if Decimal(getattr(tier, "min_qty")) <= quantity
    ]
    if not applicable:
        return product.price_kop
    tier = max(applicable, key=lambda item: Decimal(getattr(item, "min_qty")))
    return int(getattr(tier, "price_kop"))
