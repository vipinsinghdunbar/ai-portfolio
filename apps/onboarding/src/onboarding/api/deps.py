"""Shared request dependencies."""

from __future__ import annotations

from collections.abc import Iterator

from fastapi import Request
from portfolio_audit import ActorType
from portfolio_auth import Principal
from sqlalchemy import Connection, Engine

from onboarding.service.onboardings import Actor


def connection(request: Request) -> Iterator[Connection]:
    """One transaction per request: committed on success, rolled back on any error."""
    engine: Engine = request.app.state.engine
    with engine.begin() as conn:
        yield conn


def actor_of(principal: Principal, request: Request) -> Actor:
    """The audit actor for a request."""
    return Actor(
        id=principal.subject,
        type=ActorType.USER if principal.kind == "user" else ActorType.SERVICE,
        request_id=getattr(request.state, "request_id", None),
    )
