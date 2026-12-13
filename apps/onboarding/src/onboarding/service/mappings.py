"""Mapping drafts (minimal lifecycle for P1-8): create, read and edit the spec.

The AI draft (P1-10), the workbench (P1-17) and approval with versions and signing (P1-19)
build on this table. A draft's spec is always a valid :class:`MappingSpec`; every change is
audited and uses optimistic locking on ``row_version``.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any

from portfolio_core.errors import Conflict, NotFound
from portfolio_core.ids import new_id
from portfolio_core.timeutil import utcnow
from pydantic import BaseModel
from sqlalchemy import Connection, insert, select, update

from onboarding.domain.spec import MappingSpec
from onboarding.repository.schema import mapping
from onboarding.service import onboardings
from onboarding.service.onboardings import Actor


class MappingIn(BaseModel):
    spec: MappingSpec


class Mapping(BaseModel):
    id: str
    onboarding_id: str
    status: str
    version_no: int | None
    spec: dict[str, Any]
    spec_hash: str
    parent_mapping_id: str | None
    created_by: str
    created_at: datetime
    updated_at: datetime
    row_version: int

    def parsed(self) -> MappingSpec:
        return MappingSpec.model_validate(self.spec)


_COLUMNS = [mapping.c[name] for name in Mapping.model_fields]


def spec_json(spec: MappingSpec) -> dict[str, Any]:
    """The stored form of a spec (JSON, aliases, no nulls)."""
    data: dict[str, Any] = spec.model_dump(mode="json", by_alias=True, exclude_none=True)
    return data


def spec_hash(spec: MappingSpec) -> str:
    """SHA-256 of the canonical JSON of a spec (sorted keys, no whitespace)."""
    text = json.dumps(spec_json(spec), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()


def get(conn: Connection, mapping_id: str) -> Mapping:
    row = conn.execute(select(*_COLUMNS).where(mapping.c.id == mapping_id)).mappings().first()
    if row is None:
        raise NotFound(f"no mapping {mapping_id!r}")
    return Mapping.model_validate(dict(row))


def list_for(conn: Connection, onboarding_id: str) -> list[Mapping]:
    onboardings.get(conn, onboarding_id)
    rows = conn.execute(
        select(*_COLUMNS).where(mapping.c.onboarding_id == onboarding_id).order_by(mapping.c.id)
    ).mappings()
    return [Mapping.model_validate(dict(r)) for r in rows]


def create(conn: Connection, onboarding_id: str, body: MappingIn, actor: Actor) -> Mapping:
    parent = onboardings.get(conn, onboarding_id)
    if parent.status == "archived":
        raise Conflict("restore the onboarding before adding a mapping")
    mapping_id = new_id()
    now = utcnow()
    digest = spec_hash(body.spec)
    conn.execute(
        insert(mapping).values(
            id=mapping_id,
            onboarding_id=onboarding_id,
            status="draft",
            spec=spec_json(body.spec),
            spec_hash=digest,
            created_by=actor.id,
            created_at=now,
            updated_at=now,
        )
    )
    onboardings.audit(
        conn, actor, "mapping.created", mapping_id, entity_type="mapping",
        after={"onboarding_id": onboarding_id, "spec_hash": digest},
    )  # fmt: skip
    return get(conn, mapping_id)


def update_spec(
    conn: Connection, mapping_id: str, body: MappingIn, expected_version: int, actor: Actor
) -> Mapping:
    before = get(conn, mapping_id)
    if before.status != "draft":
        raise Conflict(f"a {before.status} mapping cannot be edited; start a new draft")
    digest = spec_hash(body.spec)
    if digest == before.spec_hash and before.row_version == expected_version:
        return before
    result = conn.execute(
        update(mapping)
        .where(mapping.c.id == mapping_id, mapping.c.row_version == expected_version)
        .values(
            spec=spec_json(body.spec),
            spec_hash=digest,
            updated_at=utcnow(),
            row_version=mapping.c.row_version + 1,
        )
    )
    if result.rowcount == 0:
        raise Conflict(
            f"mapping is at version {before.row_version}, not {expected_version}; reload and retry"
        )
    onboardings.audit(
        conn, actor, "mapping.spec_updated", mapping_id, entity_type="mapping",
        before={"spec_hash": before.spec_hash}, after={"spec_hash": digest},
    )  # fmt: skip
    return get(conn, mapping_id)


__all__ = ["Mapping", "MappingIn", "create", "get", "list_for", "spec_hash", "update_spec"]
