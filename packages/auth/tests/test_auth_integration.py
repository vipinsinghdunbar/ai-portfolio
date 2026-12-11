"""SqlTokenStore and SqlRoleStore against real Postgres (F0-3).

Skips without a database outside CI; in CI (``ENVIRONMENT=ci``) that is a failure.
"""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest
from portfolio_auth import (
    Role,
    SqlRoleStore,
    SqlTokenStore,
    TokenService,
    api_token_table,
    role_assignment_table,
)
from portfolio_core.ids import new_id
from sqlalchemy import Engine, MetaData, Table, create_engine, text
from sqlalchemy.exc import OperationalError

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def pg_engine() -> Iterator[Engine]:
    url = os.environ.get("DATABASE_URL", "")
    if not url:
        if os.environ.get("ENVIRONMENT") == "ci":
            pytest.fail("DATABASE_URL must be set in CI")
        pytest.skip("DATABASE_URL not set")
    engine = create_engine(url)
    try:
        with engine.connect() as conn:
            conn.execute(text("select 1"))
    except OperationalError as exc:
        if os.environ.get("ENVIRONMENT") == "ci":
            pytest.fail(f"database unreachable in CI: {exc}")
        pytest.skip("database unreachable")
    yield engine
    engine.dispose()


@pytest.fixture
def tables(pg_engine: Engine) -> Iterator[tuple[Table, Table]]:
    schema = f"auth_test_{new_id().lower()}"
    with pg_engine.begin() as c:
        c.execute(text(f'create schema "{schema}"'))
    md = MetaData(schema=schema)
    tokens, roles = api_token_table(md), role_assignment_table(md)
    md.create_all(pg_engine)
    yield tokens, roles
    with pg_engine.begin() as c:
        c.execute(text(f'drop schema "{schema}" cascade'))


def test_token_round_trip(pg_engine: Engine, tables: tuple[Table, Table]) -> None:
    svc = TokenService(SqlTokenStore(pg_engine, tables[0]))
    plain, record = svc.create("vipin", "ci", {"gate": Role.BUILDER}, ["gate:check"])
    p = svc.verify(plain)
    assert p is not None
    assert p.roles == {"gate": Role.BUILDER}
    assert [r.id for r in svc.store.list_for("vipin")] == [record.id]
    assert svc.verify(f"pft_{record.id}_wrong") is None
    assert not svc.revoke(record.id, "mallory")
    assert svc.revoke(record.id, "vipin")
    assert svc.verify(plain) is None
    assert not svc.revoke(record.id, "vipin")


def test_secret_not_stored(pg_engine: Engine, tables: tuple[Table, Table]) -> None:
    svc = TokenService(SqlTokenStore(pg_engine, tables[0]))
    plain, _ = svc.create("vipin", "ci", {}, [])
    secret = plain.split("_", 2)[2]
    with pg_engine.connect() as c:
        dump = str(c.execute(tables[0].select()).all())
    assert secret not in dump


def test_role_grant_replaces(pg_engine: Engine, tables: tuple[Table, Table]) -> None:
    store = SqlRoleStore(pg_engine, tables[1])
    assert store.roles_for("alice") == {}
    store.grant("alice", "gate", Role.VIEWER, granted_by="vipin")
    store.grant("alice", "gate", Role.APPROVER, granted_by="vipin")
    store.grant("alice", "*", Role.VIEWER, granted_by="vipin")
    assert store.roles_for("alice") == {"gate": Role.APPROVER, "*": Role.VIEWER}
