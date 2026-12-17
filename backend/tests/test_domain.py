from decimal import Decimal

import pytest

from app.inn import validate_account, validate_bik, validate_inn
from app.pricing import calculate_vat_included
from app.search import build_fts_query, normalize_search_text
from app.services.calculator import convert_consumption, packs_needed
from app.services.orders import STATUS_TRANSITIONS, add_business_days
from datetime import datetime, timezone


def test_search_normalizes_yo_and_prefixes() -> None:
    assert normalize_search_text("КОФЁЙНЫЙ  БАР") == "кофейный бар"
    assert build_fts_query("Кофе мол") == '"кофе"* AND "мол"*'


@pytest.mark.parametrize(
    ("amount", "rate", "expected"),
    [(12200, "22", 2200), (11000, "10", 1000), (10000, "none", 0), (10500, "5", 500)],
)
def test_vat_included_rounding(amount: int, rate: str, expected: int) -> None:
    assert calculate_vat_included(amount, rate) == expected


def test_inn_checksum_examples() -> None:
    assert validate_inn("7707083893")
    assert validate_inn("500100732259")
    assert not validate_inn("7707083894")
    assert not validate_inn("1234567890")


def test_bank_details_validation() -> None:
    assert validate_bik("044525225")
    assert not validate_bik("44525225")
    assert validate_account("40702810900000000001")
    assert not validate_account("123")


def test_unit_conversion_and_pack_rounding() -> None:
    assert convert_consumption(Decimal("0.15"), "л", "мл") == Decimal("150")
    assert convert_consumption(Decimal("18"), "г", "кг") == Decimal("0.018")
    assert packs_needed(Decimal("1500"), Decimal("1000")) == 2


def test_status_transitions_are_explicit() -> None:
    assert "paid" in STATUS_TRANSITIONS["awaiting_payment"]
    assert "completed" not in STATUS_TRANSITIONS["new"]
    assert STATUS_TRANSITIONS["completed"] == set()


def test_add_business_days_skips_weekend() -> None:
    start = datetime(2026, 12, 18, 10, tzinfo=timezone.utc)  # Friday
    assert add_business_days(start, 1).weekday() == 0
    assert add_business_days(start, 5).weekday() == 4
