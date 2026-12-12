"""Onboarding projects (P1-E1): create, list, read, update, archive, restore.

Every change writes an audit event in the same transaction. Updates use optimistic locking on
``row_version``: a stale version is a conflict, never a silent overwrite.
"""

from __future__ import annotations

from datetime import datetime
from functools import lru_cache
from typing import Any, Literal

from portfolio_audit import ActorType, AuditEvent, record
from portfolio_core.errors import Conflict, NotFound
from portfolio_core.ids import new_id
from portfolio_core.pagination import Page, PageParams, paginate
from portfolio_core.timeutil import utcnow
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import Connection, insert, select, update

from onboarding.domain.bt_catalogue import load_codelist
from onboarding.repository.schema import audit_event, onboarding

PRODUCT = "onboarding"

DocType = Literal["invoice", "credit_note"]
OnboardingStatus = Literal["draft", "in_review", "approved", "archived"]
EDITABLE = ("partner_name", "country", "doc_types", "notes")


@lru_cache
def _countries() -> frozenset[str]:
    return frozenset(load_codelist("ISO3166").codes)


def _country(value: str) -> str:
    code = value.strip().upper()
    if code not in _countries():
        raise ValueError(f"{value!r} is not an ISO 3166-1 alpha-2 country code")
    return code


def _doc_types(value: list[DocType]) -> list[DocType]:
    if len(set(value)) != len(value):
        raise ValueError("document types must not repeat")
    return value


class OnboardingIn(BaseModel):
    """Create request (AC1: required fields validated, ISO 3166-1 alpha-2 country)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    partner_name: str = Field(min_length=1, max_length=200)
    country: str
    doc_types: list[DocType] = Field(min_length=1)
    notes: str | None = Field(default=None, max_length=4000)

    @field_validator("country")
    @classmethod
    def _v_country(cls, v: str) -> str:
        return _country(v)

    @field_validator("doc_types")
    @classmethod
    def _v_docs(cls, v: list[DocType]) -> list[DocType]:
        return _doc_types(v)


class OnboardingPatch(BaseModel):
    """Partial update; omitted fields stay as they are."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    partner_name: str | None = Field(default=None, min_length=1, max_length=200)
    country: str | None = None
    doc_types: list[DocType] | None = Field(default=None, min_length=1)
    notes: str | None = Field(default=None, max_length=4000)

    @field_validator("country")
    @classmethod
    def _v_country(cls, v: str | None) -> str | None:
        return None if v is None else _country(v)

    @field_validator("doc_types")
    @classmethod
    def _v_docs(cls, v: list[DocType] | None) -> list[DocType] | None:
        return None if v is None else _doc_types(v)


class Onboarding(BaseModel):
    """An onboarding as returned by the API."""

    id: str
    partner_name: str
    country: str
    doc_types: list[DocType]
    status: OnboardingStatus
    owner_id: str
    notes: str | None
    created_at: datetime
    updated_at: datetime
    row_version: int


class Actor(BaseModel):
    """Who is acting, for audit."""

    id: str
    type: ActorType = ActorType.USER
    request_id: str | None = None


_COLUMNS = [onboarding.c[name] for name in Onboarding.model_fields]


def audit(
    conn: Connection,
    actor: Actor,
    action: str,
    entity_id: str,
    entity_type: str = "onboarding",
    **kw: Any,
) -> None:
    """Write one audit event for this product in the caller's transaction."""
    record(
        conn,
        audit_event,
        AuditEvent(
            actor_id=actor.id,
            actor_type=actor.type,
            product=PRODUCT,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            request_id=actor.request_id,
            **kw,
        ),
    )


def get(conn: Connection, onboarding_id: str) -> Onboarding:
    """One onboarding, archived ones included."""
    row = conn.execute(select(*_COLUMNS).where(onboarding.c.id == onboarding_id)).mappings().first()
    if row is None:
        raise NotFound(f"no onboarding {onboarding_id!r}")
    return Onboarding.model_validate(dict(row))


def create(conn: Connection, body: OnboardingIn, actor: Actor) -> Onboarding:
    """AC2: creator, timestamp and status ``draft`` recorded; audit ``onboarding.created``."""
    now = utcnow()
    oid = new_id()
    values = body.model_dump()
    conn.execute(
        insert(onboarding).values(
            id=oid, status="draft", owner_id=actor.id, created_at=now, updated_at=now, **values
        )
    )
    audit(conn, actor, "onboarding.created", oid, after={**values, "status": "draft"})
    return get(conn, oid)


def _like(term: str) -> str:
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def list_onboardings(
    conn: Connection,
    params: PageParams,
    *,
    status: OnboardingStatus | None = None,
    q: str | None = None,
) -> Page[Onboarding]:
    """AC3 and E1-S2: newest first; archived hidden unless ``status='archived'`` is asked for;
    ``q`` searches the partner name (case-insensitive, wildcards taken literally)."""
    stmt = select(*_COLUMNS)
    if status is None:
        stmt = stmt.where(onboarding.c.status != "archived")
    else:
        stmt = stmt.where(onboarding.c.status == status)
    if q and q.strip():
        stmt = stmt.where(onboarding.c.partner_name.ilike(_like(q.strip()), escape="\\"))
    if params.cursor:
        stmt = stmt.where(onboarding.c.id < params.cursor)
    stmt = stmt.order_by(onboarding.c.id.desc()).limit(params.limit + 1)
    rows = [Onboarding.model_validate(dict(r)) for r in conn.execute(stmt).mappings()]
    return paginate(rows, params)


def _apply(
    conn: Connection,
    onboarding_id: str,
    expected_version: int | None,
    values: dict[str, Any],
) -> Onboarding:
    """Update with optimistic locking; ``expected_version=None`` skips the version check."""
    stmt = update(onboarding).where(onboarding.c.id == onboarding_id)
    if expected_version is not None:
        stmt = stmt.where(onboarding.c.row_version == expected_version)
    stmt = stmt.values(**values, updated_at=utcnow(), row_version=onboarding.c.row_version + 1)
    if conn.execute(stmt).rowcount == 0:
        current = get(conn, onboarding_id)  # raises NotFound
        raise Conflict(
            f"onboarding changed since version {expected_version} "
            f"(now {current.row_version}); reload and try again"
        )
    return get(conn, onboarding_id)


def update_onboarding(
    conn: Connection,
    onboarding_id: str,
    patch: OnboardingPatch,
    expected_version: int,
    actor: Actor,
) -> Onboarding:
    """Change editable fields. Archived onboardings must be restored first."""
    before = get(conn, onboarding_id)
    if before.status == "archived":
        raise Conflict("restore the onboarding before editing it")
    changes = patch.model_dump(exclude_unset=True, exclude_none=True)
    old = before.model_dump()
    changed = {k: v for k, v in changes.items() if old[k] != v}
    if not changed:
        if before.row_version != expected_version:
            raise Conflict(f"onboarding is at version {before.row_version}, not {expected_version}")
        return before
    after = _apply(conn, onboarding_id, expected_version, changed)
    audit(
        conn,
        actor,
        "onboarding.updated",
        onboarding_id,
        before={k: old[k] for k in changed},
        after=changed,
    )
    return after


def archive(conn: Connection, onboarding_id: str, actor: Actor, reason: str | None) -> Onboarding:
    """Hide from default lists; remembers the status for a later restore."""
    before = get(conn, onboarding_id)
    if before.status == "archived":
        return before
    after = _apply(
        conn, onboarding_id, None, {"status": "archived", "previous_status": before.status}
    )
    audit(
        conn,
        actor,
        "onboarding.archived",
        onboarding_id,
        before={"status": before.status},
        after={"status": "archived"},
        reason=reason,
    )
    return after


def restore(conn: Connection, onboarding_id: str, actor: Actor) -> Onboarding:
    """Admin only (enforced by the API): return to the status held before archiving."""
    before = get(conn, onboarding_id)
    if before.status != "archived":
        raise Conflict("only archived onboardings can be restored")
    prev = (
        conn.execute(
            select(onboarding.c.previous_status).where(onboarding.c.id == onboarding_id)
        ).scalar_one()
        or "draft"
    )
    after = _apply(conn, onboarding_id, None, {"status": prev, "previous_status": None})
    audit(
        conn,
        actor,
        "onboarding.restored",
        onboarding_id,
        before={"status": "archived"},
        after={"status": prev},
    )
    return after
