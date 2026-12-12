"""Shared request dependencies."""

from __future__ import annotations

from collections.abc import Iterator

from fastapi import Request
from sqlalchemy import Connection, Engine


def connection(request: Request) -> Iterator[Connection]:
    """One transaction per request: committed on success, rolled back on any error."""
    engine: Engine = request.app.state.engine
    with engine.begin() as conn:
        yield conn
