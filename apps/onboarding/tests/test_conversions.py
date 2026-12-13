"""Mappings, conversion jobs and results API (P1-8) against Postgres.

The job runs through procrastinate with its in-memory connector (same task code as the real
worker); one test defers into the real Postgres queue. Needs DATABASE_URL and VALIDATION_ROOT.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient
from onboarding import jobs
from onboarding.main import build_app
from onboarding.repository.schema import api_token
from onboarding.repository.storage import LocalFileStorage
from onboarding.service.mappings import spec_json
from onboarding.settings import OnboardingSettings
from onboarding.synthetic.gold_spec import spec_from_gold
from onboarding.synthetic.model import CanonicalInvoice, generate_invoices
from onboarding.synthetic.templates import TEMPLATES, render
from onboarding.testing import migrated_schema
from onboarding.validation import Validator
from portfolio_auth import Role, SqlTokenStore, TokenService
from portfolio_core.ids import new_id
from procrastinate import PsycopgConnector
from procrastinate.testing import InMemoryConnector
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import OperationalError

pytestmark = pytest.mark.integration
VALIDATION_ROOT = os.environ.get("VALIDATION_ROOT")
LAYOUT = next(t for t in TEMPLATES if t.id == "en-flat-comma")  # dev split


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


Headers = dict[str, str]


class Ctx:
    def __init__(self, engine: Engine, tmp: Path, validation_root: Path) -> None:
        settings = OnboardingSettings(environment="ci", validation_root=validation_root)
        self.engine = engine
        self.app = build_app(settings, engine=engine, storage=LocalFileStorage(tmp / "store"))
        self.client = TestClient(self.app)
        self.builder = self.headers(Role.BUILDER)
        self.queue = jobs.app.replace_connector(InMemoryConnector())
        self.procrastinate = self.queue.__enter__()
        self.procrastinate.open()
        task = self.procrastinate.configure_task(jobs.convert_run.name)
        self.app.state.defer_conversion = lambda run_id: task.defer(run_id=run_id)

    def headers(
        self, role: Role, scopes: tuple[str, ...] = ("onboardings:write",)
    ) -> dict[str, str]:
        plain, _ = TokenService(SqlTokenStore(self.engine, api_token)).create(
            f"user-{new_id()}", "t", {"onboarding": role}, list(scopes)
        )
        return {"authorization": f"Bearer {plain}"}

    def last_job(self, mapping_id: str) -> str:
        with self.engine.connect() as conn:
            return str(conn.execute(
                text("select id from conversion_run where mapping_id = :m order by id desc"),
                {"m": mapping_id},
            ).scalars().first())  # fmt: skip

    def work(self) -> None:
        self.procrastinate.run_worker(
            wait=False, install_signal_handlers=False, listen_notify=False
        )

    def onboarding(self) -> str:
        body = {"partner_name": "SYNTHETIC Partner", "country": "DK", "doc_types": ["invoice"]}
        res = self.client.post("/api/v1/onboardings", json=body, headers=self.builder)
        return str(res.json()["id"])

    def upload(self, onboarding_id: str, name: str, data: bytes) -> str:
        res = self.client.post(
            f"/api/v1/onboardings/{onboarding_id}/files",
            files={"file": (name, data)},
            headers=self.builder,
        )
        assert res.status_code == 201, res.text
        return str(res.json()["id"])

    def mapping(self, onboarding_id: str, spec: dict[str, Any]) -> dict[str, Any]:
        res = self.client.post(
            f"/api/v1/onboardings/{onboarding_id}/mappings", json={"spec": spec},
            headers=self.builder,
        )  # fmt: skip
        assert res.status_code == 201, res.text
        return dict(res.json())

    def convert(self, mapping_id: str) -> dict[str, Any]:
        res = self.client.post(f"/api/v1/mappings/{mapping_id}:convert", headers=self.builder)
        assert res.status_code == 202, res.text
        self.work()
        job = self.client.get(res.json()["status_url"], headers=self.builder).json()
        assert job["done"] is True
        return dict(job)


@pytest.fixture
def ctx(engine: Engine, tmp_path: Path) -> Iterator[Ctx]:
    if not VALIDATION_ROOT:
        pytest.skip("VALIDATION_ROOT not set")
    c = Ctx(engine, tmp_path, Path(VALIDATION_ROOT))
    yield c
    c.queue.__exit__(None, None, None)


def _invoices(n: int = 4) -> list[CanonicalInvoice]:
    return generate_invoices(seed=8080, count=n)


def _spec(invs: list[CanonicalInvoice], buyer_endpoint: bool = False) -> dict[str, Any]:
    spec = spec_json(spec_from_gold(LAYOUT, invs[0]))
    if buyer_endpoint:  # the onboarding form would supply the buyer's Peppol address
        cvr = invs[0].buyer.vat_id.removeprefix(invs[0].buyer.country)
        spec["terms"].append({"bt": "BT-49", "constant": cvr, "level": "header",
                              "scheme_id": "0184"})  # fmt: skip
    return spec


def test_conversion_succeeds_and_results_are_browsable(ctx: Ctx) -> None:
    invs = [i for i in _invoices(20) if i.buyer.country == "DK" and i.type_code == "380"][:2]
    onb = ctx.onboarding()
    ctx.upload(onb, "SYNTHETIC_a.csv", render(LAYOUT, invs))
    m = ctx.mapping(onb, _spec(invs, buyer_endpoint=True))
    job = ctx.convert(m["id"])
    assert job["status"] == "succeeded", job
    assert job["summary"]["invoices"] == 2
    assert job["summary"]["valid"] == 2
    assert job["summary"]["versions"]["converter"]
    run = ctx.client.get(job["result_url"], headers=ctx.builder).json()
    assert [i["invoice_id"] for i in run["invoices"]] == [i.number for i in invs]
    inv = run["invoices"][0]
    detail = ctx.client.get(f"/api/v1/converted-invoices/{inv['id']}", headers=ctx.builder)
    assert detail.json()["valid"] is True
    assert detail.json()["source_ref"][0] == "row 1"
    xml = ctx.client.get(f"/api/v1/converted-invoices/{inv['id']}?format=xml",
                         headers=ctx.builder)  # fmt: skip
    assert xml.headers["content-type"].startswith("application/xml")
    assert invs[0].number.encode() in xml.content


def test_partial_run_lists_bad_files_and_invalid_invoices(ctx: Ctx) -> None:
    invs = _invoices(3)
    onb = ctx.onboarding()
    ctx.upload(onb, "SYNTHETIC_a.csv", render(LAYOUT, invs))
    other = next(t for t in TEMPLATES if t.id == "generic-json-en")
    bad = ctx.upload(onb, "SYNTHETIC_b.json", render(other, invs))
    m = ctx.mapping(onb, _spec(invs))  # no buyer electronic address -> invalid invoices
    job = ctx.convert(m["id"])
    assert job["status"] == "partial"
    summary = job["summary"]
    assert [f["file_id"] for f in summary["files_failed"]] == [bad]
    assert summary["invoices"] == 3
    assert summary["invalid"] == 3
    assert summary["fatal_by_layer"]["peppol"] >= 3
    assert any(r["rule_id"] == "PEPPOL-EN16931-R010" for r in summary["top_rules"])
    run = ctx.client.get(job["result_url"], headers=ctx.builder).json()
    first = run["invoices"][0]
    assert first["valid"] is False
    assert first["fatal"] >= 1
    detail = ctx.client.get(f"/api/v1/converted-invoices/{first['id']}", headers=ctx.builder)
    issues = detail.json()["issues"]
    assert {i["layer"] for i in issues} >= {"peppol"}
    assert all(i["source_ref"] for i in issues)


def test_reconciliation_issue_points_at_the_source_row(ctx: Ctx) -> None:
    invs = [i for i in _invoices(20) if len(i.lines) >= 2][:1]
    onb = ctx.onboarding()
    ctx.upload(onb, "SYNTHETIC_a.csv", render(LAYOUT, invs))
    spec = _spec(invs, buyer_endpoint=True)
    # a wrong transform: unit price read with the wrong decimal mark breaks the line net check
    for term in spec["terms"]:
        if term["bt"] == "BT-146":
            term["transforms"] = [{"fn": "parse_decimal",
                                   "args": {"decimal_separator": ".", "thousands_separator": ""}},
                                  {"fn": "round", "args": {"dp": 0}}]  # fmt: skip
    job = ctx.convert(ctx.mapping(onb, spec)["id"])
    assert job["status"] == "partial"
    run = ctx.client.get(job["result_url"], headers=ctx.builder).json()
    detail = ctx.client.get(f"/api/v1/converted-invoices/{run['invoices'][0]['id']}",
                            headers=ctx.builder).json()  # fmt: skip
    line_net = [i for i in detail["issues"] if i["rule_id"] == "REC-LINE-NET"]
    assert line_net
    assert line_net[0]["source_ref"] == "row 1"


def test_run_without_files_fails(ctx: Ctx) -> None:
    onb = ctx.onboarding()
    job = ctx.convert(ctx.mapping(onb, _spec(_invoices(1)))["id"])
    assert job["status"] == "failed"
    assert "no sample files" in job["error"]


def test_missing_artefacts_fail_the_run(ctx: Ctx, tmp_path: Path) -> None:
    jobs.configure(jobs.Runtime(ctx.engine, ctx.app.state.storage,
                                lambda: Validator(tmp_path / "none")))  # fmt: skip
    onb = ctx.onboarding()
    ctx.upload(onb, "SYNTHETIC_a.csv", render(LAYOUT, _invoices(1)))
    job = ctx.convert(ctx.mapping(onb, _spec(_invoices(1)))["id"])
    assert job["status"] == "failed"
    assert "validation artefacts" in job["error"]


def test_spec_changed_after_queueing_fails_and_duplicate_is_refused(ctx: Ctx) -> None:
    invs = _invoices(1)
    onb = ctx.onboarding()
    ctx.upload(onb, "SYNTHETIC_a.csv", render(LAYOUT, invs))
    m = ctx.mapping(onb, _spec(invs))
    url = f"/api/v1/mappings/{m['id']}:convert"
    assert ctx.client.post(url, headers=ctx.builder).status_code == 202
    assert ctx.client.post(url, headers=ctx.builder).status_code == 409
    spec = _spec(invs, buyer_endpoint=True)
    res = ctx.client.patch(f"/api/v1/mappings/{m['id']}", json={"spec": spec},
                           headers={**ctx.builder, "if-match": '"1"'})  # fmt: skip
    assert res.status_code == 200, res.text
    ctx.work()
    runs = ctx.client.get(f"/api/v1/jobs/{ctx.last_job(m['id'])}", headers=ctx.builder).json()
    assert runs["status"] == "failed"
    assert "mapping changed" in runs["error"]


def test_mapping_validation_locking_and_roles(ctx: Ctx) -> None:
    onb = ctx.onboarding()
    bad: dict[str, Any] = {"spec": {"source": {}, "terms": []}}
    res = ctx.client.post(f"/api/v1/onboardings/{onb}/mappings", json=bad, headers=ctx.builder)
    assert res.status_code == 422
    m = ctx.mapping(onb, _spec(_invoices(1)))
    body = {"spec": _spec(_invoices(1), True)}
    stale = ctx.client.patch(
        f"/api/v1/mappings/{m['id']}", json=body, headers={**ctx.builder, "if-match": '"7"'}
    )
    assert stale.status_code == 409
    viewer = ctx.headers(Role.VIEWER, ())
    assert ctx.client.post(f"/api/v1/mappings/{m['id']}:convert", headers=viewer).status_code == 403
    assert ctx.client.get(f"/api/v1/mappings/{m['id']}", headers=viewer).status_code == 200
    listed = ctx.client.get(f"/api/v1/onboardings/{onb}/mappings", headers=viewer).json()
    assert [x["id"] for x in listed] == [m["id"]]
    assert ctx.client.get("/api/v1/jobs/nope", headers=viewer).status_code == 404


def _schema_url(engine: Engine) -> str:
    with engine.connect() as conn:
        schema = conn.execute(text("select current_schema()")).scalar_one()
    base = os.environ["DATABASE_URL"]
    sep = "&" if "?" in base else "?"
    return f"{base}{sep}options={quote(f'-csearch_path={schema}')}"


def test_real_queue_and_worker(ctx: Ctx) -> None:
    """Defer into the Postgres queue and let a real procrastinate worker run the job."""
    url = _schema_url(ctx.engine)
    ctx.app.state.defer_conversion = lambda run_id: jobs.defer_conversion(url, run_id)
    invs = _invoices(2)
    onb = ctx.onboarding()
    ctx.upload(onb, "SYNTHETIC_a.csv", render(LAYOUT, invs))
    m = ctx.mapping(onb, _spec(invs))
    res = ctx.client.post(f"/api/v1/mappings/{m['id']}:convert", headers=ctx.builder)
    assert res.status_code == 202
    with ctx.engine.connect() as conn:
        row = conn.execute(
            text("select task_name, args, queue_name, status from procrastinate_jobs")
        ).one()
    assert row.task_name == "onboarding.convert"
    assert row.args == {"run_id": res.json()["job_id"]}
    assert row.queue_name == jobs.CONVERSIONS
    worker = jobs.app.with_connector(PsycopgConnector(conninfo=jobs.conninfo(url)))
    worker.run_worker(wait=False, install_signal_handlers=False, listen_notify=False,
                      queues=[jobs.CONVERSIONS])  # fmt: skip
    job = ctx.client.get(res.json()["status_url"], headers=ctx.builder).json()
    assert job["done"] is True
    assert job["summary"]["invoices"] == 2
    with ctx.engine.connect() as conn:
        status = conn.execute(text("select status from procrastinate_jobs")).scalar_one()
    assert status == "succeeded"
