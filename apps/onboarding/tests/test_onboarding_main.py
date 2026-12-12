"""The container entry point serves liveness and readiness (F0-9, P1-D3)."""

from fastapi.testclient import TestClient
from onboarding.main import app, build_app
from onboarding.repository.db import make_engine
from onboarding.settings import OnboardingSettings


def test_health_endpoint() -> None:
    assert TestClient(app).get("/healthz").json() == {"status": "ok"}


def test_readiness_fails_without_database() -> None:
    dead = make_engine("postgresql+psycopg://nobody:x@127.0.0.1:1/none?connect_timeout=1")
    client = TestClient(build_app(OnboardingSettings(), engine=dead))
    assert client.get("/readyz").status_code == 503
