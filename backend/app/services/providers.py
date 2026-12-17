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


class DellinProvider:
    async def calculate(self, shipment: dict[str, Any]) -> DeliveryQuote:
        if not settings.dellin_app_key:
            raise ProviderError("Деловые Линии не настроены: отсутствует APPKEY")
        raise ProviderError(
            "СВЕРИТЬ С ДОКУМЕНТАЦИЕЙ: расчёт Деловых Линий отключён до "
            "проверки актуальной схемы API и справочников адресов. "
            "Заказ переводится на ручной расчёт."
        )

    async def create_shipment(self, shipment: dict[str, Any]) -> dict[str, Any]:
        raise ProviderError(
            "СВЕРИТЬ С ДОКУМЕНТАЦИЕЙ: создание заказа Деловых Линий "
            "требует договора и проверки актуальной схемы API."
        )

    async def get_tracking(self, tracking_number: str) -> dict[str, Any]:
        raise ProviderError(
            "СВЕРИТЬ С ДОКУМЕНТАЦИЕЙ: получение статусов Деловых Линий "
            "ещё не подключено."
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
