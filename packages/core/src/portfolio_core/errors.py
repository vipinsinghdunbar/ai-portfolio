"""Domain error types. HTTP mapping lives in :mod:`portfolio_core.http`."""

from __future__ import annotations

from typing import Any, ClassVar


class DomainError(Exception):
    """Base class for expected, user-facing errors.

    ``status`` is the HTTP status used when the error reaches an API boundary; ``code`` is a
    stable machine-readable slug that becomes part of the problem ``type`` URI.
    """

    status: ClassVar[int] = 400
    code: ClassVar[str] = "domain-error"
    title: ClassVar[str] = "Request could not be processed"

    def __init__(self, detail: str, **extra: Any) -> None:
        super().__init__(detail)
        self.detail = detail
        self.extra = extra


class ValidationFailed(DomainError):  # noqa: N818 - names fixed by docs/portfolio/02-shared-components.md
    """Input is well-formed but violates a business rule."""

    status = 422
    code = "validation-failed"
    title = "Validation failed"


class NotFound(DomainError):  # noqa: N818 - names fixed by docs/portfolio/02-shared-components.md
    """The requested entity does not exist or is not visible to the caller."""

    status = 404
    code = "not-found"
    title = "Not found"


class Conflict(DomainError):  # noqa: N818 - names fixed by docs/portfolio/02-shared-components.md
    """The request conflicts with the current state (for example a stale version)."""

    status = 409
    code = "conflict"
    title = "Conflict"


class PolicyDenied(DomainError):  # noqa: N818 - names fixed by docs/portfolio/02-shared-components.md
    """The caller is authenticated but a role or policy forbids the action."""

    status = 403
    code = "policy-denied"
    title = "Forbidden"


class RateLimited(DomainError):  # noqa: N818 - names fixed by docs/portfolio/02-shared-components.md
    """Too many requests, or a budget is exhausted."""

    status = 429
    code = "rate-limited"
    title = "Too many requests"
