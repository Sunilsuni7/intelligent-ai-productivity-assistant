"""phase6_productivity

Revision ID: 0004_phase6_productivity
Revises: 0003_pending_confirmations
Create Date: 2026-12-02 18:45:00
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0004_phase6_productivity"
down_revision: Union[str, Sequence[str], None] = "0003_pending_confirmations"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_column(inspector, table: str, column: str) -> bool:
    return any(col["name"] == column for col in inspector.get_columns(table))


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing = set(inspector.get_table_names())

    if "tasks" in existing and not _has_column(inspector, "tasks", "due_time"):
        op.add_column("tasks", sa.Column("due_time", sa.String(length=20), nullable=True))

    if "reminders" in existing:
        if not _has_column(inspector, "reminders", "recurrence"):
            op.add_column("reminders", sa.Column("recurrence", sa.String(length=40), nullable=True))
        if not _has_column(inspector, "reminders", "recurrence_interval_days"):
            op.add_column("reminders", sa.Column("recurrence_interval_days", sa.Integer(), nullable=True))

    if "notifications" not in existing:
        op.create_table(
            "notifications",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("source_type", sa.String(length=40), nullable=False),
            sa.Column("source_id", sa.Integer(), nullable=False),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column("message", sa.Text(), nullable=False),
            sa.Column("dedupe_key", sa.String(length=180), nullable=False),
            sa.Column("is_read", sa.Boolean(), nullable=False),
            sa.Column("is_dismissed", sa.Boolean(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )
        op.create_index("ix_notifications_user_id", "notifications", ["user_id"])
        op.create_index("ix_notifications_dedupe_key", "notifications", ["dedupe_key"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing = set(inspector.get_table_names())

    if "notifications" in existing:
        op.drop_table("notifications")

    if "reminders" in existing:
        if _has_column(inspector, "reminders", "recurrence_interval_days"):
            with op.batch_alter_table("reminders") as batch_op:
                batch_op.drop_column("recurrence_interval_days")
        if _has_column(inspector, "reminders", "recurrence"):
            with op.batch_alter_table("reminders") as batch_op:
                batch_op.drop_column("recurrence")

    if "tasks" in existing and _has_column(inspector, "tasks", "due_time"):
        with op.batch_alter_table("tasks") as batch_op:
            batch_op.drop_column("due_time")
