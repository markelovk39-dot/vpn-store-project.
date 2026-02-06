"""Initial migration - create all tables

Revision ID: 001_init
Revises:
Create Date: 2026-02-05

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "001_init"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # === USERS ===
    op.create_table(
        "users",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("username", sa.String(length=64), nullable=True),
        sa.Column("first_name", sa.String(length=128), nullable=False),
        sa.Column("language_code", sa.String(length=8), nullable=False, server_default="ru"),
        sa.Column("is_premium", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_users_username", "users", ["username"])

    # === SERVERS ===
    op.create_table(
        "servers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("address", sa.String(length=255), nullable=False),
        sa.Column("port", sa.Integer(), nullable=False, server_default="443"),
        sa.Column("public_key", sa.String(length=64), nullable=False),
        sa.Column("private_key", sa.String(length=64), nullable=False),
        sa.Column("short_ids", sa.Text(), nullable=False),
        sa.Column("sni", sa.String(length=255), nullable=False),
        sa.Column("is_online", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("max_users", sa.Integer(), nullable=False, server_default="100"),
        sa.Column("current_users", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("address"),
    )

    # === VPN_KEYS ===
    op.create_table(
        "vpn_keys",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("server_id", sa.Integer(), nullable=False),
        sa.Column("uuid", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("protocol", sa.String(length=16), nullable=False, server_default="vless"),
        sa.Column("flow", sa.String(length=32), nullable=False, server_default="xtls-rprx-vision"),
        sa.Column("short_id", sa.String(length=16), nullable=True),
        sa.Column("sni", sa.String(length=255), nullable=False),
        sa.Column("fingerprint", sa.String(length=32), nullable=False, server_default="chrome"),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("traffic_limit", sa.BigInteger(), nullable=True),
        sa.Column("traffic_used", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["server_id"], ["servers.id"], ondelete="RESTRICT"),
    )
    op.create_index("idx_vpn_keys_user_id", "vpn_keys", ["user_id"])
    op.create_index("idx_vpn_keys_server_id", "vpn_keys", ["server_id"])
    op.create_index("idx_vpn_keys_user_active", "vpn_keys", ["user_id", "is_active"])

    # === ORDERS ===
    op.create_table(
        "orders",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("vpn_key_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="RUB"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("robokassa_inv_id", sa.Integer(), nullable=True),
        sa.Column("robokassa_op_key", sa.String(length=128), nullable=True),
        sa.Column("sbp_qr_url", sa.Text(), nullable=True),
        sa.Column("sbp_payload", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["vpn_key_id"], ["vpn_keys.id"], ondelete="SET NULL"),
    )
    op.create_index("idx_orders_user_id", "orders", ["user_id"])
    op.create_index("idx_orders_status", "orders", ["status"])
    op.create_index("idx_orders_user_status", "orders", ["user_id", "status"])
    op.create_index("idx_orders_robokassa_inv_id", "orders", ["robokassa_inv_id"], unique=True)


def downgrade() -> None:
    op.drop_table("orders")
    op.drop_table("vpn_keys")
    op.drop_table("servers")
    op.drop_table("users")
