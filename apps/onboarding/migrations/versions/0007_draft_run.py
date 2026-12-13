"""AI draft runs (P1-10).

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-13
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    now = sa.func.now()
    op.create_table(
        "draft_run",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("onboarding_id", sa.String(26), sa.ForeignKey("onboarding.id"), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("stage", sa.String(16), nullable=False, server_default="queued"),
        sa.Column("requested_by", sa.String(128), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("mapping_id", sa.String(26), sa.ForeignKey("mapping.id"), nullable=True),
        sa.Column("origin", sa.String(16), nullable=True),
        sa.Column("fallback_reason", sa.Text, nullable=True),
        sa.Column("model", sa.String(100), nullable=True),
        sa.Column("prompt_version", sa.String(100), nullable=True),
        sa.Column("input_hashes", JSONB, nullable=True),
        sa.Column("prompt_tokens", sa.Integer, nullable=True),
        sa.Column("completion_tokens", sa.Integer, nullable=True),
        sa.Column("cost", sa.Numeric(12, 6), nullable=True),
        sa.Column("details", JSONB, nullable=True),
        sa.Column("error", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
        sa.Column("row_version", sa.Integer, nullable=False, server_default="1"),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'succeeded', 'failed')", name="ck_draft_run_status"
        ),
        sa.CheckConstraint("origin IN ('ai', 'baseline')", name="ck_draft_run_origin"),
    )
    op.create_index("ix_draft_run_onboarding", "draft_run", ["onboarding_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_draft_run_onboarding", table_name="draft_run")
    op.drop_table("draft_run")
