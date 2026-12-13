"""Conversion runs (P1-8, PRD E4-S1): convert and validate every sample of a mapping.

``request`` records a queued run; the job worker calls ``execute``. A run ends as
``succeeded`` (every invoice valid), ``partial`` (some files unreadable for the spec or some
invoices invalid) or ``failed`` (nothing could be converted, or the run crashed). Partial
failures are listed per file and per invoice, never hidden.
"""

from __future__ import annotations

import dataclasses
import hashlib
import re
from collections import Counter
from collections.abc import Callable, Sequence
from datetime import datetime
from typing import Any, Literal

from portfolio_core.errors import Conflict, NotFound
from portfolio_core.ids import new_id
from portfolio_core.timeutil import utcnow
from pydantic import BaseModel
from sqlalchemy import Connection, Engine, func, insert, select, update

from onboarding.engine.convert import CONVERTER_VERSION, ConvertedInvoice, convert_file
from onboarding.engine.source import SourceError
from onboarding.repository.schema import (
    conversion_run,
    converted_invoice,
    sample_file,
    validation_issue,
)
from onboarding.repository.storage import FileStorage
from onboarding.service import mappings, onboardings
from onboarding.service.onboardings import Actor
from onboarding.validation import ArtefactsMissingError, Finding, Validator

RunStatus = Literal["queued", "running", "succeeded", "partial", "failed"]
_LINE_IN_PATH = re.compile(r"(?:InvoiceLine|CreditNoteLine)\[(\d+)\]")
_LINE_LABEL = re.compile(r"^line (\d+)$")


class ConversionRun(BaseModel):
    id: str
    mapping_id: str
    spec_hash: str
    status: RunStatus
    requested_by: str
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    summary: dict[str, Any] | None
    error: str | None


class InvoiceSummary(BaseModel):
    id: str
    sample_file_id: str
    position: int
    invoice_id: str | None
    type_code: str
    valid: bool
    fatal: int
    warnings: int


class RunDetail(ConversionRun):
    invoices: list[InvoiceSummary]


class Issue(BaseModel):
    layer: str
    rule_id: str
    severity: str
    message: str
    xpath: str | None
    source_ref: str | None


class InvoiceDetail(InvoiceSummary):
    conversion_run_id: str
    source_ref: list[str]
    ubl_sha256: str
    conversion_issues: list[dict[str, Any]]
    issues: list[Issue]


_RUN = [conversion_run.c[name] for name in ConversionRun.model_fields]


def request(conn: Connection, mapping_id: str, actor: Actor) -> ConversionRun:
    """Queue a run for the mapping's current spec."""
    m = mappings.get(conn, mapping_id)
    busy = conn.execute(
        select(conversion_run.c.id).where(
            conversion_run.c.mapping_id == mapping_id,
            conversion_run.c.status.in_(("queued", "running")),
            conversion_run.c.spec_hash == m.spec_hash,
        )
    ).first()
    if busy is not None:
        raise Conflict(f"a conversion of this spec is already queued or running (run {busy.id})")
    run_id = new_id()
    now = utcnow()
    conn.execute(
        insert(conversion_run).values(
            id=run_id, mapping_id=mapping_id, spec_hash=m.spec_hash, status="queued",
            requested_by=actor.id, created_at=now, updated_at=now,
        )
    )  # fmt: skip
    onboardings.audit(
        conn, actor, "conversion.requested", run_id, entity_type="conversion_run",
        after={"mapping_id": mapping_id, "spec_hash": m.spec_hash},
    )  # fmt: skip
    return get_run(conn, run_id)


def get_run(conn: Connection, run_id: str) -> ConversionRun:
    row = conn.execute(select(*_RUN).where(conversion_run.c.id == run_id)).mappings().first()
    if row is None:
        raise NotFound(f"no conversion run {run_id!r}")
    return ConversionRun.model_validate(dict(row))


def _counts() -> Any:
    fatal = func.count().filter(validation_issue.c.severity == "fatal")
    warn = func.count().filter(validation_issue.c.severity == "warning")
    return fatal.label("fatal"), warn.label("warnings")


def run_detail(conn: Connection, run_id: str) -> RunDetail:
    run = get_run(conn, run_id)
    fatal, warnings = _counts()
    ci = converted_invoice.c
    rows = conn.execute(
        select(
            ci.id,
            ci.sample_file_id,
            ci.position,
            ci.invoice_id,
            ci.type_code,
            ci.valid,
            fatal,
            warnings,
        )
        .select_from(converted_invoice.outerjoin(validation_issue))
        .where(ci.conversion_run_id == run_id)
        .group_by(ci.id)
        .order_by(ci.position)
    ).mappings()
    return RunDetail(**run.model_dump(), invoices=[InvoiceSummary(**dict(r)) for r in rows])


def invoice_detail(conn: Connection, invoice_id: str) -> tuple[InvoiceDetail, str]:
    """The invoice with its issues, and the storage key of its UBL."""
    row = conn.execute(select(converted_invoice).where(converted_invoice.c.id == invoice_id))
    found = row.mappings().first()
    if found is None:
        raise NotFound(f"no converted invoice {invoice_id!r}")
    issues = [
        Issue(**dict(r))
        for r in conn.execute(
            select(
                validation_issue.c.layer,
                validation_issue.c.rule_id,
                validation_issue.c.severity,
                validation_issue.c.message,
                validation_issue.c.xpath,
                validation_issue.c.source_ref,
            )
            .where(validation_issue.c.converted_invoice_id == invoice_id)
            .order_by(validation_issue.c.id)
        ).mappings()
    ]
    detail = InvoiceDetail(
        **{k: found[k] for k in InvoiceSummary.model_fields if k in found},
        fatal=sum(i.severity == "fatal" for i in issues),
        warnings=sum(i.severity == "warning" for i in issues),
        conversion_run_id=found["conversion_run_id"],
        source_ref=found["source_ref"],
        ubl_sha256=found["ubl_sha256"],
        conversion_issues=found["conversion_issues"],
        issues=issues,
    )
    return detail, found["ubl_storage_key"]


# ---- execution (job worker) ----------------------------------------------------------------


def _source_ref(finding: Finding, refs: tuple[str, ...]) -> str | None:
    """Map a finding's location to the source row: line N -> the N-th line record."""
    loc = finding.location or ""
    m = _LINE_LABEL.match(loc) or _LINE_IN_PATH.search(loc)
    if m:
        n = int(m.group(1))
        return refs[n] if n < len(refs) else None
    return refs[0] if refs else None


def _store_invoice(
    conn: Connection, storage: FileStorage, validator: Validator, run_id: str, file_id: str,
    position: int, doc: ConvertedInvoice,
) -> tuple[bool, list[Finding]]:  # fmt: skip
    result = validator.validate(doc.xml)
    valid = result.passed and doc.ok
    key = storage.put(hashlib.sha256(doc.xml).hexdigest(), doc.xml)
    inv_id = new_id()
    conn.execute(
        insert(converted_invoice).values(
            id=inv_id, conversion_run_id=run_id, sample_file_id=file_id, position=position,
            invoice_id=doc.invoice_id, type_code=doc.type_code, source_ref=list(doc.source_refs),
            ubl_storage_key=key, ubl_sha256=doc.sha256, valid=valid,
            conversion_issues=[dataclasses.asdict(i) for i in doc.issues],
        )
    )  # fmt: skip
    if result.findings:
        conn.execute(
            insert(validation_issue),
            [
                {"id": new_id(), "converted_invoice_id": inv_id, "layer": f.layer,
                 "rule_id": f.rule_id, "severity": f.severity, "message": f.message,
                 "xpath": f.location, "source_ref": _source_ref(f, doc.source_refs)}
                for f in result.findings
            ],
        )  # fmt: skip
    return valid, list(result.findings)


def _finish(engine: Engine, run_id: str, status: RunStatus, summary: dict[str, Any] | None,
            error: str | None) -> None:  # fmt: skip
    with engine.begin() as conn:
        conn.execute(
            update(conversion_run)
            .where(conversion_run.c.id == run_id)
            .values(
                status=status,
                summary=summary,
                error=error,
                finished_at=utcnow(),
                updated_at=utcnow(),
                row_version=conversion_run.c.row_version + 1,
            )
        )


def execute(
    engine: Engine, storage: FileStorage, validator_factory: Callable[[], Validator], run_id: str
) -> ConversionRun:
    """Run a queued conversion. Idempotent: a run that is no longer queued is left alone."""
    with engine.begin() as conn:
        claimed = conn.execute(
            update(conversion_run)
            .where(conversion_run.c.id == run_id, conversion_run.c.status == "queued")
            .values(status="running", started_at=utcnow(), updated_at=utcnow())
        ).rowcount
        if not claimed:
            return get_run(conn, run_id)
        run = get_run(conn, run_id)
        m = mappings.get(conn, run.mapping_id)
        files = conn.execute(
            select(sample_file.c.id, sample_file.c.filename, sample_file.c.storage_key)
            .where(
                sample_file.c.onboarding_id == m.onboarding_id, sample_file.c.deleted_at.is_(None)
            )
            .order_by(sample_file.c.id)
        ).all()
    try:
        return _convert_all(engine, storage, validator_factory, run, m, files)
    except Exception as exc:
        _finish(engine, run_id, "failed", None, f"conversion crashed: {type(exc).__name__}")
        raise


def _convert_all(
    engine: Engine, storage: FileStorage, validator_factory: Callable[[], Validator],
    run: ConversionRun, m: mappings.Mapping, files: Sequence[Any],
) -> ConversionRun:  # fmt: skip
    if m.spec_hash != run.spec_hash:
        _finish(engine, run.id, "failed", None, "the mapping changed after this run was queued")
        return _reload(engine, run.id)
    if not files:
        _finish(engine, run.id, "failed", None, "the onboarding has no sample files")
        return _reload(engine, run.id)
    try:
        validator = validator_factory()
    except ArtefactsMissingError as exc:
        _finish(engine, run.id, "failed", None, str(exc))
        return _reload(engine, run.id)
    spec = m.parsed()
    file_errors: list[dict[str, str]] = []
    position = 0
    valid_count = 0
    by_layer: Counter[str] = Counter()
    by_rule: Counter[str] = Counter()
    for f in files:
        try:
            docs = convert_file(spec, storage.get(f.storage_key))
        except SourceError as exc:
            file_errors.append({"file_id": f.id, "filename": f.filename, "error": str(exc)})
            continue
        with engine.begin() as conn:
            for doc in docs:
                position += 1
                valid, findings = _store_invoice(conn, storage, validator, run.id, f.id,
                                                 position, doc)  # fmt: skip
                valid_count += valid
                for fd in findings:
                    if fd.severity == "fatal":
                        by_layer[fd.layer] += 1
                        by_rule[fd.rule_id] += 1
    summary = {
        "files": len(files),
        "files_failed": file_errors,
        "invoices": position,
        "valid": valid_count,
        "invalid": position - valid_count,
        "fatal_by_layer": dict(sorted(by_layer.items())),
        "top_rules": [{"rule_id": r, "count": c} for r, c in by_rule.most_common(10)],
        "versions": {**validator.versions, "converter": CONVERTER_VERSION},
    }
    if position == 0:
        status: RunStatus = "failed"
    elif file_errors or valid_count < position:
        status = "partial"
    else:
        status = "succeeded"
    error = "no file could be read with this spec" if position == 0 else None
    _finish(engine, run.id, status, summary, error)
    return _reload(engine, run.id)


def _reload(engine: Engine, run_id: str) -> ConversionRun:
    with engine.connect() as conn:
        return get_run(conn, run_id)


__all__ = [
    "ConversionRun",
    "InvoiceDetail",
    "RunDetail",
    "execute",
    "get_run",
    "invoice_detail",
    "request",
    "run_detail",
]
