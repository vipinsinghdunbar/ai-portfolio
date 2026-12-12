"""Review state, decisions and dataset updates for draft gold mappings."""

from __future__ import annotations

import hashlib
import json
import random
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from portfolio_audit import ActorType, AuditEvent, record
from portfolio_core.errors import Conflict, NotFound, ValidationFailed
from portfolio_core.ids import new_id
from portfolio_core.logging import get_logger
from portfolio_core.timeutil import utcnow
from portfolio_evalkit.dataset import Split
from pydantic import BaseModel, Field
from sqlalchemy import Connection, insert, select

from onboarding.ai.baseline import SourceColumn
from onboarding.domain.bt_catalogue import load_catalogue
from onboarding.ingest.read import read_csv, read_json, read_xlsx, read_xml
from onboarding.repository.schema import audit_event, gold_label_decision
from onboarding.synthetic.model import generate_invoices
from onboarding.synthetic.splits import SPLIT_OF
from onboarding.synthetic.templates import TEMPLATES, LayoutTemplate, render

PRODUCT = "onboarding"
PREVIEW_SEED = 20261212
PREVIEW_EXAMPLES = 3

Decision = Literal["approved", "rejected"]
Status = Literal["draft", "approved", "rejected", "stale"]

_BY_ID = {t.id: t for t in TEMPLATES}
_READERS = {"csv": read_csv, "xlsx": read_xlsx, "json": read_json, "xml": read_xml}
_log = get_logger("onboarding.labels")


def gold_sha256(gold: dict[str, Any]) -> str:
    """Hash of a gold mapping in canonical JSON, ignoring its ``labels_status``."""
    body = {k: v for k, v in gold.items() if k != "labels_status"}
    canonical = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class DecisionRecord(BaseModel):
    """The latest decision on one template."""

    decision: Decision
    gold_sha256: str
    decided_by: str
    decided_at: datetime
    note: str | None = None


class LabelSummary(BaseModel):
    """One row of the review list."""

    template_id: str
    family: str
    format: str
    structure: str
    split: Split
    columns: int
    derived: int
    gold_sha256: str
    status: Status
    decision: DecisionRecord | None = None


class TermInfo(BaseModel):
    """Catalogue facts about a business term named in the gold mapping."""

    name: str
    mandatory: bool
    critical: bool


class LabelDetail(LabelSummary):
    """Everything the reviewer needs to judge one gold mapping."""

    gold: dict[str, Any]
    terms: dict[str, TermInfo]
    examples: dict[str, list[str]] = Field(
        description="first values per source column, from a fixed-seed SYNTHETIC sample"
    )


class DecisionIn(BaseModel):
    """Request body for a decision. ``gold_sha256`` pins the version the reviewer saw."""

    decision: Decision
    gold_sha256: str = Field(min_length=64, max_length=64)
    note: str | None = Field(default=None, max_length=2000)


def _template(template_id: str) -> LayoutTemplate:
    try:
        return _BY_ID[template_id]
    except KeyError as exc:
        raise NotFound(f"no layout template {template_id!r}") from exc


def latest_decisions(conn: Connection) -> dict[str, DecisionRecord]:
    """Latest decision per template (rows are append-only; newest wins)."""
    t = gold_label_decision
    rows = conn.execute(
        select(
            t.c.template_id, t.c.decision, t.c.gold_sha256, t.c.decided_by, t.c.decided_at, t.c.note
        ).order_by(t.c.decided_at, t.c.id)
    ).mappings()
    out: dict[str, DecisionRecord] = {}
    for row in rows:
        out[row["template_id"]] = DecisionRecord.model_validate(dict(row))
    return out


def _status(sha: str, decision: DecisionRecord | None) -> Status:
    if decision is None:
        return "draft"
    if decision.gold_sha256 != sha:
        return "stale"
    return decision.decision


def _summary(t: LayoutTemplate, decision: DecisionRecord | None) -> LabelSummary:
    gold = t.gold_mapping()
    sha = gold_sha256(gold)
    return LabelSummary(
        template_id=t.id,
        family=t.family,
        format=t.fmt,
        structure=t.structure,
        split=SPLIT_OF[t.id],
        columns=len(gold["columns"]),
        derived=len(gold["derived"]),
        gold_sha256=sha,
        status=_status(sha, decision),
        decision=decision,
    )


def list_labels(conn: Connection) -> list[LabelSummary]:
    """Review state of every layout template's gold mapping."""
    decisions = latest_decisions(conn)
    return [_summary(t, decisions.get(t.id)) for t in TEMPLATES]


def _examples(t: LayoutTemplate) -> dict[str, list[str]]:
    rng = random.Random(PREVIEW_SEED)  # noqa: S311 - synthetic preview, not security
    data = render(t, generate_invoices(rng.randrange(1 << 30), 2))
    columns: list[SourceColumn] = _READERS[t.fmt](data)
    return {c.name: list(c.examples[:PREVIEW_EXAMPLES]) for c in columns}


def get_label(conn: Connection, template_id: str, *, actor: str) -> LabelDetail:
    """Gold mapping, review state and example values for one template."""
    t = _template(template_id)
    if SPLIT_OF[t.id] is Split.HELDOUT:
        _log.warning("heldout_access", template_id=t.id, actor=actor, purpose="gold review")
    summary = _summary(t, latest_decisions(conn).get(t.id))
    gold = t.gold_mapping()
    return LabelDetail(**summary.model_dump(), gold=gold, terms=_terms(gold), examples=_examples(t))


def _terms(gold: dict[str, Any]) -> dict[str, TermInfo]:
    catalogue = load_catalogue()
    ids = {c["bt"] for c in gold["columns"]} | {d["bt"] for d in gold["derived"]}
    out: dict[str, TermInfo] = {}
    for bt in sorted(ids):
        term = catalogue.get(bt)
        out[bt] = TermInfo(name=term.name, mandatory=term.mandatory, critical=term.critical)
    return out


def decide(
    conn: Connection,
    template_id: str,
    body: DecisionIn,
    *,
    actor: str,
    actor_type: ActorType = ActorType.USER,
    request_id: str | None = None,
) -> LabelSummary:
    """Record a decision and its audit event in the caller's transaction."""
    t = _template(template_id)
    current = gold_sha256(t.gold_mapping())
    if body.gold_sha256 != current:
        raise Conflict("the gold mapping changed since it was loaded; reload and review again")
    note = (body.note or "").strip() or None
    if body.decision == "rejected" and note is None:
        raise ValidationFailed("a rejection needs a note saying what is wrong")
    before = latest_decisions(conn).get(t.id)
    now = utcnow()
    decision_id = new_id()
    conn.execute(
        insert(gold_label_decision).values(
            id=decision_id,
            template_id=t.id,
            gold_sha256=current,
            decision=body.decision,
            decided_by=actor,
            decided_at=now,
            note=note,
        )
    )
    record(
        conn,
        audit_event,
        AuditEvent(
            actor_id=actor,
            actor_type=actor_type,
            product=PRODUCT,
            action=f"gold_label.{body.decision}",
            entity_type="gold_label",
            entity_id=t.id,
            before={"status": _status(current, before)},
            after={"status": body.decision, "gold_sha256": current, "decision_id": decision_id},
            reason=note,
            request_id=request_id,
        ),
    )
    return _summary(
        t,
        DecisionRecord(
            decision=body.decision, gold_sha256=current, decided_by=actor, decided_at=now, note=note
        ),
    )


def apply_decisions(conn: Connection, jsonl: Path) -> dict[str, int]:
    """Rewrite one evalkit JSONL file: approved and hash-matching items become ``approved``
    with labeller and time; every other item is reset to ``draft``. Returns counts."""
    decisions = latest_decisions(conn)
    counts = {"approved": 0, "draft": 0}
    lines: list[str] = []
    for raw in jsonl.read_text(encoding="utf-8").splitlines():
        if not raw.strip():
            continue
        item = json.loads(raw)
        template_id = item.get("input", {}).get("template_id")
        if item.get("split") == Split.HELDOUT.value:
            _log.warning("heldout_access", path=str(jsonl), purpose="apply gold decisions")
        d = decisions.get(template_id) if template_id else None
        expected = item.get("expected") or {}
        ok = d is not None and d.decision == "approved" and d.gold_sha256 == gold_sha256(expected)
        for key in ("labeller", "labelled_at"):
            item.pop(key, None)
        if ok and d is not None:
            item.update(
                labels_status="approved",
                labeller=d.decided_by,
                labelled_at=d.decided_at.isoformat(),
            )
            expected["labels_status"] = "approved"
        else:
            item["labels_status"] = "draft"
            if isinstance(expected, dict) and "labels_status" in expected:
                expected["labels_status"] = "draft"
        counts[item["labels_status"]] += 1
        lines.append(json.dumps(item, ensure_ascii=False, sort_keys=True))
    jsonl.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return counts
