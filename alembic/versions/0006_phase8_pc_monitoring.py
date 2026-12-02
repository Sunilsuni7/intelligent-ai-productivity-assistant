"""phase8_pc_monitoring

Revision ID: 0006_phase8_pc_monitoring
Revises: 0005_phase7_documents
Create Date: 2026-12-02 19:40:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "0006_phase8_pc_monitoring"
down_revision: Union[str, Sequence[str], None] = "0005_phase7_documents"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "pc_metric_snapshots" not in inspector.get_table_names():
        op.create_table(
            "pc_metric_snapshots",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("cpu_percent", sa.Float(), nullable=True),
            sa.Column("ram_percent", sa.Float(), nullable=True),
            sa.Column("disk_percent", sa.Float(), nullable=True),
            sa.Column("battery_percent", sa.Float(), nullable=True),
            sa.Column("network_connected", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("uptime_seconds", sa.Integer(), nullable=True),
            sa.Column("recorded_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_pc_metric_snapshots_user_id", "pc_metric_snapshots", ["user_id"])
        op.create_index("ix_pc_metric_snapshots_recorded_at", "pc_metric_snapshots", ["recorded_at"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "pc_metric_snapshots" in inspector.get_table_names():
        op.drop_index("ix_pc_metric_snapshots_recorded_at", table_name="pc_metric_snapshots")
        op.drop_index("ix_pc_metric_snapshots_user_id", table_name="pc_metric_snapshots")
        op.drop_table("pc_metric_snapshots")
