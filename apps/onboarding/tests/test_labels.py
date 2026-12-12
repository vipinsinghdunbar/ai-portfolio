"""Gold-label review (P1-D3): decisions, audit, stale detection, dataset update, API roles.

Runs against Postgres in a throwaway schema migrated with Alembic, so the migration is tested
too. Skips without a database outside CI; in CI (``ENVIRONMENT=ci``) that is a failure.
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from onboarding.labels.service import (
    DecisionIn,
    apply_decisions,
    decide,
    get_label,
    gold_sha256,
    list_labels,
)
from onboarding.main import build_app
from onboarding.repository.schema import api_token, audit_event, gold_label_decision
from onboarding.settings import OnboardingSettings
from onboarding.synthetic.splits import SPLIT_OF, write_eval_datasets
from onboarding.synthetic.templates import TEMPLATES
from portfolio_auth import Role, SqlTokenStore, TokenService
from portfolio_core.errors import Conflict, NotFound, ValidationFailed
from portfolio_core.ids import new_id
from portfolio_evalkit.dataset import LabelStatus, Split, load_jsonl
from sqlalchemy import Engine, create_engine, func, insert, select, text, update
from sqlalchemy.exc import DBAPIError, OperationalError

pytestmark = pytest.mark.integration

APP_DIR = Path(__file__).resolve().parents[1]
DEV_ID = next(t.id for t in TEMPLATES if SPLIT_OF[t.id] is Split.DEV)
HELDOUT_ID = next(t.id for t in TEMPLATES if SPLIT_OF[t.id] is Split.HELDOUT)


def _sha(template_id: str) -> str:
    return gold_sha256(next(t for t in TEMPLATES if t.id == template_id).gold_mapping())


@pytest.fixture(scope="module")
def engine() -> Iterator[Engine]:
    url = os.environ.get("DATABASE_URL", "")
    if not url:
        if os.environ.get("ENVIRONMENT") == "ci":
            pytest.fail("DATABASE_URL must be set in CI")
        pytest.skip("DATABASE_URL not set")
    admin = create_engine(url)
    try:
        with admin.connect() as conn:
            conn.execute(text("select 1"))
    except OperationalError as exc:
        if os.environ.get("ENVIRONMENT") == "ci":
            pytest.fail(f"database unreachable in CI: {exc}")
        pytest.skip("database unreachable")
    schema = f"onb_test_{new_id().lower()}"
    with admin.begin() as conn:
        conn.execute(text(f'create schema "{schema}"'))
    eng = create_engine(url, connect_args={"options": f"-csearch_path={schema}"})
    cfg = Config(str(APP_DIR / "alembic.ini"))
    with eng.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
    yield eng
    eng.dispose()
    with admin.begin() as conn:
        conn.execute(text(f'drop schema "{schema}" cascade'))
    admin.dispose()


@pytest.fixture
def clean(engine: Engine) -> Engine:
    """Fresh decision state per test. Rows are append-only, so the test switches the
    trigger off as the table owner, deletes, and switches it back on."""
    with engine.begin() as conn:
        conn.execute(text("alter table gold_label_decision disable trigger user"))
        conn.execute(text("delete from gold_label_decision"))
        conn.execute(text("alter table gold_label_decision enable trigger user"))
    return engine


def test_hash_ignores_label_status_and_is_stable() -> None:
    gold = TEMPLATES[0].gold_mapping()
    assert gold_sha256(gold) == gold_sha256({**gold, "labels_status": "approved"})
    assert gold_sha256(gold) != gold_sha256({**gold, "family": "other"})
    assert len({gold_sha256(t.gold_mapping()) for t in TEMPLATES}) == len(TEMPLATES)


def test_migration_downgrades_and_upgrades(engine: Engine) -> None:
    cfg = Config(str(APP_DIR / "alembic.ini"))
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.downgrade(cfg, "base")
        assert conn.execute(text("select to_regclass('gold_label_decision')")).scalar() is None
        command.upgrade(cfg, "head")
        assert conn.execute(text("select to_regclass('gold_label_decision')")).scalar()


def test_everything_starts_as_draft(clean: Engine) -> None:
    with clean.begin() as conn:
        rows = list_labels(conn)
    assert len(rows) == len(TEMPLATES)
    assert {r.status for r in rows} == {"draft"}
    assert {r.split for r in rows} == set(Split)


def test_detail_has_gold_and_synthetic_examples(clean: Engine) -> None:
    with clean.begin() as conn:
        detail = get_label(conn, DEV_ID, actor="rita")
    assert detail.gold["template_id"] == DEV_ID
    mapped = [c["column"] for c in detail.gold["columns"]]
    assert all(detail.examples.get(col) for col in mapped)
    assert detail.terms["BT-1"].mandatory
    assert {c["bt"] for c in detail.gold["columns"]} <= set(detail.terms)
    with clean.begin() as conn, pytest.raises(NotFound):
        get_label(conn, "no-such-layout", actor="rita")


def test_approve_records_decision_and_audit(clean: Engine) -> None:
    with clean.begin() as conn:
        audits_before = conn.execute(select(func.count()).select_from(audit_event)).scalar_one()
        out = decide(
            conn, DEV_ID, DecisionIn(decision="approved", gold_sha256=_sha(DEV_ID)), actor="vipin"
        )
    assert out.status == "approved"
    with clean.begin() as conn:
        status = {r.template_id: r.status for r in list_labels(conn)}
        audit = (
            conn.execute(select(audit_event).order_by(audit_event.c.ts.desc()).limit(1))
            .mappings()
            .one()
        )
        audits_after = conn.execute(select(func.count()).select_from(audit_event)).scalar_one()
    assert status[DEV_ID] == "approved"
    assert sum(s == "approved" for s in status.values()) == 1
    assert audits_after == audits_before + 1
    assert audit["action"] == "gold_label.approved"
    assert audit["entity_id"] == DEV_ID
    assert audit["actor_id"] == "vipin"
    assert audit["before"] == {"status": "draft"}


def test_decisions_are_append_only(clean: Engine) -> None:
    with clean.begin() as conn:
        decide(
            conn, DEV_ID, DecisionIn(decision="approved", gold_sha256=_sha(DEV_ID)), actor="vipin"
        )
    with pytest.raises(DBAPIError), clean.begin() as conn:
        conn.execute(update(gold_label_decision).values(decided_by="someone-else"))


def test_wrong_hash_conflicts_and_rejection_needs_note(clean: Engine) -> None:
    with clean.begin() as conn, pytest.raises(Conflict):
        decide(conn, DEV_ID, DecisionIn(decision="approved", gold_sha256="0" * 64), actor="v")
    with clean.begin() as conn, pytest.raises(ValidationFailed):
        decide(
            conn,
            DEV_ID,
            DecisionIn(decision="rejected", gold_sha256=_sha(DEV_ID), note="  "),
            actor="v",
        )


def test_old_approval_becomes_stale(clean: Engine) -> None:
    from portfolio_core.timeutil import utcnow

    with clean.begin() as conn:
        conn.execute(
            insert(gold_label_decision).values(
                id=new_id(),
                template_id=DEV_ID,
                gold_sha256="f" * 64,
                decision="approved",
                decided_by="vipin",
                decided_at=utcnow(),
            )
        )
        status = {r.template_id: r.status for r in list_labels(conn)}
    assert status[DEV_ID] == "stale"


def test_latest_decision_wins(clean: Engine) -> None:
    sha = _sha(DEV_ID)
    with clean.begin() as conn:
        decide(conn, DEV_ID, DecisionIn(decision="approved", gold_sha256=sha), actor="vipin")
        decide(
            conn,
            DEV_ID,
            DecisionIn(decision="rejected", gold_sha256=sha, note="BT-9 is the due date, not BT-2"),
            actor="vipin",
        )
        row = next(r for r in list_labels(conn) if r.template_id == DEV_ID)
    assert row.status == "rejected"
    assert row.decision is not None
    assert row.decision.note == "BT-9 is the due date, not BT-2"


def test_apply_marks_only_approved_matching_items(clean: Engine, tmp_path: Path) -> None:
    eval_root, heldout_root = tmp_path / "eval", tmp_path / "heldout"
    write_eval_datasets(eval_root, heldout_root, seed=3, files=2, invoices=2)
    dev = eval_root / "dev.jsonl"
    with clean.begin() as conn:
        decide(
            conn, DEV_ID, DecisionIn(decision="approved", gold_sha256=_sha(DEV_ID)), actor="vipin"
        )
        counts = apply_decisions(conn, dev)
    items = load_jsonl(dev, [Split.DEV])
    approved = [i for i in items if i.labels_status is LabelStatus.APPROVED]
    assert counts == {"approved": 2, "draft": len(items) - 2}
    assert {i.input["template_id"] for i in approved} == {DEV_ID}
    assert all(i.labeller == "vipin" and i.labelled_at for i in approved)
    assert all(i.expected["labels_status"] == "approved" for i in approved)

    with clean.begin() as conn:
        decide(
            conn,
            DEV_ID,
            DecisionIn(decision="rejected", gold_sha256=_sha(DEV_ID), note="wrong"),
            actor="vipin",
        )
        assert apply_decisions(conn, dev)["approved"] == 0
    assert all(i.labeller is None for i in load_jsonl(dev, [Split.DEV]))


def test_apply_ignores_items_whose_gold_changed(clean: Engine, tmp_path: Path) -> None:
    write_eval_datasets(tmp_path / "e", tmp_path / "h", seed=3, files=1, invoices=2)
    dev = tmp_path / "e" / "dev.jsonl"
    rows = [json.loads(line) for line in dev.read_text().splitlines()]
    for row in rows:
        row["expected"]["family"] = "edited-by-hand"
    dev.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    with clean.begin() as conn:
        decide(
            conn, DEV_ID, DecisionIn(decision="approved", gold_sha256=_sha(DEV_ID)), actor="vipin"
        )
        assert apply_decisions(conn, dev)["approved"] == 0


# --- HTTP ---------------------------------------------------------------------------------


def _client(engine: Engine, *, anonymous: bool = True) -> TestClient:
    settings = OnboardingSettings(
        auth_roles="rita:onboarding:reviewer,val:onboarding:viewer",
        allow_anonymous_demo=anonymous,
        environment="ci",
    )
    return TestClient(build_app(settings, engine=engine))


def _token(engine: Engine, role: Role, scopes: list[str]) -> dict[str, str]:
    plain, _ = TokenService(SqlTokenStore(engine, api_token)).create(
        f"user-{new_id()}", "test", {"onboarding": role}, scopes
    )
    return {"authorization": f"Bearer {plain}"}


def test_api_roles_and_scopes(clean: Engine) -> None:
    client = _client(clean)
    reviewer = _token(clean, Role.REVIEWER, [])
    approver_no_scope = _token(clean, Role.APPROVER, [])
    approver = _token(clean, Role.APPROVER, ["labels:decide"])
    body: dict[str, Any] = {"decision": "approved", "gold_sha256": _sha(DEV_ID)}

    assert client.get("/api/v1/eval/labels").status_code == 403  # anonymous demo viewer
    assert client.get("/api/v1/me").json()["kind"] == "anonymous"
    who = client.get("/api/v1/me", headers=approver).json()
    assert who["role"] == "approver"
    assert who["scopes"] == ["labels:decide"]
    assert (
        client.get("/api/v1/eval/labels", headers=_token(clean, Role.VIEWER, [])).status_code == 403
    )
    listing = client.get("/api/v1/eval/labels", headers=reviewer)
    assert listing.status_code == 200
    assert len(listing.json()) == len(TEMPLATES)
    detail = client.get(f"/api/v1/eval/labels/{DEV_ID}", headers=reviewer).json()
    assert detail["gold_sha256"] == _sha(DEV_ID)
    assert detail["examples"]

    url = f"/api/v1/eval/labels/{DEV_ID}/decision"
    assert client.post(url, json=body, headers=reviewer).status_code == 403
    assert client.post(url, json=body, headers=approver_no_scope).status_code == 403
    ok = client.post(url, json=body, headers=approver)
    assert ok.status_code == 200
    assert ok.json()["status"] == "approved"
    stale = client.post(url, json={**body, "gold_sha256": "1" * 64}, headers=approver)
    assert stale.status_code == 409
    assert stale.headers["content-type"].startswith("application/problem+json")
    assert (
        client.post("/api/v1/eval/labels/nope/decision", json=body, headers=approver).status_code
        == 404
    )


def test_api_requires_sign_in_without_demo(clean: Engine) -> None:
    client = _client(clean, anonymous=False)
    assert client.get("/api/v1/eval/labels").status_code == 401
    assert client.get("/api/v1/me").status_code == 401
    assert client.get("/readyz").status_code == 200


def test_heldout_detail_is_access_logged(clean: Engine, capsys: pytest.CaptureFixture[str]) -> None:
    with clean.begin() as conn:
        get_label(conn, HELDOUT_ID, actor="rita")
    assert "heldout_access" in capsys.readouterr().out
