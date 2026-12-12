"""File profiles (P1-3).

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-12
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    now = sa.func.now()
    op.create_table(
        "file_profile",
        sa.Column(
            "sample_file_id", sa.String(26), sa.ForeignKey("sample_file.id"), primary_key=True
        ),
        sa.Column("profile", JSONB, nullable=False),
        sa.Column("profiler_version", sa.String(16), nullable=False),
        sa.Column("corrected_by", sa.String(128), nullable=True),
        sa.Column("corrected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
        sa.Column("row_version", sa.Integer, nullable=False, server_default="1"),
    )


def downgrade() -> None:
    op.drop_table("file_profile")
