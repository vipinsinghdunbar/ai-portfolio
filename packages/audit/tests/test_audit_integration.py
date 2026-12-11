"""F0-4 integration test: the app role cannot UPDATE, DELETE or TRUNCATE audit events."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from portfolio_audit import (
    ActorType,
    AuditEvent,
    append_only_statements,
    audit_event_table,
    grant_statements,
    record,
)
from sqlalchemy import Engine, MetaData, create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

pytestmark = pytest.mark.integration

APP_ROLE = "audit_test_app"
APP_PASSWORD = "audit-test-only"  # noqa: S105 - throwaway role created and dropped by this test


@pytest.fixture
def schema(admin_engine: Engine) -> Iterator[tuple[MetaData, Engine]]:
    md = MetaData()
    table = audit_event_table(md)
    with admin_engine.begin() as conn:
        conn.execute(text(f"DROP TABLE IF EXISTS {table.name}"))
        conn.execute(text(f"DROP ROLE IF EXISTS {APP_ROLE}"))
        conn.execute(text(f"CREATE ROLE {APP_ROLE} LOGIN PASSWORD '{APP_PASSWORD}'"))
        md.create_all(conn)
        for stmt in append_only_statements() + grant_statements(APP_ROLE):
            conn.execute(text(stmt))
    url = make_url(str(admin_engine.url)).set(username=APP_ROLE, password=APP_PASSWORD)
    app_engine = create_engine(url)
    yield md, app_engine
    app_engine.dispose()
    with admin_engine.begin() as conn:
        conn.execute(text(f"DROP TABLE IF EXISTS {table.name}"))
        conn.execute(text("DROP FUNCTION IF EXISTS audit_event_append_only()"))
        conn.execute(text(f"DROP ROLE IF EXISTS {APP_ROLE}"))


def _event(**over: object) -> AuditEvent:
    base: dict[str, object] = dict(
        actor_id="u1",
        actor_type=ActorType.USER,
        product="onboarding",
        action="approve",
        entity_type="mapping",
        entity_id="m1",
        before={"status": "draft"},
        after={"status": "approved"},
        reason="four-eyes check done",
        request_id="req-1",
    )
    base.update(over)
    return AuditEvent(**base)


def test_app_role_can_insert_and_read(schema: tuple[MetaData, Engine]) -> None:
    md, app = schema
    table = md.tables["audit_event"]
    with Session(app) as s, s.begin():
        record(s, table, _event())
    with app.connect() as conn:
        rows = conn.execute(select(table)).mappings().all()
    assert len(rows) == 1
    assert rows[0]["after"] == {"status": "approved"}


def test_audit_row_rolls_back_with_the_change(schema: tuple[MetaData, Engine]) -> None:
    md, app = schema
    table = md.tables["audit_event"]
    with Session(app) as s, s.begin():
        record(s, table, _event(entity_id="m2"))
        s.rollback()
    with app.connect() as conn:
        assert conn.execute(select(table)).all() == []


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE audit_event SET reason = 'edited'",
        "DELETE FROM audit_event",
        "TRUNCATE audit_event",
    ],
)
def test_app_role_cannot_change_history(schema: tuple[MetaData, Engine], sql: str) -> None:
    md, app = schema
    with Session(app) as s, s.begin():
        record(s, md.tables["audit_event"], _event())
    with app.begin() as conn, pytest.raises(DBAPIError, match=r"permission denied|append-only"):
        conn.execute(text(sql))


@pytest.mark.parametrize("sql", ["UPDATE audit_event SET reason = 'x'", "DELETE FROM audit_event"])
def test_even_the_owner_cannot_change_history(
    schema: tuple[MetaData, Engine], admin_engine: Engine, sql: str
) -> None:
    md, app = schema
    with Session(app) as s, s.begin():
        record(s, md.tables["audit_event"], _event())
    with admin_engine.begin() as conn, pytest.raises(DBAPIError, match="append-only"):
        conn.execute(text(sql))
