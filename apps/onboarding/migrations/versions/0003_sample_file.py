"""Uploaded sample files (P1-2).

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-12
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    now = sa.func.now()
    op.create_table(
        "sample_file",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("onboarding_id", sa.String(26), sa.ForeignKey("onboarding.id"), nullable=False),
        sa.Column("filename", sa.String(200), nullable=False),
        sa.Column("kind", sa.String(8), nullable=False),
        sa.Column("media_type", sa.String(100), nullable=False),
        sa.Column("size_bytes", sa.Integer, nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("storage_key", sa.String(80), nullable=False),
        sa.Column("encoding", sa.String(32), nullable=True),
        sa.Column("delimiter", sa.String(16), nullable=True),
        sa.Column("sheet", sa.String(200), nullable=True),
        sa.Column("columns", sa.Integer, nullable=False),
        sa.Column("is_reference", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("uploaded_by", sa.String(128), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
        sa.Column("row_version", sa.Integer, nullable=False, server_default="1"),
    )
    op.create_index(
        "uq_sample_file_active_sha",
        "sample_file",
        ["onboarding_id", "sha256"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_sample_file_active_sha", table_name="sample_file")
    op.drop_table("sample_file")
