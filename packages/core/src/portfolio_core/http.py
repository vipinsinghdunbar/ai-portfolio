"""FastAPI integration: request IDs, RFC 9457 problem+json errors and health routes."""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from portfolio_core.errors import DomainError
from portfolio_core.ids import new_id
from portfolio_core.logging import get_logger

PROBLEM_JSON = "application/problem+json"
PROBLEM_BASE = "https://errors.portfolio.local/"
REQUEST_ID_HEADER = "X-Request-ID"
_SAFE_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")

ReadinessCheck = Callable[[], Awaitable[bool]]
log = get_logger("http")


class RequestIdMiddleware(BaseHTTPMiddleware):
    """Accept a safe incoming ``X-Request-ID`` or create one; bind it to logs and echo it."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        incoming = request.headers.get(REQUEST_ID_HEADER, "")
        request_id = incoming if _SAFE_REQUEST_ID.match(incoming) else new_id()
        request.state.request_id = request_id
        structlog.contextvars.bind_contextvars(request_id=request_id)
        try:
            response = await call_next(request)
        finally:
            structlog.contextvars.unbind_contextvars("request_id")
        response.headers[REQUEST_ID_HEADER] = request_id
        return response


def problem(
    request: Request,
    status: int,
    title: str,
    detail: str,
    code: str,
    extra: dict[str, Any] | None = None,
) -> JSONResponse:
    """Build an RFC 9457 problem+json response carrying the request ID."""
    body: dict[str, Any] = {
        "type": f"{PROBLEM_BASE}{code}",
        "title": title,
        "status": status,
        "detail": detail,
        "instance": request.url.path,
        "request_id": getattr(request.state, "request_id", None),
    }
    if extra:
        body.update({k: v for k, v in extra.items() if k not in body})
    return JSONResponse(body, status_code=status, media_type=PROBLEM_JSON)


def install_error_handlers(app: FastAPI) -> None:
    """Map domain errors, HTTP errors, validation errors and crashes to problem+json."""

    async def domain(request: Request, exc: Exception) -> Response:
        assert isinstance(exc, DomainError)
        return problem(request, exc.status, exc.title, exc.detail, exc.code, exc.extra)

    async def http(request: Request, exc: Exception) -> Response:
        assert isinstance(exc, StarletteHTTPException)
        return problem(request, exc.status_code, "HTTP error", str(exc.detail), "http-error")

    async def validation(request: Request, exc: Exception) -> Response:
        assert isinstance(exc, RequestValidationError)
        errors = [
            {"loc": list(e.get("loc", ())), "msg": e.get("msg", ""), "type": e.get("type", "")}
            for e in exc.errors()
        ]
        return problem(
            request,
            422,
            "Validation failed",
            "Request is invalid",
            "validation-failed",
            {"errors": errors},
        )

    async def crash(request: Request, exc: Exception) -> Response:
        log.exception("unhandled_error", path=request.url.path)
        return problem(
            request, 500, "Internal error", "An unexpected error occurred", "internal-error"
        )

    app.add_exception_handler(DomainError, domain)
    app.add_exception_handler(StarletteHTTPException, http)
    app.add_exception_handler(RequestValidationError, validation)
    app.add_exception_handler(Exception, crash)


def health_router(checks: dict[str, ReadinessCheck] | None = None) -> APIRouter:
    """Return ``/healthz`` (process alive) and ``/readyz`` (all dependency checks pass)."""
    router = APIRouter(tags=["health"])
    named = checks or {}

    @router.get("/healthz", summary="Process liveness")
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @router.get("/readyz", summary="Dependency readiness")
    async def readyz() -> JSONResponse:
        results: dict[str, bool] = {}
        for name, check in named.items():
            try:
                results[name] = await check()
            except Exception:  # a failing check means not ready, never a crash
                results[name] = False
        ready = all(results.values())
        return JSONResponse(
            {"status": "ok" if ready else "unavailable", "checks": results},
            status_code=200 if ready else 503,
        )

    return router


def create_app(
    title: str,
    readiness: dict[str, ReadinessCheck] | None = None,
    **kwargs: Any,
) -> FastAPI:
    """Create a FastAPI app with request IDs, problem+json errors and health routes."""
    app = FastAPI(title=title, **kwargs)
    app.add_middleware(RequestIdMiddleware)
    install_error_handlers(app)
    app.include_router(health_router(readiness))
    return app
