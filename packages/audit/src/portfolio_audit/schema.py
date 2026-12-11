"""Table definition and append-only DDL for ``audit_event``.

Apps add :func:`audit_event_table` to their own SQLAlchemy ``MetaData`` and run
:func:`append_only_statements` and :func:`grant_statements` from an Alembic migration.
"""

from __future__ import annotations

import re

from sqlalchemy import Column, DateTime, Index, MetaData, String, Table, Text, func
from sqlalchemy.dialects.postgresql import JSONB

AUDIT_TABLE = "audit_event"
_IDENT = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


def audit_event_table(metadata: MetaData) -> Table:
    """Define the ``audit_event`` table on ``metadata`` (idempotent per metadata)."""
    if AUDIT_TABLE in metadata.tables:
        return metadata.tables[AUDIT_TABLE]
    return Table(
        AUDIT_TABLE,
        metadata,
        Column("id", String(26), primary_key=True),
        Column("ts", DateTime(timezone=True), nullable=False, server_default=func.now()),
        Column("actor_id", String(128), nullable=False),
        Column("actor_type", String(16), nullable=False),
        Column("product", String(32), nullable=False),
        Column("action", String(64), nullable=False),
        Column("entity_type", String(64), nullable=False),
        Column("entity_id", String(64), nullable=False),
        Column("before", JSONB, nullable=True),
        Column("after", JSONB, nullable=True),
        Column("reason", Text, nullable=True),
        Column("request_id", String(64), nullable=True),
        Index("ix_audit_event_entity", "entity_type", "entity_id", "ts"),
        Index("ix_audit_event_ts", "ts"),
    )


def _ident(name: str) -> str:
    if not _IDENT.match(name):
        raise ValueError(f"unsafe SQL identifier: {name!r}")
    return name


def append_only_statements(table: str = AUDIT_TABLE) -> list[str]:
    """SQL that makes ``table`` reject UPDATE, DELETE and TRUNCATE for every role."""
    t = _ident(table)
    return [
        f"""
        CREATE OR REPLACE FUNCTION {t}_append_only() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
          RAISE EXCEPTION '{t} is append-only (% denied)', TG_OP
            USING ERRCODE = 'insufficient_privilege';
        END;
        $$
        """,
        f"DROP TRIGGER IF EXISTS {t}_no_update_delete ON {t}",
        f"""
        CREATE TRIGGER {t}_no_update_delete BEFORE UPDATE OR DELETE ON {t}
        FOR EACH ROW EXECUTE FUNCTION {t}_append_only()
        """,
        f"DROP TRIGGER IF EXISTS {t}_no_truncate ON {t}",
        f"""
        CREATE TRIGGER {t}_no_truncate BEFORE TRUNCATE ON {t}
        FOR EACH STATEMENT EXECUTE FUNCTION {t}_append_only()
        """,
    ]


def grant_statements(app_role: str, table: str = AUDIT_TABLE) -> list[str]:
    """SQL granting ``app_role`` INSERT and SELECT on ``table`` and nothing else."""
    t, r = _ident(table), _ident(app_role)
    return [
        f"REVOKE ALL ON {t} FROM {r}",
        f"GRANT INSERT, SELECT ON {t} TO {r}",
    ]
