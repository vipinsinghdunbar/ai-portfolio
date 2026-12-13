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
    Numeric,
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


# P1-8: mappings (minimal draft lifecycle until P1-17/P1-19) and conversion results.
mapping = Table(
    "mapping",
    metadata,
    Column("id", String(26), primary_key=True),
    Column("onboarding_id", String(26), ForeignKey("onboarding.id"), nullable=False),
    Column("status", String(16), nullable=False),
    Column("version_no", Integer, nullable=True),
    Column("spec", JSONB, nullable=False),
    Column("spec_hash", String(64), nullable=False),
    Column("parent_mapping_id", String(26), ForeignKey("mapping.id"), nullable=True),
    Column("created_by", String(128), nullable=False),
    Column("approved_by", String(128), nullable=True),
    Column("approved_at", DateTime(timezone=True), nullable=True),
    Column("signature", String(128), nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("row_version", Integer, nullable=False, server_default="1"),
    CheckConstraint(
        "status IN ('draft', 'approved', 'rejected', 'superseded')", name="ck_mapping_status"
    ),
    Index("ix_mapping_onboarding_status", "onboarding_id", "status"),
    Index("uq_mapping_version", "onboarding_id", "version_no", unique=True),
)

conversion_run = Table(
    "conversion_run",
    metadata,
    Column("id", String(26), primary_key=True),
    Column("mapping_id", String(26), ForeignKey("mapping.id"), nullable=False),
    Column("spec_hash", String(64), nullable=False),
    Column("status", String(16), nullable=False),
    Column("requested_by", String(128), nullable=False),
    Column("started_at", DateTime(timezone=True), nullable=True),
    Column("finished_at", DateTime(timezone=True), nullable=True),
    Column("summary", JSONB, nullable=True),
    Column("error", Text, nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("row_version", Integer, nullable=False, server_default="1"),
    CheckConstraint(
        "status IN ('queued', 'running', 'succeeded', 'partial', 'failed')",
        name="ck_conversion_run_status",
    ),
    Index("ix_conversion_run_mapping", "mapping_id", "created_at"),
)

converted_invoice = Table(
    "converted_invoice",
    metadata,
    Column("id", String(26), primary_key=True),
    Column("conversion_run_id", String(26), ForeignKey("conversion_run.id"), nullable=False),
    Column("sample_file_id", String(26), ForeignKey("sample_file.id"), nullable=False),
    Column("position", Integer, nullable=False),
    Column("invoice_id", String(200), nullable=True),
    Column("type_code", String(8), nullable=False),
    Column("source_ref", JSONB, nullable=False),
    Column("ubl_storage_key", String(80), nullable=False),
    Column("ubl_sha256", String(64), nullable=False),
    Column("valid", Boolean, nullable=False),
    Column("conversion_issues", JSONB, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Index("ix_converted_invoice_run", "conversion_run_id", "position"),
)

validation_issue = Table(
    "validation_issue",
    metadata,
    Column("id", String(26), primary_key=True),
    Column("converted_invoice_id", String(26), ForeignKey("converted_invoice.id"), nullable=False),
    Column("layer", String(16), nullable=False),
    Column("rule_id", String(64), nullable=False),
    Column("severity", String(16), nullable=False),
    Column("message", Text, nullable=False),
    Column("xpath", Text, nullable=True),
    Column("source_ref", String(200), nullable=True),
    Index("ix_validation_issue_invoice", "converted_invoice_id"),
)


# P1-10: AI draft runs. ``stage`` shows progress (queued, profiles, model, checks, done); the
# created draft is a ``mapping`` row; model, prompt version, input hashes and cost are kept
# for audit (PRD E3-S1 AC6).
draft_run = Table(
    "draft_run",
    metadata,
    Column("id", String(26), primary_key=True),
    Column("onboarding_id", String(26), ForeignKey("onboarding.id"), nullable=False),
    Column("status", String(16), nullable=False),
    Column("stage", String(16), nullable=False, server_default="queued"),
    Column("requested_by", String(128), nullable=False),
    Column("started_at", DateTime(timezone=True), nullable=True),
    Column("finished_at", DateTime(timezone=True), nullable=True),
    Column("mapping_id", String(26), ForeignKey("mapping.id"), nullable=True),
    Column("origin", String(16), nullable=True),
    Column("fallback_reason", Text, nullable=True),
    Column("model", String(100), nullable=True),
    Column("prompt_version", String(100), nullable=True),
    Column("input_hashes", JSONB, nullable=True),
    Column("prompt_tokens", Integer, nullable=True),
    Column("completion_tokens", Integer, nullable=True),
    Column("cost", Numeric(12, 6), nullable=True),
    Column("details", JSONB, nullable=True),
    Column("error", Text, nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("row_version", Integer, nullable=False, server_default="1"),
    CheckConstraint(
        "status IN ('queued', 'running', 'succeeded', 'failed')", name="ck_draft_run_status"
    ),
    CheckConstraint("origin IN ('ai', 'baseline')", name="ck_draft_run_origin"),
    Index("ix_draft_run_onboarding", "onboarding_id", "created_at"),
)
