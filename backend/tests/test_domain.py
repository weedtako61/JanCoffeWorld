from decimal import Decimal

import pytest

from app.inn import validate_account, validate_bik, validate_inn
from app.pricing import calculate_vat_included
from app.search import build_fts_query, normalize_search_text
from app.services.calculator import convert_consumption, packs_needed
from app.services.orders import STATUS_TRANSITIONS, add_business_days
from app.services.providers import (
    ProviderError,
    build_dellin_calculation_payload,
    parse_dellin_calculation_response,
)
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


def test_dellin_calculation_request_matches_documented_api_shape() -> None:
    payload = build_dellin_calculation_payload(
        {
            "derival_address": "Москва, Москва, ул. Ленина, 5",
            "arrival_address": "Тверская обл., Тверь, ул. Советская, 10",
            "quantity": 2,
            "length_m": "0.5",
            "width_m": "0.4",
            "height_m": "0.3",
            "weight_kg": "50",
            "max_package_weight_kg": "25",
            "hazard_class": "0",
        },
        "test-app-key",
    )

    assert payload["appkey"] == "test-app-key"
    assert payload["delivery"]["deliveryType"] == {"type": "auto"}
    assert payload["delivery"]["derival"]["variant"] == "address"
    assert payload["delivery"]["derival"]["address"]["search"].startswith("Москва")
    assert payload["delivery"]["arrival"]["address"]["search"].startswith("Тверская")
    assert payload["cargo"]["quantity"] == 2
    assert payload["cargo"]["totalWeight"] == 50.0
    assert payload["cargo"]["weight"] == 25.0
    assert payload["cargo"]["totalVolume"] == 0.12


def test_dellin_requires_piece_weight_for_multiple_packages() -> None:
    with pytest.raises(ProviderError, match="max_package_weight_kg"):
        build_dellin_calculation_payload(
            {
                "derival_address": "Москва, Москва, ул. Ленина, 5",
                "arrival_address": "Тверь, Тверь, ул. Советская, 10",
                "quantity": 2,
                "length_m": "0.5",
                "width_m": "0.4",
                "height_m": "0.3",
                "weight_kg": "50",
            },
            "test-app-key",
        )


def test_dellin_response_uses_total_price_in_kopecks() -> None:
    quote = parse_dellin_calculation_response(
        {
            "metadata": {"status": 200},
            "data": {
                "price": "1680",
                "deliveryTerm": 4,
                "priceMinimal": "auto",
            },
        }
    )

    assert quote.status == "calculated"
    assert quote.provider == "dellin"
    assert quote.cost_kop == 168000
    assert quote.details["delivery_term_days"] == 4


def test_dellin_response_without_total_price_requires_manager() -> None:
    quote = parse_dellin_calculation_response(
        {"metadata": {"status": 200}, "data": {"information": ["Нужен менеджер"]}}
    )

    assert quote.status == "waiting_manager"
    assert quote.cost_kop is None
