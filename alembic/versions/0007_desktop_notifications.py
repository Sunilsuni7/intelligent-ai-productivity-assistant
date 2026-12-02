"""desktop_notifications

Revision ID: 0007_desktop_notifications
Revises: 0006_phase8_pc_monitoring
Create Date: 2026-12-02 21:38:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "0007_desktop_notifications"
down_revision: Union[str, Sequence[str], None] = "0006_phase8_pc_monitoring"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    cols = {c["name"] for c in inspector.get_columns("notifications")}
    if "desktop_delivered" not in cols:
        op.add_column(
            "notifications",
            sa.Column("desktop_delivered", sa.Boolean(), nullable=False, server_default=sa.false()),
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    cols = {c["name"] for c in inspector.get_columns("notifications")}
    with op.batch_alter_table("notifications") as batch_op:
        if "desktop_delivered" in cols:
            batch_op.drop_column("desktop_delivered")
