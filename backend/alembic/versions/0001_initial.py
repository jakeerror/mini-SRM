"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-07-01
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Enum types are created once, up-front, so request_status can be reused across
# two tables without Alembic trying to CREATE TYPE twice.
user_role = postgresql.ENUM("requester", "approver", name="user_role")
request_status = postgresql.ENUM(
    "draft",
    "pending_approval",
    "approved",
    "ordered",
    "delivered",
    "closed",
    "rejected",
    name="request_status",
)
delivery_status = postgresql.ENUM(
    "pending", "shipped", "delivered", name="delivery_status"
)


def upgrade() -> None:
    bind = op.get_bind()
    user_role.create(bind, checkfirst=True)
    request_status.create(bind, checkfirst=True)
    delivery_status.create(bind, checkfirst=True)

    ts_cols = (
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )

    op.create_table(
        "users",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column(
            "role",
            postgresql.ENUM(name="user_role", create_type=False),
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        *ts_cols,
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )

    op.create_table(
        "suppliers",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("inn", sa.String(12), nullable=False),
        sa.Column("contact_person", sa.String(255), nullable=True),
        sa.Column("phone", sa.String(32), nullable=True),
        sa.Column("email", sa.String(255), nullable=True),
        *ts_cols,
        sa.PrimaryKeyConstraint("id", name="pk_suppliers"),
        sa.UniqueConstraint("inn", name="uq_suppliers_inn"),
    )

    op.create_table(
        "materials",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("unit", sa.String(32), nullable=False),
        sa.Column("category", sa.String(128), nullable=False),
        sa.Column("base_price", sa.Numeric(14, 2), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        *ts_cols,
        sa.CheckConstraint("base_price >= 0", name="ck_materials_base_price_non_negative"),
        sa.PrimaryKeyConstraint("id", name="pk_materials"),
    )
    op.create_index("ix_materials_category", "materials", ["category"])

    op.create_table(
        "purchase_requests",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("author_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "status",
            postgresql.ENUM(name="request_status", create_type=False),
            nullable=False,
        ),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        *ts_cols,
        sa.ForeignKeyConstraint(
            ["author_id"], ["users.id"], name="fk_purchase_requests_author_id_users"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_purchase_requests"),
    )
    op.create_index(
        "ix_purchase_requests_author_id", "purchase_requests", ["author_id"]
    )
    op.create_index("ix_purchase_requests_status", "purchase_requests", ["status"])

    op.create_table(
        "request_items",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("request_id", sa.BigInteger(), nullable=False),
        sa.Column("material_id", sa.BigInteger(), nullable=False),
        sa.Column("quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("expected_price", sa.Numeric(14, 2), nullable=False),
        *ts_cols,
        sa.CheckConstraint("quantity > 0", name="ck_request_items_quantity_positive"),
        sa.CheckConstraint(
            "expected_price >= 0",
            name="ck_request_items_expected_price_non_negative",
        ),
        sa.ForeignKeyConstraint(
            ["request_id"],
            ["purchase_requests.id"],
            name="fk_request_items_request_id_purchase_requests",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["material_id"],
            ["materials.id"],
            name="fk_request_items_material_id_materials",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_request_items"),
    )
    op.create_index("ix_request_items_request_id", "request_items", ["request_id"])

    op.create_table(
        "purchase_orders",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("request_id", sa.BigInteger(), nullable=False),
        sa.Column("supplier_id", sa.BigInteger(), nullable=False),
        sa.Column("approver_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "order_date",
            sa.Date(),
            server_default=sa.text("CURRENT_DATE"),
            nullable=False,
        ),
        sa.Column(
            "delivery_status",
            postgresql.ENUM(name="delivery_status", create_type=False),
            nullable=False,
        ),
        *ts_cols,
        sa.ForeignKeyConstraint(
            ["request_id"],
            ["purchase_requests.id"],
            name="fk_purchase_orders_request_id_purchase_requests",
        ),
        sa.ForeignKeyConstraint(
            ["supplier_id"], ["suppliers.id"], name="fk_purchase_orders_supplier_id_suppliers"
        ),
        sa.ForeignKeyConstraint(
            ["approver_id"], ["users.id"], name="fk_purchase_orders_approver_id_users"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_purchase_orders"),
        sa.UniqueConstraint("request_id", name="uq_purchase_orders_request_id"),
    )

    op.create_table(
        "status_transition_log",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("request_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "from_status",
            postgresql.ENUM(name="request_status", create_type=False),
            nullable=False,
        ),
        sa.Column(
            "to_status",
            postgresql.ENUM(name="request_status", create_type=False),
            nullable=False,
        ),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("actor_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["request_id"],
            ["purchase_requests.id"],
            name="fk_status_transition_log_request_id_purchase_requests",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"], ["users.id"], name="fk_status_transition_log_actor_id_users"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_status_transition_log"),
    )
    op.create_index(
        "ix_status_transition_log_request_id",
        "status_transition_log",
        ["request_id"],
    )


def downgrade() -> None:
    op.drop_table("status_transition_log")
    op.drop_table("purchase_orders")
    op.drop_table("request_items")
    op.drop_table("purchase_requests")
    op.drop_table("materials")
    op.drop_table("suppliers")
    op.drop_table("users")

    bind = op.get_bind()
    delivery_status.drop(bind, checkfirst=True)
    request_status.drop(bind, checkfirst=True)
    user_role.drop(bind, checkfirst=True)
