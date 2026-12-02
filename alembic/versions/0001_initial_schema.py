"""initial_schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-02 17:00:00
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial_schema"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing = set(inspector.get_table_names())

    if "users" not in existing:
        op.create_table(
            "users",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("email", sa.String(length=255), nullable=False),
            sa.Column("display_name", sa.String(length=120), nullable=False),
            sa.Column("hashed_password", sa.String(length=255), nullable=True),
            sa.Column("role", sa.String(length=80), nullable=False),
            sa.Column("is_active", sa.Boolean(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )
        op.create_index("ix_users_email", "users", ["email"], unique=True)

    if "chat_sessions" not in existing:
        op.create_table(
            "chat_sessions",
            sa.Column("id", sa.String(length=120), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
        )

    if "chat_history" not in existing:
        op.create_table(
            "chat_history",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("user_message", sa.Text(), nullable=False),
            sa.Column("assistant_response", sa.Text(), nullable=False),
            sa.Column("session_id", sa.String(length=120), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )

    if "tasks" not in existing:
        op.create_table(
            "tasks",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("session_id", sa.String(length=120), nullable=False),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("status", sa.String(length=40), nullable=False),
            sa.Column("priority", sa.String(length=40), nullable=False),
            sa.Column("category", sa.String(length=80), nullable=True),
            sa.Column("due_date", sa.String(length=40), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("completed_at", sa.DateTime(), nullable=True),
        )

    if "reminders" not in existing:
        op.create_table(
            "reminders",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("session_id", sa.String(length=120), nullable=False),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column("reminder_date", sa.String(length=40), nullable=False),
            sa.Column("reminder_time", sa.String(length=40), nullable=False),
            sa.Column("status", sa.String(length=40), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )

    if "documents" not in existing:
        op.create_table(
            "documents",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("session_id", sa.String(length=120), nullable=False),
            sa.Column("filename", sa.String(length=255), nullable=False),
            sa.Column("file_type", sa.String(length=40), nullable=False),
            sa.Column("file_hash", sa.String(length=128), nullable=False),
            sa.Column("file_size", sa.Integer(), nullable=True),
            sa.Column("summary", sa.Text(), nullable=True),
            sa.Column("indexed_at", sa.DateTime(), nullable=False),
            sa.Column("status", sa.String(length=40), nullable=False),
        )

    if "document_chunks" not in existing:
        op.create_table(
            "document_chunks",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("document_id", sa.Integer(), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False),
            sa.Column("chunk_index", sa.Integer(), nullable=False),
            sa.Column("text", sa.Text(), nullable=False),
            sa.Column("page_number", sa.Integer(), nullable=True),
            sa.Column("section", sa.String(length=255), nullable=True),
        )

    if "memories" not in existing:
        op.create_table(
            "memories",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("session_id", sa.String(length=120), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("category", sa.String(length=80), nullable=True),
            sa.Column("source", sa.String(length=80), nullable=False),
            sa.Column("importance", sa.String(length=40), nullable=False),
            sa.Column("confidence", sa.Float(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.Column("last_used_at", sa.DateTime(), nullable=True),
            sa.Column("active", sa.Integer(), nullable=False),
        )

    if "tool_activity" not in existing:
        op.create_table(
            "tool_activity",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("timestamp", sa.String(length=40), nullable=True),
            sa.Column("session_id", sa.String(length=120), nullable=False),
            sa.Column("source", sa.String(length=40), nullable=True),
            sa.Column("tool_name", sa.String(length=120), nullable=False),
            sa.Column("arguments", sa.Text(), nullable=True),
            sa.Column("status", sa.String(length=40), nullable=False),
            sa.Column("duration_ms", sa.Integer(), nullable=True),
            sa.Column("error", sa.Text(), nullable=True),
        )

    if "audit_logs" not in existing:
        op.create_table(
            "audit_logs",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("timestamp", sa.String(length=40), nullable=True),
            sa.Column("session_id", sa.String(length=120), nullable=False),
            sa.Column("action", sa.String(length=120), nullable=True),
            sa.Column("tool_name", sa.String(length=120), nullable=True),
            sa.Column("risk_level", sa.String(length=40), nullable=True),
            sa.Column("result", sa.String(length=60), nullable=True),
            sa.Column("reason", sa.Text(), nullable=True),
            sa.Column("arguments", sa.Text(), nullable=True),
        )

    if "user_preferences" not in existing:
        op.create_table(
            "user_preferences",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("session_id", sa.String(length=120), nullable=False, unique=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True),
            sa.Column("display_name", sa.String(length=120), nullable=False),
            sa.Column("email", sa.String(length=255), nullable=False),
            sa.Column("role", sa.String(length=80), nullable=False),
            sa.Column("compact_mode", sa.Boolean(), nullable=False),
            sa.Column("animations_enabled", sa.Boolean(), nullable=False),
            sa.Column("voice_input_enabled", sa.Boolean(), nullable=False),
            sa.Column("voice_output_enabled", sa.Boolean(), nullable=False),
            sa.Column("speech_rate", sa.Float(), nullable=False),
            sa.Column("confirm_sensitive_actions", sa.Boolean(), nullable=False),
            sa.Column("reminder_notifications", sa.Boolean(), nullable=False),
            sa.Column("activity_alerts", sa.Boolean(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
        )

    if "device_connections" not in existing:
        op.create_table(
            "device_connections",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True),
            sa.Column("session_id", sa.String(length=120), nullable=False),
            sa.Column("device_name", sa.String(length=120), nullable=False),
            sa.Column("os_name", sa.String(length=80), nullable=True),
            sa.Column("status", sa.String(length=40), nullable=False),
            sa.Column("last_seen_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )


def downgrade() -> None:
    for table in [
        "device_connections",
        "user_preferences",
        "audit_logs",
        "tool_activity",
        "memories",
        "document_chunks",
        "documents",
        "reminders",
        "tasks",
        "chat_history",
        "chat_sessions",
        "users",
    ]:
        op.drop_table(table)
