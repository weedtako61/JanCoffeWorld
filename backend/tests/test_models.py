from sqlalchemy import JSON

from app.models import Base, Setting


def test_domain_metadata_contains_core_tables() -> None:
    expected = {
        "categories", "category_attributes", "products", "product_images",
        "bundle_items", "product_relations", "price_tiers", "users",
        "company_profiles", "customer_addresses", "orders", "order_items", "order_status_history",
        "invoices", "stock_logs", "consents", "drink_recipes",
        "drink_recipe_items", "settings", "pages", "audit_logs",
        "refresh_tokens", "outbox", "login_attempts",
    }
    assert expected.issubset(set(Base.metadata.tables))
    column = Setting.__table__.c.value
    assert isinstance(column.type, JSON)
