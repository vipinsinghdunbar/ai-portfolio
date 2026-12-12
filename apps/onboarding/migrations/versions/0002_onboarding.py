"""Onboarding projects (P1-1).

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-12
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "onboarding",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("partner_name", sa.String(200), nullable=False),
        sa.Column("country", sa.String(2), nullable=False),
        sa.Column("doc_types", ARRAY(sa.String(32)), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("previous_status", sa.String(16), nullable=True),
        sa.Column("owner_id", sa.String(128), nullable=False),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("row_version", sa.Integer, nullable=False, server_default="1"),
        sa.CheckConstraint(
            "status IN ('draft', 'in_review', 'approved', 'archived')",
            name="ck_onboarding_status",
        ),
    )
    op.create_index("ix_onboarding_status_updated", "onboarding", ["status", "updated_at"])


def downgrade() -> None:
    op.drop_index("ix_onboarding_status_updated", table_name="onboarding")
    op.drop_table("onboarding")
