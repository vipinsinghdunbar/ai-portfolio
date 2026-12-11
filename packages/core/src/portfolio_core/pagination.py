"""Limit/cursor pagination shared by list endpoints."""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import BaseModel, Field

MAX_LIMIT = 200


class PageParams(BaseModel):
    """Query parameters for a list endpoint. ``cursor`` is the last ID of the previous page."""

    limit: int = Field(default=50, ge=1, le=MAX_LIMIT)
    cursor: str | None = None


class Page[T](BaseModel):
    """One page of results with the cursor for the next page (``None`` at the end)."""

    items: list[T]
    next_cursor: str | None = None


def paginate[T](rows: Sequence[T], params: PageParams, key: str = "id") -> Page[T]:
    """Build a page from ``rows`` fetched with ``limit + 1`` and ordered by ``key``.

    The extra row only signals that another page exists; it is not returned.
    """
    has_more = len(rows) > params.limit
    items = list(rows[: params.limit])
    next_cursor = None
    if has_more and items:
        last = items[-1]
        next_cursor = str(last[key] if isinstance(last, dict) else getattr(last, key))
    return Page[T](items=items, next_cursor=next_cursor)
