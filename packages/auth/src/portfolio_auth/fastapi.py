"""FastAPI integration: resolve the caller, enforce roles and scopes, guard replay mode."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from fastapi import Depends, Request
from portfolio_core.errors import DomainError, PolicyDenied
from portfolio_core.http import problem
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from portfolio_auth.assignments import RoleStore
from portfolio_auth.roles import ANONYMOUS_DEMO, Principal, Role
from portfolio_auth.tokens import TokenService

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
SESSION_USER_KEY = "user"


class Unauthenticated(DomainError):  # noqa: N818
    """No valid credentials."""

    status = 401
    code = "unauthenticated"
    title = "Authentication required"


class AuthContext:
    """Holds what the dependencies need. Store one on ``app.state.auth``."""

    def __init__(self, tokens: TokenService, roles: RoleStore, *, allow_anonymous_demo: bool):
        self.tokens, self.roles, self.allow_anonymous_demo = tokens, roles, allow_anonymous_demo


def _context(request: Request) -> AuthContext:
    ctx = getattr(request.app.state, "auth", None)
    if not isinstance(ctx, AuthContext):
        raise RuntimeError("app.state.auth is not configured")
    return ctx


def resolve_principal(request: Request) -> Principal | None:
    """Bearer token first, then the session user, then the anonymous demo viewer (if allowed)."""
    ctx = _context(request)
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        return ctx.tokens.verify(header[7:].strip())  # a bad token never falls back
    session = request.scope.get("session") or {}
    user = session.get(SESSION_USER_KEY)
    if user:
        return Principal(subject=user, kind="user", roles=ctx.roles.roles_for(user))
    return ANONYMOUS_DEMO if ctx.allow_anonymous_demo else None


def current_principal(request: Request) -> Principal:
    """Dependency: the authenticated (or demo) principal, else 401."""
    principal = resolve_principal(request)
    if principal is None:
        raise Unauthenticated("sign in or send a valid API token")
    return principal


def require_role(
    product: str, minimum: Role, scope: str | None = None
) -> Callable[[Principal], Awaitable[Principal]]:
    """Dependency factory: caller needs ``minimum`` role on ``product``.

    API tokens additionally need ``scope`` when one is given.
    """

    async def dependency(principal: Principal = Depends(current_principal)) -> Principal:  # noqa: B008
        if not principal.has_role(product, minimum):
            raise PolicyDenied(f"{minimum.name.lower()} role on {product} required")
        if principal.kind == "token" and scope and scope not in principal.scopes:
            raise PolicyDenied(f"token lacks scope {scope!r}")
        return principal

    return dependency


class ReplayModeMiddleware(BaseHTTPMiddleware):
    """In replay mode: block live-LLM routes for everyone and writes for anonymous visitors."""

    def __init__(self, app: object, *, enabled: bool, live_llm_prefixes: tuple[str, ...]) -> None:
        super().__init__(app)  # type: ignore[arg-type]
        self.enabled, self.prefixes = enabled, live_llm_prefixes

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if self.enabled:
            path = request.url.path
            if any(path.startswith(p) for p in self.prefixes):
                return problem(
                    request,
                    403,
                    "Forbidden",
                    "live LLM calls are disabled in replay mode",
                    "replay-mode",
                )
            if request.method not in SAFE_METHODS:
                principal = resolve_principal(request)
                if principal is None or principal.kind == "anonymous":
                    return problem(
                        request, 403, "Forbidden", "the public demo is read-only", "replay-mode"
                    )
        return await call_next(request)
