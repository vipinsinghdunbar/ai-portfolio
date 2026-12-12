"""Sample-file upload, listing and deletion (P1-2, PRD E2-S1)."""

from __future__ import annotations

from datetime import datetime

from portfolio_core.errors import Conflict, NotFound
from portfolio_core.ids import new_id
from portfolio_core.timeutil import utcnow
from pydantic import BaseModel
from sqlalchemy import Connection, func, insert, select, update

from onboarding.ingest.upload import MAX_FILES_PER_ONBOARDING, check_upload
from onboarding.repository.schema import sample_file
from onboarding.repository.storage import FileStorage
from onboarding.service import onboardings
from onboarding.service.onboardings import Actor


class SampleFile(BaseModel):
    """A stored upload as returned by the API (bytes are never returned here)."""

    id: str
    onboarding_id: str
    filename: str
    kind: str
    media_type: str
    size_bytes: int
    sha256: str
    encoding: str | None
    delimiter: str | None
    sheet: str | None
    columns: int
    is_reference: bool
    uploaded_by: str
    created_at: datetime


_COLUMNS = [sample_file.c[name] for name in SampleFile.model_fields]
_ACTIVE = sample_file.c.deleted_at.is_(None)


def list_files(conn: Connection, onboarding_id: str) -> list[SampleFile]:
    """Active files of an onboarding, oldest first."""
    onboardings.get(conn, onboarding_id)
    rows = conn.execute(
        select(*_COLUMNS)
        .where(sample_file.c.onboarding_id == onboarding_id, _ACTIVE)
        .order_by(sample_file.c.id)
    ).mappings()
    return [SampleFile.model_validate(dict(r)) for r in rows]


def upload(
    conn: Connection,
    storage: FileStorage,
    onboarding_id: str,
    filename: str,
    data: bytes,
    actor: Actor,
) -> SampleFile:
    """Check, store and record one file. Every refusal happens before the bytes are stored."""
    parent = onboardings.get(conn, onboarding_id)
    if parent.status == "archived":
        raise Conflict("restore the onboarding before adding files")
    active = conn.execute(
        select(func.count())
        .select_from(sample_file)
        .where(sample_file.c.onboarding_id == onboarding_id, _ACTIVE)
    ).scalar_one()
    if active >= MAX_FILES_PER_ONBOARDING:
        raise Conflict(f"an onboarding holds at most {MAX_FILES_PER_ONBOARDING} files")
    checked = check_upload(filename, data)
    duplicate = conn.execute(
        select(sample_file.c.id, sample_file.c.filename).where(
            sample_file.c.onboarding_id == onboarding_id,
            sample_file.c.sha256 == checked.sha256,
            _ACTIVE,
        )
    ).first()
    if duplicate is not None:
        raise Conflict(
            f"duplicate upload: identical to {duplicate.filename!r} (file {duplicate.id})"
        )
    key = storage.put(checked.sha256, data)
    file_id = new_id()
    now = utcnow()
    conn.execute(
        insert(sample_file).values(
            id=file_id,
            onboarding_id=onboarding_id,
            filename=checked.filename,
            kind=checked.kind,
            media_type=checked.media_type,
            size_bytes=checked.size_bytes,
            sha256=checked.sha256,
            storage_key=key,
            encoding=checked.encoding,
            delimiter=checked.delimiter,
            sheet=checked.sheet,
            columns=checked.columns,
            uploaded_by=actor.id,
            created_at=now,
            updated_at=now,
        )
    )
    from onboarding.service import profiles  # import here: profiles imports this module

    profiles.compute(conn, storage, file_id)
    onboardings.audit(
        conn,
        actor,
        "sample_file.uploaded",
        file_id,
        entity_type="sample_file",
        after={
            "onboarding_id": onboarding_id,
            "filename": checked.filename,
            "sha256": checked.sha256,
            "size_bytes": checked.size_bytes,
            "kind": checked.kind,
        },
    )
    return get_file(conn, file_id)


def get_file(conn: Connection, file_id: str) -> SampleFile:
    row = conn.execute(select(*_COLUMNS).where(sample_file.c.id == file_id, _ACTIVE)).mappings()
    found = row.first()
    if found is None:
        raise NotFound(f"no file {file_id!r}")
    return SampleFile.model_validate(dict(found))


def delete_file(conn: Connection, file_id: str, actor: Actor) -> None:
    """Soft delete: the row and bytes stay for audit; the file stops counting and showing."""
    item = get_file(conn, file_id)
    conn.execute(
        update(sample_file)
        .where(sample_file.c.id == file_id)
        .values(deleted_at=utcnow(), updated_at=utcnow(), row_version=sample_file.c.row_version + 1)
    )
    onboardings.audit(
        conn,
        actor,
        "sample_file.deleted",
        file_id,
        entity_type="sample_file",
        before={"onboarding_id": item.onboarding_id, "filename": item.filename},
    )
