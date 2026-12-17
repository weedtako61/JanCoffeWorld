from app.config import settings
from app.main import root


def test_root_identifies_the_company() -> None:
    assert settings.company_name == "JanCoffeWorld"
    response = __import__("asyncio").run(root())
    assert response["service"] == "JanCoffeWorld"
    assert response["status"] == "ready"
