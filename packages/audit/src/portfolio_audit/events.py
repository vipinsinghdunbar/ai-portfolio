"""Audit event model and the ``record`` helper."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any

from portfolio_core.ids import new_id
from portfolio_core.timeutil import utcnow
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Connection, Table, insert
from sqlalchemy.orm import Session


class ActorType(StrEnum):
    """Who caused the change."""

    USER = "user"
    SERVICE = "service"
    CI = "ci"


class AuditEvent(BaseModel):
    """One state change. ``before``/``after`` hold the changed fields, not secrets."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(default_factory=new_id)
    ts: datetime = Field(default_factory=utcnow)
    actor_id: str = Field(min_length=1, max_length=128)
    actor_type: ActorType
    product: str = Field(min_length=1, max_length=32)
    action: str = Field(min_length=1, max_length=64)
    entity_type: str = Field(min_length=1, max_length=64)
    entity_id: str = Field(min_length=1, max_length=64)
    before: dict[str, Any] | None = None
    after: dict[str, Any] | None = None
    reason: str | None = None
    request_id: str | None = None


def record(target: Session | Connection, table: Table, event: AuditEvent) -> AuditEvent:
    """Insert ``event`` using the caller's session or connection.

    The insert joins the caller's open transaction, so the audit row commits or rolls back
    together with the change it describes. Nothing is committed here.
    """
    target.execute(insert(table).values(**event.model_dump(mode="python")))
    return event
