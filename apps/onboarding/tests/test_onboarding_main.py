"""The container entry point serves liveness and readiness (F0-9)."""

from fastapi.testclient import TestClient
from onboarding.main import app


def test_health_endpoints() -> None:
    client = TestClient(app)
    assert client.get("/healthz").json() == {"status": "ok"}
    assert client.get("/readyz").status_code == 200
