"""Onboarding CRUD (P1-1, PRD E1 AC1-AC3 and E1-S2) against Postgres, including authz."""

from __future__ import annotations

import os
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from onboarding.main import build_app
from onboarding.repository.schema import (
    api_token,
    audit_event,
    file_profile,
    onboarding,
    sample_file,
)
from onboarding.settings import OnboardingSettings
from onboarding.testing import migrated_schema
from portfolio_auth import Role, SqlTokenStore, TokenService
from portfolio_core.ids import new_id
from sqlalchemy import Engine, create_engine, delete, select, text
from sqlalchemy.exc import OperationalError

pytestmark = pytest.mark.integration

URL = "/api/v1/onboardings"
BODY: dict[str, Any] = {
    "partner_name": "SYNTHETIC Nordlys Kaffe ApS",
    "country": "dk",
    "doc_types": ["invoice", "credit_note"],
    "notes": "sample partner",
}


@pytest.fixture(scope="module")
def engine() -> Iterator[Engine]:
    url = os.environ.get("DATABASE_URL", "")
    if not url:
        if os.environ.get("ENVIRONMENT") == "ci":
            pytest.fail("DATABASE_URL must be set in CI")
        pytest.skip("DATABASE_URL not set")
    try:
        with create_engine(url).connect() as conn:
            conn.execute(text("select 1"))
    except OperationalError as exc:
        if os.environ.get("ENVIRONMENT") == "ci":
            pytest.fail(f"database unreachable in CI: {exc}")
        pytest.skip("database unreachable")
    with migrated_schema(url) as eng:
        yield eng


@pytest.fixture
def client(engine: Engine) -> TestClient:
    with engine.begin() as conn:
        conn.execute(delete(file_profile))
        conn.execute(delete(sample_file))
        conn.execute(delete(onboarding))
    settings = OnboardingSettings(allow_anonymous_demo=True, environment="ci")
    return TestClient(build_app(settings, engine=engine))


def _h(
    engine: Engine,
    role: Role,
    scopes: tuple[str, ...] = ("onboardings:write",),
    user: str | None = None,
) -> dict[str, str]:
    plain, _ = TokenService(SqlTokenStore(engine, api_token)).create(
        user or f"user-{new_id()}", "t", {"onboarding": role}, list(scopes)
    )
    return {"authorization": f"Bearer {plain}"}


def _audits(engine: Engine, entity_id: str) -> list[str]:
    with engine.connect() as conn:
        rows = conn.execute(
            select(audit_event.c.action)
            .where(audit_event.c.entity_id == entity_id)
            .order_by(audit_event.c.ts)
        )
        return [r[0] for r in rows]


def test_create_records_owner_draft_and_audit(client: TestClient, engine: Engine) -> None:
    res = client.post(URL, json=BODY, headers=_h(engine, Role.BUILDER, user="sofie"))
    assert res.status_code == 201
    item = res.json()
    assert item["country"] == "DK"
    assert item["status"] == "draft"
    assert item["owner_id"] == "sofie"
    assert item["row_version"] == 1
    assert res.headers["location"] == f"{URL}/{item['id']}"
    assert res.headers["etag"] == '"1"'
    assert _audits(engine, item["id"]) == ["onboarding.created"]


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"country": "XX"}, "country"),
        ({"country": "DNK"}, "country"),
        ({"partner_name": "   "}, "partner_name"),
        ({"doc_types": []}, "doc_types"),
        ({"doc_types": ["invoice", "invoice"]}, "doc_types"),
        ({"doc_types": ["order"]}, "doc_types"),
        ({"unexpected": 1}, "unexpected"),
    ],
)
def test_create_validates_fields(
    client: TestClient, engine: Engine, change: dict[str, Any], field: str
) -> None:
    res = client.post(URL, json={**BODY, **change}, headers=_h(engine, Role.BUILDER))
    assert res.status_code == 422
    assert field in res.text


def test_roles_and_scopes(client: TestClient, engine: Engine) -> None:
    assert client.post(URL, json=BODY).status_code == 403  # anonymous demo is read-only
    assert client.post(URL, json=BODY, headers=_h(engine, Role.VIEWER)).status_code == 403
    assert client.post(URL, json=BODY, headers=_h(engine, Role.BUILDER, ())).status_code == 403
    assert client.get(URL).status_code == 200  # anonymous demo viewer may read
    created = client.post(URL, json=BODY, headers=_h(engine, Role.BUILDER)).json()
    client.post(f"{URL}/{created['id']}:archive", headers=_h(engine, Role.BUILDER))
    restore = f"{URL}/{created['id']}:restore"
    assert client.post(restore, headers=_h(engine, Role.APPROVER)).status_code == 403
    assert client.post(restore, headers=_h(engine, Role.ADMIN)).status_code == 200


def test_list_filters_searches_and_pages(client: TestClient, engine: Engine) -> None:
    b = _h(engine, Role.BUILDER)
    names = ["Alpha Foods", "Beta 100% Steel", "Gamma_Logistik", "alpha bakery"]
    ids = [
        client.post(URL, json={**BODY, "partner_name": n}, headers=b).json()["id"] for n in names
    ]
    client.post(f"{URL}/{ids[1]}:archive", headers=b, json={"reason": "duplicate"})

    listed = client.get(URL).json()
    assert [i["partner_name"] for i in listed["items"]] == [
        "alpha bakery",
        "Gamma_Logistik",
        "Alpha Foods",
    ]
    assert {i["partner_name"] for i in client.get(URL, params={"q": "ALPHA"}).json()["items"]} == {
        "Alpha Foods",
        "alpha bakery",
    }
    assert client.get(URL, params={"q": "%"}).json()["items"] == []
    assert [i["partner_name"] for i in client.get(URL, params={"q": "a_L"}).json()["items"]] == [
        "Gamma_Logistik"
    ]
    archived = client.get(URL, params={"status": "archived"}).json()["items"]
    assert [i["id"] for i in archived] == [ids[1]]

    first = client.get(URL, params={"limit": 2}).json()
    assert len(first["items"]) == 2
    assert first["next_cursor"]
    rest = client.get(URL, params={"limit": 2, "cursor": first["next_cursor"]}).json()
    assert [i["partner_name"] for i in rest["items"]] == ["Alpha Foods"]
    assert rest["next_cursor"] is None


def test_update_uses_optimistic_locking(client: TestClient, engine: Engine) -> None:
    b = _h(engine, Role.BUILDER)
    item = client.post(URL, json=BODY, headers=b).json()
    url = f"{URL}/{item['id']}"
    assert client.patch(url, json={"notes": "x"}, headers=b).status_code == 422  # no If-Match
    ok = client.patch(
        url, json={"notes": "called partner", "country": "se"}, headers={**b, "if-match": '"1"'}
    )
    assert ok.status_code == 200
    assert ok.json()["row_version"] == 2
    assert ok.json()["country"] == "SE"
    assert ok.headers["etag"] == '"2"'
    stale = client.patch(url, json={"notes": "late"}, headers={**b, "if-match": '"1"'})
    assert stale.status_code == 409
    assert client.get(url).json()["notes"] == "called partner"
    same = client.patch(url, json={"notes": "called partner"}, headers={**b, "if-match": '"2"'})
    assert same.json()["row_version"] == 2  # no-op does not bump the version or audit
    assert _audits(engine, item["id"]) == ["onboarding.created", "onboarding.updated"]
    with engine.connect() as conn:
        row = conn.execute(
            select(audit_event.c.before, audit_event.c.after).where(
                audit_event.c.action == "onboarding.updated", audit_event.c.entity_id == item["id"]
            )
        ).one()
    assert row.before == {"notes": "sample partner", "country": "DK"}
    assert row.after == {"notes": "called partner", "country": "SE"}


def test_archive_hides_and_restore_returns_previous_status(
    client: TestClient, engine: Engine
) -> None:
    b = _h(engine, Role.BUILDER)
    item = client.post(URL, json=BODY, headers=b).json()
    with engine.begin() as conn:  # simulate a later workflow state
        conn.execute(
            onboarding.update().where(onboarding.c.id == item["id"]).values(status="in_review")
        )
    url = f"{URL}/{item['id']}"
    archived = client.post(f"{url}:archive", headers=b, json={"reason": "partner paused"})
    assert archived.json()["status"] == "archived"
    assert client.get(URL).json()["items"] == []
    assert client.get(url).status_code == 200  # still readable directly
    assert (
        client.patch(
            url,
            json={"notes": "x"},
            headers={**b, "if-match": f'"{archived.json()["row_version"]}"'},
        ).status_code
        == 409
    )
    restored = client.post(f"{url}:restore", headers=_h(engine, Role.ADMIN))
    assert restored.json()["status"] == "in_review"
    assert client.post(f"{url}:restore", headers=_h(engine, Role.ADMIN)).status_code == 409
    assert _audits(engine, item["id"]) == [
        "onboarding.created",
        "onboarding.archived",
        "onboarding.restored",
    ]


def test_unknown_ids_are_404(client: TestClient, engine: Engine) -> None:
    missing = f"{URL}/{new_id()}"
    b = _h(engine, Role.ADMIN)
    assert client.get(missing).status_code == 404
    assert (
        client.patch(missing, json={"notes": "x"}, headers={**b, "if-match": '"1"'}).status_code
        == 404
    )
    assert client.post(f"{missing}:archive", headers=b).status_code == 404
    assert client.post(f"{missing}:restore", headers=b).status_code == 404
