"""phase7_documents

Revision ID: 0005_phase7_documents
Revises: 0004_phase6_productivity
Create Date: 2026-12-02 19:08:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "0005_phase7_documents"
down_revision: Union[str, Sequence[str], None] = "0004_phase6_productivity"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    doc_cols = {c["name"] for c in inspector.get_columns("documents")}
    if "stored_filename" not in doc_cols:
        op.add_column("documents", sa.Column("stored_filename", sa.String(length=255), nullable=True))
    if "key_points" not in doc_cols:
        op.add_column("documents", sa.Column("key_points", sa.Text(), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    doc_cols = {c["name"] for c in inspector.get_columns("documents")}
    with op.batch_alter_table("documents") as batch_op:
        if "key_points" in doc_cols:
            batch_op.drop_column("key_points")
        if "stored_filename" in doc_cols:
            batch_op.drop_column("stored_filename")
