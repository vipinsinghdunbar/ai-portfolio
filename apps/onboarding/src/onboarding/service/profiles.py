"""File profiles (P1-3, PRD E2-S2): computed at upload, read, and corrected by a user."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from portfolio_core.errors import Conflict, ValidationFailed
from portfolio_core.timeutil import utcnow
from pydantic import BaseModel, ConfigDict
from sqlalchemy import Connection, insert, select, update

from onboarding.ingest.profile import PROFILER_VERSION, FileProfile, Structure, profile_file
from onboarding.repository.schema import file_profile, sample_file
from onboarding.repository.storage import FileStorage
from onboarding.service import files, onboardings
from onboarding.service.onboardings import Actor


class ProfileOut(BaseModel):
    """A stored profile with who corrected it, if anyone."""

    sample_file_id: str
    profile: FileProfile
    corrected_by: str | None
    corrected_at: datetime | None
    row_version: int


class StructureCorrection(BaseModel):
    """The user's answer to "did we understand the file?" (PRD E2-S2 AC2)."""

    model_config = ConfigDict(extra="forbid")

    structure: Structure
    invoice_key: str | None = None
    record_type_column: str | None = None
    header_record_value: str | None = None
    levels: dict[str, Literal["header", "line"]] = {}


def compute(conn: Connection, storage: FileStorage, file_id: str) -> None:
    """(Re)compute and store the profile of a file from its stored bytes."""
    row = conn.execute(
        select(sample_file.c.storage_key, sample_file.c.kind).where(sample_file.c.id == file_id)
    ).one()
    prof = profile_file(storage.get(row.storage_key), row.kind)
    values = {"profile": prof.model_dump(mode="json"), "profiler_version": PROFILER_VERSION}
    exists = conn.execute(
        select(file_profile.c.sample_file_id).where(file_profile.c.sample_file_id == file_id)
    ).first()
    if exists is None:
        conn.execute(insert(file_profile).values(sample_file_id=file_id, **values))
    else:
        conn.execute(
            update(file_profile)
            .where(file_profile.c.sample_file_id == file_id)
            .values(
                **values,
                corrected_by=None,
                corrected_at=None,
                updated_at=utcnow(),
                row_version=file_profile.c.row_version + 1,
            )
        )


def get(conn: Connection, storage: FileStorage, file_id: str) -> ProfileOut:
    """The file's profile; recomputed first when missing or made by an older profiler that no
    user has corrected."""
    files.get_file(conn, file_id)
    t = file_profile
    row = conn.execute(select(t).where(t.c.sample_file_id == file_id)).mappings().first()
    if row is None or (row["profiler_version"] != PROFILER_VERSION and not row["corrected_by"]):
        compute(conn, storage, file_id)
        row = conn.execute(select(t).where(t.c.sample_file_id == file_id)).mappings().one()
    return ProfileOut.model_validate(dict(row))


def correct(
    conn: Connection,
    storage: FileStorage,
    file_id: str,
    body: StructureCorrection,
    expected_version: int,
    actor: Actor,
) -> ProfileOut:
    """Apply a structure correction; corrected levels get confidence 1.0."""
    current = get(conn, storage, file_id)
    if current.row_version != expected_version:
        raise Conflict(f"profile is at version {current.row_version}, not {expected_version}")
    prof = current.profile.model_copy(deep=True)
    names = {c.name for c in prof.columns}
    unknown = sorted(set(body.levels) - names)
    if unknown:
        raise ValidationFailed(f"unknown columns: {', '.join(unknown)}")
    if body.structure == "flat" and body.invoice_key not in names:
        raise ValidationFailed("a flat file needs invoice_key set to one of its columns")
    if body.structure == "records" and (
        body.record_type_column not in names or not body.header_record_value
    ):
        raise ValidationFailed("a records file needs record_type_column and header_record_value")
    before = {
        "structure": prof.structure,
        "invoice_key": prof.invoice_key,
        "record_type_column": prof.record_type_column,
    }
    prof.structure = body.structure
    prof.structure_confidence = 1.0
    prof.invoice_key = body.invoice_key if body.structure == "flat" else None
    prof.record_type_column = body.record_type_column if body.structure == "records" else None
    prof.header_record_value = body.header_record_value if body.structure == "records" else None
    for col in prof.columns:
        if col.name in body.levels:
            col.level = body.levels[col.name]
            col.level_confidence = 1.0
    now = utcnow()
    conn.execute(
        update(file_profile)
        .where(file_profile.c.sample_file_id == file_id)
        .values(
            profile=prof.model_dump(mode="json"),
            corrected_by=actor.id,
            corrected_at=now,
            updated_at=now,
            row_version=file_profile.c.row_version + 1,
        )
    )
    onboardings.audit(
        conn,
        actor,
        "file_profile.corrected",
        file_id,
        entity_type="sample_file",
        before=before,
        after={**body.model_dump(exclude={"levels"}), "levels_changed": sorted(body.levels)},
    )
    return get(conn, storage, file_id)
