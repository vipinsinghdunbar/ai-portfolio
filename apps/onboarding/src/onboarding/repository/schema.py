"""Tables of the ``onboarding`` database. Alembic migrations in ``apps/onboarding/migrations``
create them; tests may call ``metadata.create_all``."""

from __future__ import annotations

from portfolio_audit import audit_event_table
from portfolio_auth import api_token_table, role_assignment_table
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB

metadata = MetaData()

audit_event = audit_event_table(metadata)
role_assignment = role_assignment_table(metadata)
api_token = api_token_table(metadata)

# One row per decision on a layout template's draft gold mapping (P1-D3). Rows are never
# updated: the latest decision for a template wins, and it only counts while its
# ``gold_sha256`` still equals the hash of the template's current gold mapping.
gold_label_decision = Table(
    "gold_label_decision",
    metadata,
    Column("id", String(26), primary_key=True),
    Column("template_id", String(64), nullable=False),
    Column("gold_sha256", String(64), nullable=False),
    Column("decision", String(16), nullable=False),
    Column("decided_by", String(128), nullable=False),
    Column("decided_at", DateTime(timezone=True), nullable=False),
    Column("note", Text, nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("row_version", Integer, nullable=False, server_default="1"),
    CheckConstraint("decision IN ('approved', 'rejected')", name="ck_gold_decision_value"),
    Index("ix_gold_label_decision_template", "template_id", "decided_at"),
)


# P1-E1: one row per partner onboarding. ``previous_status`` remembers the status before
# archiving so an admin can restore it.
onboarding = Table(
    "onboarding",
    metadata,
    Column("id", String(26), primary_key=True),
    Column("partner_name", String(200), nullable=False),
    Column("country", String(2), nullable=False),
    Column("doc_types", ARRAY(String(32)), nullable=False),
    Column("status", String(16), nullable=False),
    Column("previous_status", String(16), nullable=True),
    Column("owner_id", String(128), nullable=False),
    Column("notes", Text, nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("row_version", Integer, nullable=False, server_default="1"),
    CheckConstraint(
        "status IN ('draft', 'in_review', 'approved', 'archived')", name="ck_onboarding_status"
    ),
    Index("ix_onboarding_status_updated", "status", "updated_at"),
)


# P1-E2-S1: uploaded sample files. Raw bytes live in FileStorage under ``storage_key``.
sample_file = Table(
    "sample_file",
    metadata,
    Column("id", String(26), primary_key=True),
    Column("onboarding_id", String(26), ForeignKey("onboarding.id"), nullable=False),
    Column("filename", String(200), nullable=False),
    Column("kind", String(8), nullable=False),
    Column("media_type", String(100), nullable=False),
    Column("size_bytes", Integer, nullable=False),
    Column("sha256", String(64), nullable=False),
    Column("storage_key", String(80), nullable=False),
    Column("encoding", String(32), nullable=True),
    Column("delimiter", String(16), nullable=True),
    Column("sheet", String(200), nullable=True),
    Column("columns", Integer, nullable=False),
    Column("is_reference", Boolean, nullable=False, server_default="false"),
    Column("uploaded_by", String(128), nullable=False),
    Column("deleted_at", DateTime(timezone=True), nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("row_version", Integer, nullable=False, server_default="1"),
    Index(
        "uq_sample_file_active_sha",
        "onboarding_id",
        "sha256",
        unique=True,
        postgresql_where=text("deleted_at IS NULL"),
    ),
)


# P1-E2-S2: one profile per sample file; a user's structure correction replaces the inferred
# structure and is recorded in ``corrected_by``/``corrected_at`` (and the audit log).
file_profile = Table(
    "file_profile",
    metadata,
    Column("sample_file_id", String(26), ForeignKey("sample_file.id"), primary_key=True),
    Column("profile", JSONB, nullable=False),
    Column("profiler_version", String(16), nullable=False),
    Column("corrected_by", String(128), nullable=True),
    Column("corrected_at", DateTime(timezone=True), nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("row_version", Integer, nullable=False, server_default="1"),
)
