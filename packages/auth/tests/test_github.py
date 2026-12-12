"""GitHub callback: allow-list, session handling, OAuth failures (F0-3). The client is faked."""

from __future__ import annotations

from typing import Any

from authlib.integrations.starlette_client import OAuthError  # type: ignore[import-untyped]
from fastapi import Request
from fastapi.responses import RedirectResponse
from fastapi.testclient import TestClient
from portfolio_auth.fastapi import SESSION_USER_KEY
from portfolio_auth.github import auth_router, github_oauth, parse_allowed_logins
from portfolio_core.http import create_app
from starlette.middleware.sessions import SessionMiddleware


class _Resp:
    def __init__(self, data: dict[str, Any]) -> None:
        self._data = data

    def json(self) -> dict[str, Any]:
        return self._data


class FakeClient:
    def __init__(self, login: str | None = None, fail: bool = False) -> None:
        self.login, self.fail = login, fail

    async def authorize_redirect(self, request: Request, redirect_uri: str) -> RedirectResponse:
        return RedirectResponse(f"https://github.example/authorize?cb={redirect_uri}")

    async def authorize_access_token(self, request: Request) -> dict[str, str]:
        if self.fail:
            raise OAuthError(error="access_denied")
        return {"access_token": "t"}

    async def get(self, path: str, token: dict[str, str]) -> _Resp:
        return _Resp({"login": self.login})


class FakeOAuth:
    def __init__(self, client: FakeClient) -> None:
        self.client = client

    def create_client(self, name: str) -> FakeClient:
        return self.client


def make(client: FakeClient) -> TestClient:
    app = create_app("t")
    app.include_router(auth_router(FakeOAuth(client), frozenset({"vipinsinghdunbar"})))

    @app.get("/whoami")
    async def whoami(request: Request) -> dict[str, Any]:
        return {"user": request.session.get(SESSION_USER_KEY)}

    app.add_middleware(SessionMiddleware, secret_key="test-only")  # noqa: S106
    return TestClient(app, follow_redirects=False)


def test_login_redirects_to_github() -> None:
    r = make(FakeClient()).get("/auth/login")
    assert r.status_code == 307
    assert "/auth/callback" in r.headers["location"]


def test_allowed_login_sets_session_case_insensitively() -> None:
    c = make(FakeClient(login="VipinSinghDunbar"))
    r = c.get("/auth/callback")
    assert r.status_code == 303
    assert c.get("/whoami").json() == {"user": "vipinsinghdunbar"}
    assert c.post("/auth/logout").json() == {"status": "signed_out"}
    assert c.get("/whoami").json() == {"user": None}


def test_unknown_login_refused_and_no_session() -> None:
    c = make(FakeClient(login="mallory"))
    r = c.get("/auth/callback")
    assert r.status_code == 403
    assert c.get("/whoami").json() == {"user": None}


def test_oauth_error_is_403() -> None:
    r = make(FakeClient(fail=True)).get("/auth/callback")
    assert r.status_code == 403
    assert "access_denied" in r.json()["detail"]


def test_parse_allowed_logins() -> None:
    assert parse_allowed_logins(" A, b ,,") == frozenset({"a", "b"})


def test_github_oauth_registers_client() -> None:
    oauth = github_oauth("id", "secret")
    assert oauth.create_client("github") is not None
