"""AI draft runs (P1-10, PRD E3-S1): a background job that drafts a mapping from the profiles.

``request`` records a queued run; the job worker calls ``execute``, which loads the profiled
samples, runs :func:`onboarding.ai.draft.draft` and stores the result as a new ``draft``
mapping. Model or gateway problems never fail the run: the draft then comes from the baseline
and the run says why (A-0110). A run fails only when there is nothing to draft from or the
job crashes.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from portfolio_audit import ActorType
from portfolio_core.errors import Conflict, NotFound
from portfolio_core.ids import new_id
from portfolio_core.timeutil import utcnow
from portfolio_llm import Provider
from pydantic import BaseModel
from sqlalchemy import Connection, Engine, insert, select, update

from onboarding.ai.draft import DraftResult, SampleFile, draft
from onboarding.ingest.profile import FileProfile
from onboarding.ingest.upload import DELIMITER_NAMES
from onboarding.repository.schema import draft_run, file_profile, sample_file
from onboarding.service import mappings, onboardings
from onboarding.service.mappings import MappingIn
from onboarding.service.onboardings import Actor

RunStatus = Literal["queued", "running", "succeeded", "failed"]
Stage = Literal["queued", "profiles", "model", "checks", "done"]
_DELIMITERS = {name: char for char, name in DELIMITER_NAMES.items()}


class DraftRun(BaseModel):
    id: str
    onboarding_id: str
    status: RunStatus
    stage: Stage
    requested_by: str
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    mapping_id: str | None
    origin: Literal["ai", "baseline"] | None
    fallback_reason: str | None
    model: str | None
    prompt_version: str | None
    input_hashes: list[str] | None
    prompt_tokens: int | None
    completion_tokens: int | None
    cost: Decimal | None
    details: dict[str, Any] | None
    error: str | None


_RUN = [draft_run.c[name] for name in DraftRun.model_fields]


def get_run(conn: Connection, run_id: str) -> DraftRun:
    row = conn.execute(select(*_RUN).where(draft_run.c.id == run_id)).mappings().first()
    if row is None:
        raise NotFound(f"no draft run {run_id!r}")
    return DraftRun.model_validate(dict(row))


def _profiled(conn: Connection, onboarding_id: str) -> list[Any]:
    sf, fp = sample_file.c, file_profile.c
    return list(
        conn.execute(
            select(sf.id, sf.filename, sf.kind, sf.encoding, sf.delimiter, sf.sha256, fp.profile)
            .select_from(sample_file.join(file_profile))
            .where(sf.onboarding_id == onboarding_id, sf.deleted_at.is_(None))
            .order_by(sf.id)
        )
    )


def request(conn: Connection, onboarding_id: str, actor: Actor) -> DraftRun:
    """Queue a draft for the onboarding's profiled samples."""
    parent = onboardings.get(conn, onboarding_id)
    if parent.status == "archived":
        raise Conflict("restore the onboarding before drafting a mapping")
    if not _profiled(conn, onboarding_id):
        raise Conflict("upload at least one sample file before requesting a draft")
    busy = conn.execute(
        select(draft_run.c.id).where(
            draft_run.c.onboarding_id == onboarding_id,
            draft_run.c.status.in_(("queued", "running")),
        )
    ).first()
    if busy is not None:
        raise Conflict(f"a draft is already queued or running (run {busy.id})")
    run_id = new_id()
    now = utcnow()
    conn.execute(
        insert(draft_run).values(
            id=run_id, onboarding_id=onboarding_id, status="queued", stage="queued",
            requested_by=actor.id, created_at=now, updated_at=now,
        )
    )  # fmt: skip
    onboardings.audit(
        conn, actor, "draft.requested", run_id, entity_type="draft_run",
        after={"onboarding_id": onboarding_id},
    )  # fmt: skip
    return get_run(conn, run_id)


def _set(engine: Engine, run_id: str, **values: Any) -> None:
    with engine.begin() as conn:
        conn.execute(
            update(draft_run)
            .where(draft_run.c.id == run_id)
            .values(**values, updated_at=utcnow(), row_version=draft_run.c.row_version + 1)
        )


def _samples(rows: list[Any]) -> list[SampleFile]:
    return [
        SampleFile(
            name=r.filename,
            kind=r.kind,
            encoding=r.encoding,
            delimiter=_DELIMITERS.get(r.delimiter or "", r.delimiter),
            sha256=r.sha256,
            profile=FileProfile.model_validate(r.profile),
        )
        for r in rows
    ]


def _details(result: DraftResult) -> dict[str, Any]:
    return result.model_dump(
        mode="json",
        include={
            "attempts",
            "errors",
            "needs_confirmation",
            "added_transforms",
            "redactions",
            "context_tokens",
            "context_version",
            "drafter_version",
            "response_source",
            "confidence_kind",
        },
    )


def execute(engine: Engine, provider_factory: Callable[[], Provider], run_id: str) -> DraftRun:
    """Run a queued draft. Idempotent: a run that is no longer queued is left alone."""
    with engine.begin() as conn:
        claimed = conn.execute(
            update(draft_run)
            .where(draft_run.c.id == run_id, draft_run.c.status == "queued")
            .values(status="running", stage="profiles", started_at=utcnow(), updated_at=utcnow())
        ).rowcount
        if not claimed:
            return get_run(conn, run_id)
        run = get_run(conn, run_id)
        rows = _profiled(conn, run.onboarding_id)
    try:
        if not rows:
            _set(engine, run_id, status="failed", stage="done", finished_at=utcnow(),
                 error="the onboarding has no profiled sample files")  # fmt: skip
            return _reload(engine, run_id)
        samples = _samples(rows)
        _set(engine, run_id, stage="model")
        result = draft(samples, provider_factory(), trace_id=run_id)
        _set(engine, run_id, stage="checks")
        # the job acts for the requester; the audit marks it as the service
        actor = Actor(id=run.requested_by, type=ActorType.SERVICE, request_id=run_id)
        with engine.begin() as conn:
            created = mappings.create(conn, run.onboarding_id, MappingIn(spec=result.spec), actor)
            onboardings.audit(
                conn, actor, "mapping.drafted", created.id, entity_type="mapping",
                after={"draft_run_id": run_id, "origin": result.origin,
                       "prompt_version": result.prompt_version},
            )  # fmt: skip
            conn.execute(
                update(draft_run)
                .where(draft_run.c.id == run_id)
                .values(
                    status="succeeded", stage="done", finished_at=utcnow(), updated_at=utcnow(),
                    mapping_id=created.id, origin=result.origin,
                    fallback_reason=result.fallback_reason, model=result.model,
                    prompt_version=result.prompt_version, input_hashes=result.input_hashes,
                    prompt_tokens=result.prompt_tokens,
                    completion_tokens=result.completion_tokens,
                    cost=Decimal(str(result.cost)) if result.cost is not None else None,
                    details=_details(result), row_version=draft_run.c.row_version + 1,
                )
            )  # fmt: skip
    except Exception as exc:
        _set(engine, run_id, status="failed", stage="done", finished_at=utcnow(),
             error=f"draft crashed: {type(exc).__name__}")  # fmt: skip
        raise
    return _reload(engine, run_id)


def _reload(engine: Engine, run_id: str) -> DraftRun:
    with engine.connect() as conn:
        return get_run(conn, run_id)


__all__ = ["DraftRun", "execute", "get_run", "request"]
