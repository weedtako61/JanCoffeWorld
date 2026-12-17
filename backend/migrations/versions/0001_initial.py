"""Create the JanCoffeWorld domain schema and FTS5 index."""

from alembic import op

from app.models import Base


revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)
    if bind.dialect.name == "sqlite":
        op.execute(
            """
            CREATE VIRTUAL TABLE IF NOT EXISTS product_search USING fts5(
                product_id UNINDEXED,
                sku,
                name,
                short_description,
                description_html,
                tokenize='unicode61 remove_diacritics 0'
            )
            """
        )
        op.execute(
            """
            INSERT INTO product_search(product_id, sku, name, short_description, description_html)
            SELECT id, lower(replace(sku, 'ё', 'е')),
                   lower(replace(name, 'ё', 'е')),
                   lower(replace(short_description, 'ё', 'е')),
                   lower(replace(description_html, 'ё', 'е'))
            FROM products WHERE is_active = 1
            """
        )
        op.execute(
            """
            CREATE TRIGGER IF NOT EXISTS products_search_insert
            AFTER INSERT ON products WHEN NEW.is_active = 1
            BEGIN
              INSERT INTO product_search(product_id, sku, name, short_description, description_html)
              VALUES (
                NEW.id,
                lower(replace(NEW.sku, 'ё', 'е')),
                lower(replace(NEW.name, 'ё', 'е')),
                lower(replace(NEW.short_description, 'ё', 'е')),
                lower(replace(NEW.description_html, 'ё', 'е'))
              );
            END
            """
        )
        op.execute(
            """
            CREATE TRIGGER IF NOT EXISTS products_search_update
            AFTER UPDATE ON products
            BEGIN
              DELETE FROM product_search WHERE product_id = OLD.id;
              INSERT INTO product_search(product_id, sku, name, short_description, description_html)
              SELECT NEW.id,
                lower(replace(NEW.sku, 'ё', 'е')),
                lower(replace(NEW.name, 'ё', 'е')),
                lower(replace(NEW.short_description, 'ё', 'е')),
                lower(replace(NEW.description_html, 'ё', 'е'))
              WHERE NEW.is_active = 1;
            END
            """
        )
        op.execute(
            """
            CREATE TRIGGER IF NOT EXISTS products_search_delete
            AFTER DELETE ON products
            BEGIN
              DELETE FROM product_search WHERE product_id = OLD.id;
            END
            """
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        op.execute("DROP TRIGGER IF EXISTS products_search_insert")
        op.execute("DROP TRIGGER IF EXISTS products_search_update")
        op.execute("DROP TRIGGER IF EXISTS products_search_delete")
        op.execute("DROP TABLE IF EXISTS product_search")
    Base.metadata.drop_all(bind=bind)
