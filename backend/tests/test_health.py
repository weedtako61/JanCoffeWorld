from app.main import app
from fastapi.testclient import TestClient


def test_root_identifies_the_company() -> None:
    with TestClient(app) as client:
        response = client.get("/")
    assert response.status_code == 200
    assert response.json()["service"] == "JanCoffeWorld"
    assert response.json()["status"] == "ready"
