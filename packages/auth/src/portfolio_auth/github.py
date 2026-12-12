"""GitHub sign-in (OAuth via Authlib), restricted to an allow-list of logins."""

from __future__ import annotations

from typing import Any

from authlib.integrations.starlette_client import (  # type: ignore[import-untyped]
    OAuth,
    OAuthError,
)
from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from portfolio_core.errors import PolicyDenied
from portfolio_core.logging import get_logger

from portfolio_auth.fastapi import SESSION_USER_KEY


def github_oauth(client_id: str, client_secret: str) -> OAuth:
    """Register the GitHub OAuth client (read:user scope only)."""
    oauth = OAuth()
    oauth.register(
        name="github",
        client_id=client_id,
        client_secret=client_secret,
        access_token_url="https://github.com/login/oauth/access_token",  # noqa: S106
        authorize_url="https://github.com/login/oauth/authorize",
        api_base_url="https://api.github.com/",
        client_kwargs={"scope": "read:user"},
    )
    return oauth


def auth_router(oauth: OAuth, allowed_logins: frozenset[str], after_login: str = "/") -> APIRouter:
    """``/auth/login``, ``/auth/callback`` and ``/auth/logout``. Unknown logins are refused."""
    router = APIRouter(prefix="/auth", tags=["auth"])
    client: Any = oauth.create_client("github")

    @router.get("/login", summary="Start GitHub sign-in")
    async def login(request: Request) -> Any:
        return await client.authorize_redirect(request, str(request.url_for("auth_callback")))

    @router.get("/callback", name="auth_callback", summary="GitHub sign-in callback")
    async def callback(request: Request) -> RedirectResponse:
        try:
            token = await client.authorize_access_token(request)
        except OAuthError as exc:
            raise PolicyDenied(f"sign-in failed: {exc.error}") from exc
        profile = (await client.get("user", token=token)).json()
        login_name = str(profile.get("login", "")).lower()
        if login_name not in allowed_logins:
            get_logger("auth").warning("login_refused", login=login_name)
            raise PolicyDenied("this GitHub account is not allowed to sign in")
        request.session.clear()
        request.session[SESSION_USER_KEY] = login_name
        get_logger("auth").info("login", login=login_name)
        return RedirectResponse(after_login, status_code=303)

    @router.post("/logout", summary="Sign out")
    async def logout(request: Request) -> dict[str, str]:
        request.session.clear()
        return {"status": "signed_out"}

    return router


def parse_allowed_logins(value: str) -> frozenset[str]:
    """Parse ``ALLOWED_GITHUB_LOGINS`` (comma-separated, case-insensitive)."""
    return frozenset(x.strip().lower() for x in value.split(",") if x.strip())
