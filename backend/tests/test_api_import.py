from fastapi.testclient import TestClient

from app.main import app


def test_api_root_and_health_endpoints() -> None:
    with TestClient(app) as client:
        root = client.get("/")
        assert root.status_code == 200
        assert root.json()["service"] == "JanCoffeWorld"
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"


def test_required_backend_routes_are_registered() -> None:
    paths = set(app.openapi()["paths"])
    assert "/api/catalog/products" in paths
    assert "/api/cart/recalculate" in paths
    assert "/api/orders" in paths
    assert "/api/profile/addresses" in paths
    assert "/api/admin/orders" in paths
    assert "/api/integrations/payments/yookassa/webhook" in paths
