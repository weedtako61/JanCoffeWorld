"""Add saved customer delivery addresses."""

from alembic import op
import sqlalchemy as sa


revision = "0002_customer_addresses"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if "customer_addresses" not in sa.inspect(bind).get_table_names():
        op.create_table(
            "customer_addresses",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("label", sa.String(length=80), nullable=False, server_default="Основной"),
            sa.Column("recipient_name", sa.String(length=180), nullable=False),
            sa.Column("phone", sa.String(length=32), nullable=False),
            sa.Column("city", sa.String(length=180), nullable=False),
            sa.Column("address", sa.String(length=500), nullable=False),
            sa.Column("postal_code", sa.String(length=12), nullable=True),
            sa.Column("comment", sa.Text(), nullable=False, server_default=""),
            sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(
                ["user_id"], ["users.id"], ondelete="CASCADE"
            ),
        )
        op.create_index(
            "ix_customer_addresses_user_id",
            "customer_addresses",
            ["user_id"],
            unique=False,
        )
        op.create_index(
            "ix_customer_addresses_user_default",
            "customer_addresses",
            ["user_id", "is_default"],
            unique=False,
        )


def downgrade() -> None:
    bind = op.get_bind()
    if "customer_addresses" in sa.inspect(bind).get_table_names():
        op.drop_index(
            "ix_customer_addresses_user_default",
            table_name="customer_addresses",
        )
        op.drop_index(
            "ix_customer_addresses_user_id",
            table_name="customer_addresses",
        )
        op.drop_table("customer_addresses")
