from app.main import COMPANY_NAME, health, root


def test_health_returns_ok_status() -> None:
    response = health()

    assert response["status"] == "ok"
    assert response["service"] == COMPANY_NAME


def test_root_identifies_the_company() -> None:
    response = root()

    assert response["service"] == "JanCoffeWorld"
    assert response["status"] == "bootstrap"
