"""Principal resolution, role/scope enforcement and the replay-mode guard over HTTP (F0-3)."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi import Depends, FastAPI, Request
from fastapi.testclient import TestClient
from portfolio_auth import (
    AuthContext,
    InMemoryTokenStore,
    Principal,
    ReplayModeMiddleware,
    Role,
    StaticRoleStore,
    TokenService,
    require_role,
)
from portfolio_auth.fastapi import SESSION_USER_KEY
from portfolio_core.http import create_app
from starlette.middleware.sessions import SessionMiddleware

SECRET = "test-only-session-key"  # noqa: S105


def build(*, anonymous: bool = False, replay: bool = False) -> tuple[FastAPI, TokenService]:
    tokens = TokenService(InMemoryTokenStore())
    app = create_app("t")
    app.state.auth = AuthContext(
        tokens,
        StaticRoleStore.from_spec("vipin:*:admin,alice:gate:builder"),
        allow_anonymous_demo=anonymous,
    )

    @app.get("/view")
    async def view(p: Principal = Depends(require_role("gate", Role.VIEWER))) -> dict[str, Any]:  # noqa: B008
        return {"subject": p.subject, "kind": p.kind}

    @app.post("/approve")
    async def approve(
        p: Principal = Depends(require_role("gate", Role.APPROVER)),  # noqa: B008
    ) -> dict[str, str]:
        return {"subject": p.subject}

    @app.post("/check")
    async def check(
        p: Principal = Depends(require_role("gate", Role.BUILDER, scope="gate:check")),  # noqa: B008
    ) -> dict[str, str]:
        return {"subject": p.subject}

    @app.post("/llm/ask")
    async def ask() -> dict[str, str]:
        return {"ok": "live"}

    @app.post("/test-login/{user}")
    async def test_login(user: str, request: Request) -> dict[str, str]:
        request.session[SESSION_USER_KEY] = user
        return {"ok": user}

    app.add_middleware(ReplayModeMiddleware, enabled=replay, live_llm_prefixes=("/llm/",))
    app.add_middleware(SessionMiddleware, secret_key=SECRET)
    return app, tokens


def test_no_credentials_is_401_problem() -> None:
    app, _ = build()
    r = TestClient(app).get("/view")
    assert r.status_code == 401
    assert r.headers["content-type"].startswith("application/problem+json")


def test_anonymous_demo_can_view_but_not_approve() -> None:
    app, _ = build(anonymous=True)
    c = TestClient(app)
    assert c.get("/view").json() == {"subject": "anonymous", "kind": "anonymous"}
    assert c.post("/approve").status_code == 403


def test_session_user_roles() -> None:
    app, _ = build()
    c = TestClient(app)
    c.post("/test-login/alice")
    assert c.get("/view").json()["kind"] == "user"
    assert c.post("/approve").status_code == 403  # builder < approver
    c.post("/test-login/vipin")
    assert c.post("/approve").json() == {"subject": "vipin"}


def test_signed_in_user_without_roles_is_forbidden() -> None:
    app, _ = build()
    c = TestClient(app)
    c.post("/test-login/stranger")
    assert c.get("/view").status_code == 403


def test_token_scope_enforced() -> None:
    app, tokens = build()
    with_scope, _ = tokens.create("ci", "a", {"gate": Role.BUILDER}, ["gate:check"])
    without, _ = tokens.create("ci", "b", {"gate": Role.BUILDER}, ["eval:run"])
    c = TestClient(app)
    assert c.post("/check", headers={"Authorization": f"Bearer {with_scope}"}).status_code == 200
    r = c.post("/check", headers={"Authorization": f"Bearer {without}"})
    assert r.status_code == 403
    assert "scope" in r.json()["detail"]


def test_bad_token_never_falls_back_to_session_or_demo() -> None:
    app, _ = build(anonymous=True)
    c = TestClient(app)
    c.post("/test-login/vipin")
    assert c.get("/view", headers={"Authorization": "Bearer pft_bad"}).status_code == 401


def test_missing_auth_context_fails_loudly() -> None:
    app = FastAPI()

    @app.get("/x")
    async def x(p: Principal = Depends(require_role("gate", Role.VIEWER))) -> str:  # noqa: B008
        return p.subject

    with pytest.raises(RuntimeError, match=r"app\.state\.auth"):
        TestClient(app).get("/x")


@pytest.mark.parametrize("replay", [True, False])
def test_replay_mode_blocks_live_llm(replay: bool) -> None:
    app, _ = build(replay=replay)
    c = TestClient(app)
    r = c.post("/llm/ask")
    if replay:
        assert r.status_code == 403
        assert r.json()["type"].endswith("replay-mode")
    else:
        assert r.status_code == 200


def test_replay_mode_makes_demo_read_only() -> None:
    app, tokens = build(anonymous=True, replay=True)
    c = TestClient(app)
    assert c.get("/view").status_code == 200
    r = c.post("/check")
    assert r.status_code == 403
    assert "read-only" in r.json()["detail"]
    plain, _ = tokens.create("ci", "a", {"gate": Role.BUILDER}, ["gate:check"])
    assert c.post("/check", headers={"Authorization": f"Bearer {plain}"}).status_code == 200
