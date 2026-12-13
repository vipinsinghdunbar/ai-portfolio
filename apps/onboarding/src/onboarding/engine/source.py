"""Group a partner file into invoices: one header record and its line records each (P1-5).

The spec's ``source`` block decides how: ``line_selector.mode`` picks one of four layouts
(one row per line, header/line record types, repeated line columns on one row, nested
documents) and ``invoice_key`` names the columns that identify an invoice. Each record keeps a
``ref`` (file row or document/line position) so issues can point at the source.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field

from onboarding.domain.spec import MappingSpec
from onboarding.ingest.read import INDEXED_COLUMN, decode, json_records, xlsx_rows, xml_records

Record = dict[str, str]


class SourceError(ValueError):
    """The file does not fit the spec's source description (shown to the user)."""


@dataclass(frozen=True)
class SourceInvoice:
    """One invoice's records. ``header`` holds document-level values; each line record also
    carries the header values (so ``concat`` and ``coalesce`` can combine both)."""

    header: Record
    lines: tuple[Record, ...]
    header_ref: str
    line_refs: tuple[str, ...]
    conflicts: tuple[tuple[str, str], ...] = field(default=())
    """(column, ref) where a header column differs between rows of the same invoice."""


def _table(spec: MappingSpec, data: bytes) -> list[list[str]]:
    src = spec.source
    if src.format == "xlsx":
        return xlsx_rows(data)
    if src.encoding:
        try:
            text = data.decode(src.encoding)
        except (LookupError, UnicodeDecodeError) as exc:
            raise SourceError(f"file is not valid {src.encoding}: {exc}") from exc
        text = text.removeprefix("﻿")
    else:
        text, _ = decode(data)
    body = "\n".join(ln for ln in text.splitlines() if not ln.startswith("#"))
    if src.delimiter:
        return list(csv.reader(io.StringIO(body), delimiter=src.delimiter))
    dialect = csv.Sniffer().sniff(body[:65536], delimiters=";,\t|")
    return list(csv.reader(io.StringIO(body), dialect))


def _records(table: list[list[str]]) -> tuple[list[str], list[Record]]:
    if not table:
        raise SourceError("file has no header row")
    header = [h.strip() for h in table[0]]
    rows = [
        {h: (r[i] if i < len(r) else "") for i, h in enumerate(header)}
        for r in table[1:]
        if any(c.strip() for c in r)
    ]
    return header, rows


def _key(spec: MappingSpec, rec: Record) -> tuple[str, ...]:
    return tuple(rec.get(k, "").strip() for k in spec.source.invoice_key)


def _check_columns(spec: MappingSpec, header: list[str], needed: list[str | None]) -> None:
    missing = [c for c in needed if c and c not in header]
    if missing:
        raise SourceError(f"columns not in file: {', '.join(missing)}")


def _rows_per_line(spec: MappingSpec, header: list[str], rows: list[Record]) -> list[SourceInvoice]:
    if not spec.source.invoice_key:
        raise SourceError("rows_per_line needs an invoice_key")
    _check_columns(spec, header, list(spec.source.invoice_key))
    groups: dict[tuple[str, ...], list[tuple[int, Record]]] = {}
    for n, rec in enumerate(rows, start=1):
        groups.setdefault(_key(spec, rec), []).append((n, rec))
    out = []
    for members in groups.values():
        first_n, first = members[0]
        out.append(
            SourceInvoice(
                header=first,
                lines=tuple(r for _, r in members),
                header_ref=f"row {first_n}",
                line_refs=tuple(f"row {n}" for n, _ in members),
                conflicts=_conflicts(spec, members),
            )
        )
    return out


def _conflicts(spec: MappingSpec, members: list[tuple[int, Record]]) -> tuple[tuple[str, str], ...]:
    header_cols = {m.source for m in spec.terms if m.level == "header" and m.source}
    _, first = members[0]
    found = []
    for n, rec in members[1:]:
        for col in sorted(header_cols):
            if rec.get(col, "").strip() != first.get(col, "").strip():
                found.append((col, f"row {n}"))
    return tuple(found)


def _record_type(spec: MappingSpec, header: list[str], rows: list[Record]) -> list[SourceInvoice]:
    sel = spec.source.line_selector
    if not sel.record_type_column or sel.line_record_value is None:
        raise SourceError("record_type needs record_type_column and line_record_value")
    _check_columns(spec, header, [sel.record_type_column])
    out: list[SourceInvoice] = []
    head: tuple[int, Record] | None = None
    lines: list[tuple[int, Record]] = []

    def close() -> None:
        if head is not None:
            n, rec = head
            out.append(
                SourceInvoice(
                    header=rec,
                    lines=tuple(
                        rec | {k: v for k, v in ln.items() if v.strip()} for _, ln in lines
                    ),
                    header_ref=f"row {n}",
                    line_refs=tuple(f"row {m}" for m, _ in lines),
                )
            )

    for n, rec in enumerate(rows, start=1):
        if rec.get(sel.record_type_column, "").strip() == sel.line_record_value:
            if head is None:
                raise SourceError(f"row {n}: line record before any header record")
            lines.append((n, rec))
        else:
            close()
            head, lines = (n, rec), []
    close()
    return out


def _repeated(header: list[str], rows: list[Record]) -> list[SourceInvoice]:
    indexed: dict[int, dict[str, str]] = {}
    for col in header:
        m = INDEXED_COLUMN.match(col)
        if m:
            indexed.setdefault(int(m["n"]), {})[m["base"]] = col
    if not indexed:
        raise SourceError("repeated_columns found no indexed columns such as 'Qty 1'")
    in_group = {c for cols in indexed.values() for c in cols.values()}
    out = []
    for n, rec in enumerate(rows, start=1):
        head = {k: v for k, v in rec.items() if k not in in_group}
        lines, refs = [], []
        for i in sorted(indexed):
            cells = {base: rec.get(col, "") for base, col in indexed[i].items()}
            if any(v.strip() for v in cells.values()):
                lines.append(head | cells)
                refs.append(f"row {n} line {i}")
        out.append(SourceInvoice(head, tuple(lines), f"row {n}", tuple(refs)))
    return out


def _nested(spec: MappingSpec, data: bytes) -> list[SourceInvoice]:
    try:
        heads, lines = json_records(data) if spec.source.format == "json" else xml_records(data)
    except (ValueError, AttributeError, TypeError) as exc:
        raise SourceError(f"cannot read nested {spec.source.format}: {exc}") from exc
    return [
        SourceInvoice(
            header=h,
            lines=tuple(h | ln for ln in own),
            header_ref=f"document {d}",
            line_refs=tuple(f"document {d} line {i}" for i in range(1, len(own) + 1)),
        )
        for d, (h, own) in enumerate(zip(heads, lines, strict=True), start=1)
    ]


def load_invoices(spec: MappingSpec, data: bytes) -> list[SourceInvoice]:
    """Split ``data`` into invoices as the spec's source block describes."""
    mode = spec.source.line_selector.mode
    if mode == "nested":
        if spec.source.format not in {"json", "xml"}:
            raise SourceError("nested needs a json or xml file")
        return _nested(spec, data)
    if spec.source.format not in {"csv", "xlsx"}:
        raise SourceError(f"{mode} needs a csv or xlsx file")
    header, rows = _records(_table(spec, data))
    if mode == "rows_per_line":
        return _rows_per_line(spec, header, rows)
    if mode == "record_type":
        return _record_type(spec, header, rows)
    return _repeated(header, rows)


__all__ = ["Record", "SourceError", "SourceInvoice", "load_invoices"]
