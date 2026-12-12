"""File profiler (P1-3, technical design §6.1, PRD E2-S2).

For each column: inferred type, format (date pattern or number separators), null rate,
distinct count and three example values. For the file: its structure and each column's level:

- ``nested``  XML/JSON documents with line arrays: levels come from the nesting.
- ``wide``    one row per invoice, line fields repeated as ``Qty 1``, ``Qty 2``, ...
- ``records`` one row per record with a record-type column (e.g. ``H``/``L`` rows).
- ``flat``    one row per invoice line; the invoice key is the column whose contiguous runs
  leave the most other columns constant within each run (header level), the rest vary (line).

Every inference carries a confidence so the UI can ask the user to confirm or correct it.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from onboarding.ai.baseline import detect_number_format, infer_kind
from onboarding.ingest.read import (
    INDEXED_COLUMN,
    Records,
    csv_rows,
    json_records,
    xlsx_rows,
    xml_records,
)

PROFILER_VERSION = "1.0.0"
EXAMPLES = 3

Structure = Literal["flat", "records", "wide", "nested"]
Level = Literal["header", "line", "unknown"]

DATE_FORMATS = (
    "%d-%m-%Y",
    "%d.%m.%Y",
    "%d/%m/%Y",
    "%Y-%m-%d",
    "%Y%m%d",
    "%m/%d/%Y",
    "%d-%m-%y",
    "%d.%m.%y",
    "%Y/%m/%d",
)
_KEY_NAME = re.compile(r"(nr|no|num|number|id|key|nummer|ref)\b", re.IGNORECASE)


class ColumnProfile(BaseModel):
    name: str
    kind: str
    format: dict[str, str] = Field(default_factory=dict)
    null_rate: float
    distinct_count: int
    examples: list[str]
    level: Level
    level_confidence: float


class FileProfile(BaseModel):
    profiler_version: str = PROFILER_VERSION
    structure: Structure
    structure_confidence: float
    invoice_key: str | None = None
    record_type_column: str | None = None
    header_record_value: str | None = None
    rows: int
    invoices: int | None = None
    columns: list[ColumnProfile]


def date_format(values: Sequence[str]) -> tuple[str | None, float]:
    """Best strftime pattern by parse success over all values, and that success rate.

    When two patterns parse everything (e.g. 05/06/2026), the order in DATE_FORMATS breaks the
    tie (day first, the usual Nordic and EU convention) and the confidence is halved.
    """
    vals = [v.strip() for v in values if v.strip()]
    if not vals:
        return None, 0.0
    scored: list[tuple[float, str]] = []
    for fmt in DATE_FORMATS:
        ok = 0
        for v in vals:
            try:
                datetime.strptime(v, fmt)
                ok += 1
            except ValueError:
                pass
        scored.append((ok / len(vals), fmt))
    best = max(s for s, _ in scored)
    winners = [f for s, f in scored if s == best]
    if best == 0:
        return None, 0.0
    return winners[0], best if len(winners) == 1 else best / 2


def profile_values(
    name: str, values: Sequence[str], level: Level, confidence: float
) -> ColumnProfile:
    """Type, format, null rate, distinct count and examples of one column's values."""
    present = [v.strip() for v in values if v and v.strip()]
    kind = infer_kind(present)
    fmt: dict[str, str] = {}
    if kind == "date":
        pattern, conf = date_format(present)
        if pattern:
            fmt = {"date": pattern, "confidence": f"{conf:.2f}"}
    elif kind in ("decimal", "integer"):
        fmt = detect_number_format(present)
    examples = list(dict.fromkeys(present))[:EXAMPLES]
    return ColumnProfile(
        name=name,
        kind=kind,
        format=fmt,
        null_rate=round(1 - len(present) / len(values), 4) if values else 1.0,
        distinct_count=len(set(present)),
        examples=examples,
        level=level,
        level_confidence=round(confidence, 2),
    )


# ---- structure ---------------------------------------------------------------------------


def _wide_groups(header: list[str]) -> dict[str, list[int]]:
    groups: dict[str, list[int]] = {}
    for i, name in enumerate(header):
        m = INDEXED_COLUMN.match(name)
        if m:
            groups.setdefault(m["base"], []).append(i)
    keep = {
        b: idx
        for b, idx in groups.items()
        if len(idx) >= 2
        and sorted(int(INDEXED_COLUMN.match(header[i])["n"]) for i in idx)  # type: ignore[index]
        == list(range(1, len(idx) + 1))
    }
    return keep if len(keep) >= 2 else {}


def _records_column(header: list[str], rows: list[list[str]]) -> tuple[int, str] | None:
    """A column with 2-3 short values that partitions which other columns are filled."""
    for i in range(len(header)):
        vals = [r[i].strip() for r in rows]
        distinct = set(vals)
        if not 2 <= len(distinct) <= 3 or any(len(v) > 3 or not v for v in distinct):
            continue
        filled = {
            v: {
                j
                for j in range(len(header))
                if j != i and any(r[j].strip() for r in rows if r[i].strip() == v)
            }
            for v in distinct
        }
        sets = list(filled.values())
        if all(sets) and all(a.isdisjoint(b) for k, a in enumerate(sets) for b in sets[k + 1 :]):
            first = vals[0]  # the first record of a file is the document header
            return i, first
    return None


def _runs(values: list[str]) -> list[tuple[int, int]] | None:
    """Contiguous runs of equal values, or None if a value reappears after its run ended."""
    runs: list[tuple[int, int]] = []
    seen: set[str] = set()
    start = 0
    for k in range(1, len(values) + 1):
        if k == len(values) or values[k] != values[start]:
            if values[start] in seen:
                return None
            seen.add(values[start])
            runs.append((start, k))
            start = k
    return runs


def _constant_in_runs(col: list[str], runs: list[tuple[int, int]]) -> bool:
    return all(len(set(col[a:b])) == 1 for a, b in runs)


def flat_structure(
    header: list[str], rows: list[list[str]]
) -> tuple[int | None, list[Level], list[float], float, int | None]:
    """Choose the invoice key and the level of every column in a one-row-per-line table."""
    n = len(header)
    cols = [[r[i].strip() if i < len(r) else "" for r in rows] for i in range(n)]
    best: tuple[tuple[int, int, int, int], int] | None = None
    for i, col in enumerate(cols):
        if not rows or any(not v for v in col):
            continue
        runs = _runs(col)
        if runs is None or len(runs) in (1, len(rows)):
            continue
        constant = sum(_constant_in_runs(cols[j], runs) for j in range(n) if j != i)
        varying = n - 1 - constant
        if varying == 0:
            continue
        score = (constant, len(runs), int(bool(_KEY_NAME.search(header[i]))), -i)
        if best is None or score > best[0]:
            best = (score, i)
    if best is None:
        return None, ["unknown"] * n, [0.0] * n, 0.0, None
    key = best[1]
    runs = _runs(cols[key]) or []
    levels: list[Level] = []
    confidences: list[float] = []
    for j, col in enumerate(cols):
        if j == key:
            levels.append("header")
            confidences.append(1.0)
        elif not _constant_in_runs(col, runs):
            levels.append("line")
            confidences.append(1.0)
        elif not any(col):
            levels.append("unknown")
            confidences.append(0.0)
        elif len(set(col)) <= 3 or all(b - a == 1 for a, b in runs):
            # Few values (a VAT rate, a currency) or single-line invoices: the data cannot tell
            # an invoice-level field from a line field that happens not to vary. Ask the user.
            levels.append("header")
            confidences.append(0.5)
        else:
            multi = sum(1 for a, b in runs if b - a > 1) / len(runs)
            levels.append("header")
            confidences.append(round(0.5 + 0.5 * multi, 2))
    multi_line = sum(1 for a, b in runs if b - a > 1) / len(runs)
    return key, levels, confidences, round(0.5 + 0.5 * multi_line, 2), len(runs)


def _profile_table(rows_all: list[list[str]]) -> FileProfile:
    header, rows = rows_all[0], rows_all[1:]
    width = len(header)
    rows = [r + [""] * (width - len(r)) for r in rows if any(c.strip() for c in r)]

    wide = _wide_groups(header)
    if wide:
        in_group = {i for idx in wide.values() for i in idx}
        cols = [
            profile_values(header[i], [r[i] for r in rows], "header", 1.0)
            for i in range(width)
            if i not in in_group
        ]
        cols += [
            profile_values(base, [r[i] for r in rows for i in idx], "line", 1.0)
            for base, idx in wide.items()
        ]
        return FileProfile(
            structure="wide",
            structure_confidence=1.0,
            rows=len(rows),
            invoices=len(rows),
            columns=cols,
        )

    rec = _records_column(header, rows)
    if rec is not None:
        i, head_value = rec
        cols = [profile_values(header[i], [r[i] for r in rows], "unknown", 1.0)]
        for j in range(width):
            if j == i:
                continue
            in_head = [r[j] for r in rows if r[i].strip() == head_value]
            in_other = [r[j] for r in rows if r[i].strip() != head_value]
            if any(v.strip() for v in in_head):
                cols.append(profile_values(header[j], in_head, "header", 1.0))
            elif any(v.strip() for v in in_other):
                cols.append(profile_values(header[j], in_other, "line", 1.0))
            else:
                cols.append(profile_values(header[j], in_head, "unknown", 0.0))
        invoices = sum(1 for r in rows if r[i].strip() == head_value)
        return FileProfile(
            structure="records",
            structure_confidence=1.0,
            rows=len(rows),
            record_type_column=header[i],
            header_record_value=head_value,
            invoices=invoices,
            columns=cols,
        )

    key, levels, confs, conf, n_invoices = flat_structure(header, rows)
    cols = [
        profile_values(header[j], [r[j] for r in rows], levels[j], confs[j]) for j in range(width)
    ]
    return FileProfile(
        structure="flat",
        structure_confidence=conf,
        rows=len(rows),
        invoice_key=header[key] if key is not None else None,
        invoices=n_invoices,
        columns=cols,
    )


def _profile_nested(heads: Records, lines: list[Records]) -> FileProfile:
    def names(records: Records) -> list[str]:
        return list(dict.fromkeys(k for r in records for k in r))

    flat_lines = [ln for doc in lines for ln in doc]
    cols = [profile_values(k, [r.get(k, "") for r in heads], "header", 1.0) for k in names(heads)]
    cols += [
        profile_values(k, [r.get(k, "") for r in flat_lines], "line", 1.0)
        for k in names(flat_lines)
    ]
    return FileProfile(
        structure="nested",
        structure_confidence=1.0,
        rows=len(heads) + len(flat_lines),
        invoices=len(heads),
        columns=cols,
    )


def profile_file(data: bytes, kind: str) -> FileProfile:
    """Profile one stored sample (``kind`` from the upload checks)."""
    if kind == "csv":
        return _profile_table(csv_rows(data))
    if kind == "xlsx":
        return _profile_table(xlsx_rows(data))
    if kind == "json":
        return _profile_nested(*json_records(data))
    if kind == "xml":
        return _profile_nested(*xml_records(data))
    raise ValueError(f"cannot profile {kind!r}")
