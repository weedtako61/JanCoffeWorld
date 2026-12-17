from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Protocol

import httpx

from app.config import settings


class ProviderError(RuntimeError):
    pass


@dataclass(slots=True)
class DeliveryQuote:
    status: str
    cost_kop: int | None
    provider: str
    details: dict[str, Any]


class DeliveryProvider(Protocol):
    async def calculate(self, shipment: dict[str, Any]) -> DeliveryQuote: ...
    async def create_shipment(self, shipment: dict[str, Any]) -> dict[str, Any]: ...
    async def get_tracking(self, tracking_number: str) -> dict[str, Any]: ...


class ManualProvider:
    async def calculate(self, shipment: dict[str, Any]) -> DeliveryQuote:
        return DeliveryQuote(
            status="waiting_manager",
            cost_kop=None,
            provider="manual",
            details={"message": "Стоимость доставки рассчитает менеджер"},
        )

    async def create_shipment(self, shipment: dict[str, Any]) -> dict[str, Any]:
        return {"status": "waiting_manager", "shipment": shipment}

    async def get_tracking(self, tracking_number: str) -> dict[str, Any]:
        return {"status": "manual_tracking", "tracking_number": tracking_number}


class CdekProvider:
    def __init__(self) -> None:
        self.base_url = settings.cdek_api_url.rstrip("/")
        self.client_id = settings.cdek_client_id
        self.client_secret = settings.cdek_client_secret
        self.developer_key = settings.cdek_developer_key

    async def _token(self, client: httpx.AsyncClient) -> str:
        if not self.client_id or not self.client_secret:
            raise ProviderError("СДЭК не настроен: отсутствуют ключи")
        response = await client.post(
            f"{self.base_url}/oauth/token",
            data={
                "grant_type": "client_credentials",
                "client_id": self.client_id,
                "client_secret": self.client_secret,
            },
        )
        response.raise_for_status()
        token = response.json().get("access_token")
        if not token:
            raise ProviderError("СДЭК не вернул access_token")
        return str(token)

    async def calculate(self, shipment: dict[str, Any]) -> DeliveryQuote:
        if not self.developer_key:
            raise ProviderError(
                "СВЕРИТЬ С ДОКУМЕНТАЦИЕЙ: отсутствует developer-key СДЭК"
            )
        from_code = shipment.get("from_city_code")
        to_code = shipment.get("to_city_code")
        packages = shipment.get("packages")
        if not from_code or not to_code or not packages:
            raise ProviderError(
                "Для расчёта СДЭК нужны коды городов и габариты грузовых мест"
            )
        body = {
            "type": 1,
            "currency": 1,
            "lang": "rus",
            "from_location": {"code": int(from_code)},
            "to_location": {"code": int(to_code)},
            "packages": packages,
        }
        headers = {"developer-key": self.developer_key}
        async with httpx.AsyncClient(timeout=20) as client:
            token = await self._token(client)
            headers["Authorization"] = f"Bearer {token}"
            response = await client.post(
                f"{self.base_url}/calculator/tarifflist",
                json=body,
                headers=headers,
            )
            response.raise_for_status()
            payload = response.json()
        tariffs = payload.get("tariff_codes", [])
        valid = [
            row for row in tariffs
            if isinstance(row, dict) and row.get("delivery_sum") is not None
        ]
        if not valid:
            return DeliveryQuote("waiting_manager", None, "cdek", payload)
        cheapest = min(
            valid, key=lambda row: Decimal(str(row["delivery_sum"]))
        )
        cost_kop = int(
            (Decimal(str(cheapest["delivery_sum"])) * 100).quantize(Decimal("1"))
        )
        return DeliveryQuote("calculated", cost_kop, "cdek", cheapest)

    async def create_shipment(self, shipment: dict[str, Any]) -> dict[str, Any]:
        raise ProviderError(
            "СВЕРИТЬ С ДОКУМЕНТАЦИЕЙ: создание отправления СДЭК требует "
            "полных данных грузополучателя."
        )

    async def get_tracking(self, tracking_number: str) -> dict[str, Any]:
        raise ProviderError(
            "СВЕРИТЬ С ДОКУМЕНТАЦИЕЙ: получение статусов СДЭК ещё не подключено."
        )


def build_dellin_calculation_payload(
    shipment: dict[str, Any], appkey: str
) -> dict[str, Any]:
    required = (
        "derival_address",
        "arrival_address",
        "weight_kg",
        "length_m",
        "width_m",
        "height_m",
    )
    missing = [
        field for field in required
        if shipment.get(field) in (None, "")
    ]
    if missing:
        raise ProviderError(
            "Для расчёта Деловых Линий не заполнены поля: "
            + ", ".join(missing)
        )

    try:
        quantity = int(shipment.get("quantity", 1))
        total_weight = Decimal(str(shipment["weight_kg"]))
        length = Decimal(str(shipment["length_m"]))
        width = Decimal(str(shipment["width_m"]))
        height = Decimal(str(shipment["height_m"]))
        total_volume = Decimal(
            str(
                shipment.get(
                    "total_volume_m3",
                    length * width * height * quantity,
                )
            )
        )
        delivery_type = str(shipment.get("delivery_type", "auto"))
        hazard_class = Decimal(str(shipment.get("hazard_class", "0")))
    except (TypeError, ValueError, ArithmeticError) as exc:
        raise ProviderError(
            "Некорректные вес, габариты или количество грузовых мест"
        ) from exc

    allowed_delivery_types = {"auto", "express", "letter", "avia", "small"}
    if delivery_type not in allowed_delivery_types:
        raise ProviderError("Неизвестный тип перевозки Деловых Линий")
    if quantity < 1 or min(total_weight, length, width, height, total_volume) <= 0:
        raise ProviderError(
            "Вес, габариты, объём и количество грузовых мест должны быть положительными"
        )
    if hazard_class < 0:
        raise ProviderError("Класс опасности не может быть отрицательным")

    cargo: dict[str, Any] = {
        "quantity": quantity,
        "length": float(length),
        "width": float(width),
        "height": float(height),
        "totalVolume": float(total_volume),
        "totalWeight": float(total_weight),
        "hazardClass": float(hazard_class),
    }
    max_piece_weight = shipment.get("max_package_weight_kg")
    if quantity > 1:
        if max_piece_weight in (None, ""):
            raise ProviderError(
                "Для нескольких грузовых мест укажите max_package_weight_kg"
            )
        piece_weight = Decimal(str(max_piece_weight))
        if piece_weight <= 0 or piece_weight > total_weight:
            raise ProviderError("Некорректный вес одного грузового места")
        cargo["weight"] = float(piece_weight)
    elif max_piece_weight not in (None, ""):
        piece_weight = Decimal(str(max_piece_weight))
        if piece_weight <= 0 or piece_weight > total_weight:
            raise ProviderError("Некорректный вес одного грузового места")
        cargo["weight"] = float(piece_weight)

    derival_address = str(shipment["derival_address"]).strip()
    arrival_address = str(shipment["arrival_address"]).strip()
    if len(derival_address) < 2 or len(arrival_address) < 2:
        raise ProviderError("Укажите полные адреса отправителя и получателя")

    delivery: dict[str, Any] = {
        "deliveryType": {"type": delivery_type},
        "derival": {
            "variant": "address",
            "address": {"search": derival_address},
        },
        "arrival": {
            "variant": "address",
            "address": {"search": arrival_address},
        },
    }
    if shipment.get("produce_date"):
        delivery["derival"]["produceDate"] = str(shipment["produce_date"])
    packages = shipment.get("packages")
    if packages:
        if not isinstance(packages, list):
            raise ProviderError("packages должен быть списком упаковок")
        for package in packages:
            if not isinstance(package, dict) or not package.get("uid"):
                raise ProviderError(
                    "Каждая упаковка Деловых Линий должна содержать uid"
                )
            if package.get("count") is not None and int(package["count"]) < 1:
                raise ProviderError("Количество упаковок должно быть положительным")
        delivery["packages"] = packages

    return {"appkey": appkey, "delivery": delivery, "cargo": cargo}


def parse_dellin_calculation_response(
    payload: dict[str, Any]
) -> DeliveryQuote:
    metadata = payload.get("metadata") or {}
    if metadata and str(metadata.get("status", "200")) != "200":
        raise ProviderError(
            "Деловые Линии вернули ошибку расчёта: "
            + str(metadata.get("errors") or metadata.get("status"))
        )
    data = payload.get("data") or {}
    price = data.get("price")
    if price in (None, ""):
        return DeliveryQuote(
            status="waiting_manager",
            cost_kop=None,
            provider="dellin",
            details={
                "message": (
                    "Деловые Линии не рассчитали итоговую стоимость; "
                    "требуется менеджер"
                ),
                "information": data.get("information", []),
            },
        )
    try:
        cost_kop = int(
            (Decimal(str(price)) * Decimal("100")).quantize(Decimal("1"))
        )
    except Exception as exc:
        raise ProviderError(
            "Деловые Линии вернули некорректное значение data.price"
        ) from exc
    if cost_kop < 0:
        raise ProviderError("Деловые Линии вернули отрицательную стоимость")
    return DeliveryQuote(
        status="calculated",
        cost_kop=cost_kop,
        provider="dellin",
        details={
            "delivery_term_days": data.get("deliveryTerm"),
            "price_minimal": data.get("priceMinimal"),
            "information": data.get("information", []),
            "found_addresses": data.get("foundAddresses", []),
        },
    )


class DellinProvider:
    async def calculate(self, shipment: dict[str, Any]) -> DeliveryQuote:
        if not settings.dellin_app_key:
            raise ProviderError("Деловые Линии не настроены: отсутствует APPKEY")
        body = build_dellin_calculation_payload(shipment, settings.dellin_app_key)
        async with httpx.AsyncClient(timeout=25) as client:
            response = await client.post(
                f"{settings.dellin_api_url.rstrip('/')}/v2/calculator.json",
                json=body,
            )
            response.raise_for_status()
            payload = response.json()
        if not isinstance(payload, dict):
            raise ProviderError("Деловые Линии вернули некорректный ответ")
        return parse_dellin_calculation_response(payload)

    async def create_shipment(self, shipment: dict[str, Any]) -> dict[str, Any]:
        raise ProviderError(
            "СВЕРИТЬ С ДОКУМЕНТАЦИЕЙ: оформление отправления Деловых Линий "
            "требует зарегистрированного контрагента и договорных реквизитов."
        )

    async def get_tracking(self, tracking_number: str) -> dict[str, Any]:
        raise ProviderError(
            "СВЕРИТЬ С ДОКУМЕНТАЦИЕЙ: получение статусов Деловых Линий "
            "требует авторизации и настроенного контрагента."
        )


class PaymentProvider(Protocol):
    async def create_payment(
        self,
        order_id: int,
        amount_kop: int,
        email: str,
        *,
        receipt_items: list[dict[str, Any]] | None = None,
        idempotence_key: str | None = None,
        payment_method_type: str = "sbp",
    ) -> dict[str, Any]: ...

    async def get_payment(self, payment_id: str) -> dict[str, Any]: ...


VAT_RECEIPT_CODES = {
    "none": 1,
    "0": 2,
    "10": 3,
    "5": 7,
    "7": 8,
    "22": 11,
}


class YooKassaProvider:
    def __init__(self) -> None:
        self.shop_id = settings.yookassa_shop_id
        self.secret_key = settings.yookassa_secret_key
        self.base_url = settings.yookassa_api_url.rstrip("/")

    def _auth(self) -> tuple[str, str]:
        if not self.shop_id or not self.secret_key:
            raise ProviderError("ЮKassa не настроена: отсутствуют учётные данные")
        return self.shop_id, self.secret_key

    async def create_payment(
        self,
        order_id: int,
        amount_kop: int,
        email: str,
        *,
        receipt_items: list[dict[str, Any]] | None = None,
        idempotence_key: str | None = None,
        payment_method_type: str = "sbp",
    ) -> dict[str, Any]:
        if payment_method_type not in {"sbp", "bank_card"}:
            raise ValueError("Поддерживаются только СБП и банковская карта")
        headers = {
            "Idempotence-Key": idempotence_key or f"jcw-order-{order_id}-{payment_method_type}",
            "Content-Type": "application/json",
        }
        body: dict[str, Any] = {
            "amount": {
                "value": f"{Decimal(amount_kop) / 100:.2f}",
                "currency": "RUB",
            },
            "capture": True,
            "confirmation": {
                "type": "redirect",
                "return_url": settings.yookassa_return_url,
            },
            "description": f"Заказ {order_id}",
            "metadata": {"order_id": str(order_id)},
            "payment_method_data": {"type": payment_method_type},
        }
        if receipt_items:
            receipt: dict[str, Any] = {
                "customer": {"email": email},
                "items": receipt_items,
            }
            if settings.yookassa_tax_system_code:
                receipt["tax_system_code"] = settings.yookassa_tax_system_code
            body["receipt"] = receipt
        async with httpx.AsyncClient(
            timeout=20, auth=self._auth()
        ) as client:
            response = await client.post(
                f"{self.base_url}/payments",
                json=body,
                headers=headers,
            )
            response.raise_for_status()
            return response.json()

    async def get_payment(self, payment_id: str) -> dict[str, Any]:
        async with httpx.AsyncClient(
            timeout=20, auth=self._auth()
        ) as client:
            response = await client.get(
                f"{self.base_url}/payments/{payment_id}"
            )
            response.raise_for_status()
            return response.json()


class DadataClient:
    _cache: dict[str, list[dict[str, Any]]] = {}

    async def suggest_party(
        self, query: str, count: int = 5
    ) -> list[dict[str, Any]]:
        normalized = query.strip().lower()
        if normalized in self._cache:
            return self._cache[normalized][:count]
        if not settings.dadata_api_key:
            raise ProviderError("DaData не настроена: отсутствует API-ключ")
        async with httpx.AsyncClient(timeout=12) as client:
            response = await client.post(
                f"{settings.dadata_api_url.rstrip('/')}/suggest/party",
                json={"query": query, "count": min(max(count, 1), 20)},
                headers={
                    "Authorization": f"Token {settings.dadata_api_key}",
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
            )
            response.raise_for_status()
            suggestions = response.json().get("suggestions", [])
        if isinstance(suggestions, list):
            self._cache[normalized] = suggestions
            return suggestions
        return []
