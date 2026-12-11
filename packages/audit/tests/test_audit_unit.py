"""F0-4 unit tests: event model and SQL generation."""

import pytest
from portfolio_audit import (
    ActorType,
    AuditEvent,
    append_only_statements,
    audit_event_table,
    grant_statements,
)
from portfolio_core.ids import is_valid_id
from pydantic import ValidationError
from sqlalchemy import MetaData


def test_event_defaults_and_validation() -> None:
    e = AuditEvent(
        actor_id="u1",
        actor_type=ActorType.USER,
        product="onboarding",
        action="create",
        entity_type="onboarding",
        entity_id="o1",
    )
    assert is_valid_id(e.id)
    assert e.ts.tzinfo is not None
    with pytest.raises(ValidationError):
        AuditEvent(
            actor_id="",
            actor_type="robot",
            product="p",
            action="a",
            entity_type="t",
            entity_id="i",
        )


def test_table_is_defined_once_per_metadata() -> None:
    md = MetaData()
    t1 = audit_event_table(md)
    assert audit_event_table(md) is t1
    assert {c.name for c in t1.columns} >= {"id", "ts", "before", "after", "request_id"}


def test_ddl_rejects_unsafe_identifiers() -> None:
    with pytest.raises(ValueError, match="unsafe"):
        grant_statements("app; drop table x")
    with pytest.raises(ValueError, match="unsafe"):
        append_only_statements("Audit-Event")


def test_grants_are_insert_and_select_only() -> None:
    sql = " ".join(grant_statements("app_onboarding")).upper()
    assert "GRANT INSERT, SELECT" in sql
    assert "UPDATE" not in sql.replace("REVOKE ALL", "")
