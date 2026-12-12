"""Sample-file API (P1-2) against Postgres: limits before storage, duplicates, roles, audit."""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from onboarding.ingest.upload import MAX_BYTES, MAX_FILES_PER_ONBOARDING
from onboarding.main import build_app
from onboarding.repository.schema import (
    api_token,
    audit_event,
    file_profile,
    onboarding,
    sample_file,
)
from onboarding.repository.storage import LocalFileStorage
from onboarding.settings import OnboardingSettings
from onboarding.testing import migrated_schema
from portfolio_auth import Role, SqlTokenStore, TokenService
from portfolio_core.ids import new_id
from sqlalchemy import Engine, create_engine, delete, select, text
from sqlalchemy.exc import OperationalError

pytestmark = pytest.mark.integration

CSV = "Fakturanr;Dato;Beløb\nF-1;01-12-2026;10,50\nF-2;02-12-2026;20,00\n".encode()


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
def ctx(engine: Engine, tmp_path: Path) -> tuple[TestClient, Path]:
    with engine.begin() as conn:
        conn.execute(delete(file_profile))
        conn.execute(delete(sample_file))
        conn.execute(delete(onboarding))
    store = tmp_path / "store"
    app = build_app(
        OnboardingSettings(environment="ci"), engine=engine, storage=LocalFileStorage(store)
    )
    return TestClient(app), store


def _h(
    engine: Engine, role: Role, scopes: tuple[str, ...] = ("onboardings:write",)
) -> dict[str, str]:
    plain, _ = TokenService(SqlTokenStore(engine, api_token)).create(
        f"user-{new_id()}", "t", {"onboarding": role}, list(scopes)
    )
    return {"authorization": f"Bearer {plain}"}


def _onboarding(client: TestClient, headers: dict[str, str]) -> str:
    body = {"partner_name": "SYNTHETIC Partner", "country": "DK", "doc_types": ["invoice"]}
    return str(client.post("/api/v1/onboardings", json=body, headers=headers).json()["id"])


def _stored(store: Path) -> list[Path]:
    return [p for p in store.rglob("*") if p.is_file()] if store.exists() else []


def test_upload_list_and_delete(ctx: tuple[TestClient, Path], engine: Engine) -> None:
    client, store = ctx
    b = _h(engine, Role.BUILDER)
    oid = _onboarding(client, b)
    res = client.post(
        f"/api/v1/onboardings/{oid}/files",
        headers=b,
        files={"file": ("../SYNTHETIC partner.csv", CSV, "text/csv")},
    )
    assert res.status_code == 201
    item = res.json()
    assert item["filename"] == "SYNTHETIC partner.csv"
    assert (item["kind"], item["delimiter"], item["encoding"]) == ("csv", "semicolon", "utf-8")
    assert item["columns"] == 3
    assert res.headers["location"] == f"/api/v1/files/{item['id']}"
    assert len(_stored(store)) == 1
    listed = client.get(f"/api/v1/onboardings/{oid}/files").json()
    assert [f["id"] for f in listed] == [item["id"]]
    assert "storage_key" not in listed[0]

    assert client.delete(f"/api/v1/files/{item['id']}", headers=b).status_code == 204
    assert client.get(f"/api/v1/onboardings/{oid}/files").json() == []
    assert client.delete(f"/api/v1/files/{item['id']}", headers=b).status_code == 404
    with engine.connect() as conn:
        actions = [
            r[0]
            for r in conn.execute(
                select(audit_event.c.action)
                .where(audit_event.c.entity_id == item["id"])
                .order_by(audit_event.c.ts)
            )
        ]
    assert actions == ["sample_file.uploaded", "sample_file.deleted"]


def test_duplicate_is_flagged_and_not_stored_twice(
    ctx: tuple[TestClient, Path], engine: Engine
) -> None:
    client, _ = ctx
    b = _h(engine, Role.BUILDER)
    oid = _onboarding(client, b)
    url = f"/api/v1/onboardings/{oid}/files"
    first = client.post(url, headers=b, files={"file": ("a.csv", CSV)}).json()
    dup = client.post(url, headers=b, files={"file": ("copy.csv", CSV)})
    assert dup.status_code == 409
    assert first["id"] in dup.json()["detail"]
    client.delete(f"/api/v1/files/{first['id']}", headers=b)
    assert client.post(url, headers=b, files={"file": ("again.csv", CSV)}).status_code == 201


def test_limits_are_enforced_before_storage(ctx: tuple[TestClient, Path], engine: Engine) -> None:
    client, store = ctx
    b = _h(engine, Role.BUILDER)
    oid = _onboarding(client, b)
    url = f"/api/v1/onboardings/{oid}/files"
    big = b"a;b\n" + b"1;2\n" * (MAX_BYTES // 4)
    assert client.post(url, headers=b, files={"file": ("big.csv", big)}).status_code == 413
    evil = b'<?xml version="1.0"?><!DOCTYPE r [<!ENTITY x SYSTEM "file:///etc/passwd">]><r/>'
    assert client.post(url, headers=b, files={"file": ("x.xml", evil)}).status_code == 422
    assert client.post(url, headers=b, files={"file": ("x.pdf", b"%PDF-1.7")}).status_code == 415
    assert _stored(store) == []
    for i in range(MAX_FILES_PER_ONBOARDING):
        data = CSV + f"F-{i + 10};03-12-2026;1,00\n".encode()
        assert client.post(url, headers=b, files={"file": (f"{i}.csv", data)}).status_code == 201
    over = client.post(url, headers=b, files={"file": ("11.csv", CSV + b"X;Y;Z\n")})
    assert over.status_code == 409
    assert "at most 10" in over.json()["detail"]
    assert len(_stored(store)) == MAX_FILES_PER_ONBOARDING


def test_roles_archive_and_missing(ctx: tuple[TestClient, Path], engine: Engine) -> None:
    client, _ = ctx
    b = _h(engine, Role.BUILDER)
    oid = _onboarding(client, b)
    url = f"/api/v1/onboardings/{oid}/files"
    file = {"file": ("a.csv", CSV)}
    assert client.post(url, files=file).status_code == 403
    assert client.post(url, headers=_h(engine, Role.VIEWER), files=file).status_code == 403
    assert client.post(url, headers=_h(engine, Role.BUILDER, ()), files=file).status_code == 403
    missing = f"/api/v1/onboardings/{new_id()}/files"
    assert client.post(missing, headers=b, files=file).status_code == 404
    assert client.get(missing).status_code == 404
    client.post(f"/api/v1/onboardings/{oid}:archive", headers=b)
    assert client.post(url, headers=b, files=file).status_code == 409


def test_profile_is_computed_and_can_be_corrected(
    ctx: tuple[TestClient, Path], engine: Engine
) -> None:
    client, _ = ctx
    b = _h(engine, Role.BUILDER)
    oid = _onboarding(client, b)
    data = "Fakturanr;Dato;Vare;Beløb\nF-1;01-12-2026;Kaffe;10,50\nF-1;01-12-2026;Te;2,00\n"
    file_id = client.post(
        f"/api/v1/onboardings/{oid}/files", headers=b, files={"file": ("p.csv", data.encode())}
    ).json()["id"]
    res = client.get(f"/api/v1/files/{file_id}/profile")
    assert res.status_code == 200
    prof = res.json()["profile"]
    assert prof["structure"] == "flat"
    cols = {c["name"]: c for c in prof["columns"]}
    assert cols["Dato"]["format"]["date"] == "%d-%m-%Y"
    assert cols["Beløb"]["format"]["decimal"] == ","
    version = res.headers["etag"]

    url = f"/api/v1/files/{file_id}/profile/structure"
    body = {"structure": "flat", "invoice_key": "Fakturanr", "levels": {"Vare": "line"}}
    assert client.patch(url, json=body, headers=_h(engine, Role.VIEWER)).status_code == 403
    assert client.patch(url, json=body, headers=b).status_code == 422  # no If-Match
    bad = {**body, "levels": {"Nope": "line"}}
    assert client.patch(url, json=bad, headers={**b, "if-match": version}).status_code == 422
    no_key = {"structure": "flat", "levels": {}}
    assert client.patch(url, json=no_key, headers={**b, "if-match": version}).status_code == 422
    ok = client.patch(url, json=body, headers={**b, "if-match": version})
    assert ok.status_code == 200
    out = ok.json()
    assert out["corrected_by"]
    assert out["profile"]["invoice_key"] == "Fakturanr"
    vare = next(c for c in out["profile"]["columns"] if c["name"] == "Vare")
    assert (vare["level"], vare["level_confidence"]) == ("line", 1.0)
    assert client.patch(url, json=body, headers={**b, "if-match": version}).status_code == 409
    with engine.connect() as conn:
        actions = [
            r[0]
            for r in conn.execute(
                select(audit_event.c.action).where(audit_event.c.entity_id == file_id)
            )
        ]
    assert "file_profile.corrected" in actions
    assert client.get(f"/api/v1/files/{new_id()}/profile").status_code == 404
