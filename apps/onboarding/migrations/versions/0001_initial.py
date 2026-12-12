"""Initial onboarding schema: audit, auth and gold-label decisions (P1-D3).

Tables are defined here on their own MetaData, so later edits to ``repository/schema.py`` need
a new revision instead of silently changing this one.

Revision ID: 0001
Revises:
Create Date: 2026-12-12
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from portfolio_audit import append_only_statements, audit_event_table
from portfolio_auth import api_token_table, role_assignment_table

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

APPEND_ONLY = ("audit_event", "gold_label_decision")


def _tables() -> list[sa.Table]:
    md = sa.MetaData()
    gold = sa.Table(
        "gold_label_decision",
        md,
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("template_id", sa.String(64), nullable=False),
        sa.Column("gold_sha256", sa.String(64), nullable=False),
        sa.Column("decision", sa.String(16), nullable=False),
        sa.Column("decided_by", sa.String(128), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("note", sa.Text, nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("row_version", sa.Integer, nullable=False, server_default="1"),
        sa.CheckConstraint("decision IN ('approved', 'rejected')", name="ck_gold_decision_value"),
        sa.Index("ix_gold_label_decision_template", "template_id", "decided_at"),
    )
    return [audit_event_table(md), role_assignment_table(md), api_token_table(md), gold]


def upgrade() -> None:
    bind = op.get_bind()
    for table in _tables():
        table.create(bind)
    for name in APPEND_ONLY:
        for statement in append_only_statements(name):
            op.execute(statement)


def downgrade() -> None:
    bind = op.get_bind()
    for table in reversed(_tables()):
        table.drop(bind)
    for name in APPEND_ONLY:
        op.execute(f"DROP FUNCTION IF EXISTS {name}_append_only()")
