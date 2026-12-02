"""auth_user_isolation

Revision ID: 0002_auth_user_isolation
Revises: 0001_initial_schema
Create Date: 2026-12-02 17:45:00
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0002_auth_user_isolation"
down_revision: Union[str, Sequence[str], None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_column(inspector, table: str, column: str) -> bool:
    return any(col["name"] == column for col in inspector.get_columns(table))


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing = set(inspector.get_table_names())

    if "revoked_tokens" not in existing:
        op.create_table(
            "revoked_tokens",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("jti", sa.String(length=120), nullable=False),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True),
            sa.Column("expires_at", sa.DateTime(), nullable=True),
            sa.Column("revoked_at", sa.DateTime(), nullable=False),
        )
        op.create_index("ix_revoked_tokens_jti", "revoked_tokens", ["jti"], unique=True)

    if "users" in existing and not _has_column(inspector, "users", "updated_at"):
        op.add_column("users", sa.Column("updated_at", sa.DateTime(), nullable=True))

    for tbl in ["chat_history", "tasks", "reminders", "documents", "memories", "tool_activity", "audit_logs"]:
        if tbl in existing and not _has_column(inspector, tbl, "user_id"):
            op.add_column(tbl, sa.Column("user_id", sa.Integer(), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing = set(inspector.get_table_names())

    if "revoked_tokens" in existing:
        op.drop_table("revoked_tokens")

    for tbl in ["audit_logs", "tool_activity", "memories", "documents", "reminders", "tasks", "chat_history"]:
        if tbl in existing and _has_column(inspector, tbl, "user_id"):
            with op.batch_alter_table(tbl) as batch_op:
                batch_op.drop_column("user_id")

    if "users" in existing and _has_column(inspector, "users", "updated_at"):
        with op.batch_alter_table("users") as batch_op:
            batch_op.drop_column("updated_at")
