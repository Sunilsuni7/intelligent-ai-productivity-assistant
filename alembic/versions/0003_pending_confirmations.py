"""pending_confirmations

Revision ID: 0003_pending_confirmations
Revises: 0002_auth_user_isolation
Create Date: 2026-12-02 18:00:00
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0003_pending_confirmations"
down_revision: Union[str, Sequence[str], None] = "0002_auth_user_isolation"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "pending_confirmations" not in set(inspector.get_table_names()):
        op.create_table(
            "pending_confirmations",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True),
            sa.Column("session_id", sa.String(length=120), nullable=False),
            sa.Column("tool_name", sa.String(length=120), nullable=False),
            sa.Column("arguments_json", sa.Text(), nullable=False),
            sa.Column("prompt", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )
        op.create_index("ix_pending_confirmations_session_id", "pending_confirmations", ["session_id"], unique=True)


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "pending_confirmations" in set(inspector.get_table_names()):
        op.drop_table("pending_confirmations")
