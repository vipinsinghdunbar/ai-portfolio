"""AI draft jobs and API (P1-10, PRD E3-S1) against Postgres.

The model is a scripted stub built from a dev layout's draft gold mapping, or a provider that
fails, or the default replay provider with no recordings. Needs DATABASE_URL.
"""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from onboarding import jobs
from onboarding.ai.prompts import load_prompt
from onboarding.main import build_app
from onboarding.repository.schema import api_token
from onboarding.repository.storage import LocalFileStorage
from onboarding.settings import OnboardingSettings
from onboarding.synthetic.model import generate_invoices
from onboarding.synthetic.templates import TEMPLATES, render
from onboarding.testing import migrated_schema
from onboarding.validation import Validator
from portfolio_auth import Role, SqlTokenStore, TokenService
from portfolio_core.ids import new_id
from portfolio_llm import ChatRequest, ChatResponse, GatewayUnavailable, Provider, StubProvider
from procrastinate.testing import InMemoryConnector
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import OperationalError

pytestmark = pytest.mark.integration
LAYOUT = next(t for t in TEMPLATES if t.id == "en-flat-comma")  # dev split
DATA = render(LAYOUT, generate_invoices(seed=8181, count=4))


def gold_answer() -> str:
    terms = [
        {"bt": c["bt"], "column": c["column"], "transforms": [], "confidence": 0.9,
         "rationale": "Header and example values match."}
        for c in LAYOUT.gold_mapping()["columns"]
    ]  # fmt: skip
    return json.dumps({"terms": terms, "unmapped_mandatory": []})


def _no_validator() -> Validator:
    raise AssertionError("draft jobs do not validate")


class Down:
    def complete(self, request: ChatRequest) -> ChatResponse:
        raise GatewayUnavailable("circuit open")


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


class Ctx:
    def __init__(self, engine: Engine, tmp: Path) -> None:
        settings = OnboardingSettings(environment="ci", replay_root=tmp / "replays")
        self.engine = engine
        self.storage = LocalFileStorage(tmp / "store")
        self.app = build_app(settings, engine=engine, storage=self.storage)
        self.client = TestClient(self.app)
        self.builder = self.headers(Role.BUILDER)
        self.queue = jobs.app.replace_connector(InMemoryConnector())
        self.procrastinate = self.queue.__enter__()
        self.procrastinate.open()
        task = self.procrastinate.configure_task(jobs.draft_run.name)
        self.app.state.defer_draft = lambda run_id: task.defer(run_id=run_id)
        self.replay_root = tmp / "replays"

    def use(self, provider: Callable[[], Provider] | None) -> None:
        jobs.configure(
            jobs.Runtime(self.engine, self.storage, _no_validator, provider, self.replay_root)
        )

    def headers(
        self, role: Role, scopes: tuple[str, ...] = ("onboardings:write",)
    ) -> dict[str, str]:
        plain, _ = TokenService(SqlTokenStore(self.engine, api_token)).create(
            f"user-{new_id()}", "t", {"onboarding": role}, list(scopes)
        )
        return {"authorization": f"Bearer {plain}"}

    def onboarding(self, upload: bool = True) -> str:
        body = {"partner_name": "SYNTHETIC Partner", "country": "DK", "doc_types": ["invoice"]}
        oid = str(
            self.client.post("/api/v1/onboardings", json=body, headers=self.builder).json()["id"]
        )
        if upload:
            res = self.client.post(
                f"/api/v1/onboardings/{oid}/files", files={"file": ("export.csv", DATA)},
                headers=self.builder,
            )  # fmt: skip
            assert res.status_code == 201, res.text
        return oid

    def draft(self, oid: str) -> dict[str, Any]:
        res = self.client.post(f"/api/v1/onboardings/{oid}/mappings:draft", headers=self.builder)
        assert res.status_code == 202, res.text
        self.procrastinate.run_worker(
            wait=False, install_signal_handlers=False, listen_notify=False
        )
        job = self.client.get(res.json()["status_url"], headers=self.builder).json()
        assert job["kind"] == "draft"
        assert job["done"] is True
        return dict(job)


@pytest.fixture
def ctx(engine: Engine, tmp_path: Path) -> Iterator[Ctx]:
    c = Ctx(engine, tmp_path)
    yield c
    c.queue.__exit__(None, None, None)
    jobs.configure(None)


def test_ai_draft_creates_a_mapping(ctx: Ctx) -> None:
    ctx.use(lambda: StubProvider([gold_answer()]))
    oid = ctx.onboarding()
    job = ctx.draft(oid)
    assert job["status"] == "succeeded"
    assert job["stage"] == "done"
    assert job["summary"]["origin"] == "ai"

    run = ctx.client.get(job["result_url"], headers=ctx.builder).json()
    assert run["origin"] == "ai"
    assert run["fallback_reason"] is None
    assert run["prompt_version"] == load_prompt("draft_mapping").ref
    assert run["input_hashes"] == [hashlib.sha256(DATA).hexdigest()]
    assert run["model"] == "reasoning-primary"
    assert run["details"]["confidence_kind"] == "uncalibrated"
    assert run["details"]["needs_confirmation"]

    mapping = ctx.client.get(f"/api/v1/mappings/{run['mapping_id']}", headers=ctx.builder).json()
    assert mapping["status"] == "draft"
    gold = {(c["bt"], c["column"]) for c in LAYOUT.gold_mapping()["columns"]}
    assert {(t["bt"], t["source"]) for t in mapping["spec"]["terms"]} == gold
    with ctx.engine.connect() as conn:
        actions = set(conn.execute(
            text("select action from audit_event where entity_id in (:r, :m)"),
            {"r": run["id"], "m": run["mapping_id"]},
        ).scalars())  # fmt: skip
    assert {"draft.requested", "mapping.created", "mapping.drafted"} <= actions


def test_gateway_down_drafts_from_baseline(ctx: Ctx) -> None:
    ctx.use(Down)
    job = ctx.draft(ctx.onboarding())
    assert job["status"] == "succeeded"
    assert job["summary"]["origin"] == "baseline"
    assert job["summary"]["fallback_reason"] == "GatewayUnavailable: circuit open"


def test_default_replay_without_recordings_falls_back(
    ctx: Ctx, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DEMO_MODE", "replay")
    ctx.use(None)
    job = ctx.draft(ctx.onboarding())
    assert job["summary"]["origin"] == "baseline"
    assert job["summary"]["fallback_reason"].startswith("ReplayMiss")


def test_draft_needs_samples_and_one_at_a_time(ctx: Ctx) -> None:
    ctx.use(lambda: StubProvider([gold_answer()]))
    empty = ctx.onboarding(upload=False)
    res = ctx.client.post(f"/api/v1/onboardings/{empty}/mappings:draft", headers=ctx.builder)
    assert res.status_code == 409
    oid = ctx.onboarding()
    first = ctx.client.post(f"/api/v1/onboardings/{oid}/mappings:draft", headers=ctx.builder)
    assert first.status_code == 202
    second = ctx.client.post(f"/api/v1/onboardings/{oid}/mappings:draft", headers=ctx.builder)
    assert second.status_code == 409


def test_roles_and_unknown_job(ctx: Ctx) -> None:
    oid = ctx.onboarding()
    viewer = ctx.headers(Role.VIEWER, ())
    res = ctx.client.post(f"/api/v1/onboardings/{oid}/mappings:draft", headers=viewer)
    assert res.status_code == 403
    assert ctx.client.get(f"/api/v1/jobs/{new_id()}", headers=viewer).status_code == 404
    assert ctx.client.get(f"/api/v1/draft-runs/{new_id()}", headers=viewer).status_code == 404
