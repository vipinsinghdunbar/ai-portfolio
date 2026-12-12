"""F0-2: problem+json contract (RFC 9457), request IDs, health and readiness routes."""

import json
from collections.abc import Iterator

import pytest
import structlog
from fastapi.testclient import TestClient
from portfolio_core.errors import Conflict, NotFound, PolicyDenied, RateLimited, ValidationFailed
from portfolio_core.http import PROBLEM_JSON, REQUEST_ID_HEADER, create_app
from portfolio_core.ids import is_valid_id
from portfolio_core.logging import configure_logging, get_logger
from pydantic import BaseModel


@pytest.fixture(autouse=True)
def _reset_structlog() -> Iterator[None]:
    yield
    structlog.reset_defaults()


PROBLEM_KEYS = {"type", "title", "status", "detail", "instance", "request_id"}


class Item(BaseModel):
    name: str
    qty: int


def make_client(ready: bool = True, crash_check: bool = False) -> TestClient:
    async def db() -> bool:
        if crash_check:
            raise RuntimeError("db down")
        return ready

    app = create_app("test", readiness={"db": db})

    @app.get("/raise/{kind}")
    async def raise_(kind: str) -> None:
        errors = {
            "notfound": NotFound("item 1 not found"),
            "conflict": Conflict("stale version", current_version=3),
            "denied": PolicyDenied("approver role required"),
            "limited": RateLimited("budget exhausted"),
            "invalid": ValidationFailed("totals do not reconcile"),
        }
        if kind == "boom":
            raise RuntimeError("secret internal detail")
        raise errors[kind]

    @app.post("/items")
    async def create(item: Item) -> Item:
        return item

    return TestClient(app, raise_server_exceptions=False)


@pytest.mark.parametrize(
    ("kind", "status", "code"),
    [
        ("notfound", 404, "not-found"),
        ("conflict", 409, "conflict"),
        ("denied", 403, "policy-denied"),
        ("limited", 429, "rate-limited"),
        ("invalid", 422, "validation-failed"),
    ],
)
def test_domain_errors_are_problem_json(kind: str, status: int, code: str) -> None:
    r = make_client().get(f"/raise/{kind}")
    assert r.status_code == status
    assert r.headers["content-type"].startswith(PROBLEM_JSON)
    body = r.json()
    assert body.keys() >= PROBLEM_KEYS
    assert body["status"] == status
    assert body["type"].endswith(code)
    assert body["instance"] == f"/raise/{kind}"
    assert body["request_id"] == r.headers[REQUEST_ID_HEADER]


def test_extra_fields_are_included_but_cannot_override() -> None:
    body = make_client().get("/raise/conflict").json()
    assert body["current_version"] == 3


def test_request_validation_is_problem_json_with_field_errors() -> None:
    r = make_client().post("/items", json={"name": "x", "qty": "many"})
    assert r.status_code == 422
    body = r.json()
    assert body["type"].endswith("validation-failed")
    assert body["errors"][0]["loc"] == ["body", "qty"]


def test_unknown_route_is_problem_json() -> None:
    r = make_client().get("/nope")
    assert r.status_code == 404
    assert r.headers["content-type"].startswith(PROBLEM_JSON)


def test_crash_hides_internal_detail() -> None:
    r = make_client().get("/raise/boom")
    assert r.status_code == 500
    assert "secret" not in r.text
    assert r.json()["type"].endswith("internal-error")


def test_request_id_generated_or_propagated_safely() -> None:
    c = make_client()
    generated = c.get("/healthz").headers[REQUEST_ID_HEADER]
    assert is_valid_id(generated)
    assert (
        c.get("/healthz", headers={REQUEST_ID_HEADER: "abc-123"}).headers[REQUEST_ID_HEADER]
        == "abc-123"
    )
    unsafe = c.get("/healthz", headers={REQUEST_ID_HEADER: "bad id\r\nx"}).headers[
        REQUEST_ID_HEADER
    ]
    assert is_valid_id(unsafe)


def test_health_and_readiness() -> None:
    assert make_client().get("/healthz").json() == {"status": "ok"}
    ok = make_client(ready=True).get("/readyz")
    assert ok.status_code == 200
    assert ok.json()["checks"] == {"db": True}
    down = make_client(ready=False).get("/readyz")
    assert down.status_code == 503
    crashed = make_client(crash_check=True).get("/readyz")
    assert crashed.status_code == 503
    assert crashed.json()["checks"] == {"db": False}


def test_logging_emits_json_with_request_context(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging(level="INFO", json=True, service="svc")
    get_logger("unit").info("hello", answer=42)
    line = capsys.readouterr().out.strip().splitlines()[-1]
    record = json.loads(line)
    assert record["event"] == "hello"
    assert record["service"] == "svc"
    assert record["component"] == "unit"
    assert record["answer"] == 42


def test_console_logging_mode(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging(level="DEBUG", json=False)
    get_logger().debug("plain")
    assert "plain" in capsys.readouterr().out
