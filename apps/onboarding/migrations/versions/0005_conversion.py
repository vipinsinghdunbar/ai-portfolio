"""Mappings and conversion results (P1-8).

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-13
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def _stamps() -> list[sa.Column[object]]:
    now = sa.func.now()
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
        sa.Column("row_version", sa.Integer, nullable=False, server_default="1"),
    ]


def upgrade() -> None:
    op.create_table(
        "mapping",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("onboarding_id", sa.String(26), sa.ForeignKey("onboarding.id"), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("version_no", sa.Integer, nullable=True),
        sa.Column("spec", JSONB, nullable=False),
        sa.Column("spec_hash", sa.String(64), nullable=False),
        sa.Column("parent_mapping_id", sa.String(26), sa.ForeignKey("mapping.id"), nullable=True),
        sa.Column("created_by", sa.String(128), nullable=False),
        sa.Column("approved_by", sa.String(128), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("signature", sa.String(128), nullable=True),
        *_stamps(),
        sa.CheckConstraint(
            "status IN ('draft', 'approved', 'rejected', 'superseded')", name="ck_mapping_status"
        ),
    )
    op.create_index("ix_mapping_onboarding_status", "mapping", ["onboarding_id", "status"])
    op.create_index("uq_mapping_version", "mapping", ["onboarding_id", "version_no"], unique=True)
    op.create_table(
        "conversion_run",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("mapping_id", sa.String(26), sa.ForeignKey("mapping.id"), nullable=False),
        sa.Column("spec_hash", sa.String(64), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("requested_by", sa.String(128), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("summary", JSONB, nullable=True),
        sa.Column("error", sa.Text, nullable=True),
        *_stamps(),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'succeeded', 'partial', 'failed')",
            name="ck_conversion_run_status",
        ),
    )
    op.create_index("ix_conversion_run_mapping", "conversion_run", ["mapping_id", "created_at"])
    op.create_table(
        "converted_invoice",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column(
            "conversion_run_id", sa.String(26), sa.ForeignKey("conversion_run.id"), nullable=False
        ),
        sa.Column("sample_file_id", sa.String(26), sa.ForeignKey("sample_file.id"), nullable=False),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("invoice_id", sa.String(200), nullable=True),
        sa.Column("type_code", sa.String(8), nullable=False),
        sa.Column("source_ref", JSONB, nullable=False),
        sa.Column("ubl_storage_key", sa.String(80), nullable=False),
        sa.Column("ubl_sha256", sa.String(64), nullable=False),
        sa.Column("valid", sa.Boolean, nullable=False),
        sa.Column("conversion_issues", JSONB, nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index(
        "ix_converted_invoice_run", "converted_invoice", ["conversion_run_id", "position"]
    )
    op.create_table(
        "validation_issue",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column(
            "converted_invoice_id",
            sa.String(26),
            sa.ForeignKey("converted_invoice.id"),
            nullable=False,
        ),
        sa.Column("layer", sa.String(16), nullable=False),
        sa.Column("rule_id", sa.String(64), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False),
        sa.Column("message", sa.Text, nullable=False),
        sa.Column("xpath", sa.Text, nullable=True),
        sa.Column("source_ref", sa.String(200), nullable=True),
    )
    op.create_index("ix_validation_issue_invoice", "validation_issue", ["converted_invoice_id"])


def downgrade() -> None:
    for table in ("validation_issue", "converted_invoice", "conversion_run", "mapping"):
        op.drop_table(table)
