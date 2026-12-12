"""Read a partner file into named columns with example values (first slice of P1-3).

Detection only uses the file itself: encoding (BOM, UTF-8, then cp1252), comment preamble
lines starting with ``#``, the CSV delimiter (sniffer over the first 64 KB), XLSX first sheet,
and the document/line structure of XML and JSON. Column level (header or line) is known for
nested formats and "unknown" for tables until the profiler infers it.
"""

from __future__ import annotations

import csv
import io
import json
import re
from pathlib import Path
from typing import Any

from defusedxml import ElementTree as SafeET

from onboarding.ai.baseline import Level, SourceColumn

MAX_EXAMPLES = 50
SNIFF_BYTES = 64 * 1024


def decode(data: bytes) -> tuple[str, str]:
    """Return ``(text, encoding)``. UTF-8 BOM first, then strict UTF-8, then cp1252."""
    if data.startswith(b"\xef\xbb\xbf"):
        return data[3:].decode("utf-8"), "utf-8-sig"
    try:
        return data.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace"), "cp1252"


def _columns(header: list[str], rows: list[list[str]], level: Level) -> list[SourceColumn]:
    out = []
    for i, name in enumerate(header):
        values = [r[i] for r in rows if i < len(r) and r[i].strip()]
        out.append(SourceColumn(name=name, examples=tuple(values[:MAX_EXAMPLES]), level=level))
    return out


INDEXED_COLUMN = re.compile(r"^(?P<base>.*\S)\s+(?P<n>\d{1,2})$")


def unpivot(header: list[str], rows: list[list[str]]) -> list[SourceColumn]:
    """Collapse repeated line columns (``Qty 1``, ``Qty 2``, ...) into one line-level column.

    A base name counts as repeated when it appears with indices 1..k, k >= 2, and at least two
    such bases exist (one indexed name alone is more likely a real name such as "Address 2").
    """
    groups: dict[str, list[int]] = {}
    for i, name in enumerate(header):
        m = INDEXED_COLUMN.match(name)
        if m:
            groups.setdefault(m["base"], []).append(i)
    repeated = {
        b: idx
        for b, idx in groups.items()
        if len(idx) >= 2
        and sorted(int(INDEXED_COLUMN.match(header[i])["n"]) for i in idx)  # type: ignore[index]
        == list(range(1, len(idx) + 1))
    }
    if len(repeated) < 2:
        return _columns(header, rows, "unknown")
    in_group = {i for idx in repeated.values() for i in idx}
    plain = [i for i in range(len(header)) if i not in in_group]
    out = _columns([header[i] for i in plain], [[r[i] for i in plain] for r in rows], "unknown")
    for base, idx in repeated.items():
        values = [r[i] for r in rows for i in idx if i < len(r) and r[i].strip()]
        out.append(SourceColumn(name=base, examples=tuple(values[:MAX_EXAMPLES]), level="line"))
    return out


def csv_rows(data: bytes) -> list[list[str]]:
    """All rows of a CSV file (header first), after decoding and dropping ``#`` preamble lines."""
    text, _ = decode(data)
    lines = [ln for ln in text.splitlines() if not ln.startswith("#")]
    body = "\n".join(lines)
    dialect = csv.Sniffer().sniff(body[:SNIFF_BYTES], delimiters=";,\t|")
    return list(csv.reader(io.StringIO(body), dialect))


def xlsx_rows(data: bytes) -> list[list[str]]:
    """All rows of the first worksheet (header first); macros and formulas are never run."""
    from openpyxl import load_workbook

    ws = load_workbook(io.BytesIO(data), read_only=True, data_only=True).worksheets[0]
    return [["" if v is None else str(v) for v in r] for r in ws.iter_rows(values_only=True)]


def read_csv(data: bytes) -> list[SourceColumn]:
    rows = csv_rows(data)
    return unpivot(rows[0], rows[1:])


def read_xlsx(data: bytes) -> list[SourceColumn]:
    rows = xlsx_rows(data)
    return unpivot(rows[0], rows[1:])


def _nested(docs: list[dict[str, str]], lines: list[dict[str, str]]) -> list[SourceColumn]:
    def cols(records: list[dict[str, str]], level: Level) -> list[SourceColumn]:
        names = list(dict.fromkeys(k for r in records for k in r))
        return _columns(names, [[r.get(n, "") for n in names] for r in records], level)

    return cols(docs, "header") + cols(lines, "line")


Records = list[dict[str, str]]


def json_records(data: bytes) -> tuple[Records, list[Records]]:
    """Document-level records and, per document, its line records."""
    raw: Any = json.loads(decode(data)[0])
    docs = raw.get("documents", raw) if isinstance(raw, dict) else raw
    heads: Records = []
    lines: list[Records] = []
    for d in docs:
        heads.append({k: str(v) for k, v in d.items() if not isinstance(v, list)})
        own: Records = []
        for v in d.values():
            if isinstance(v, list):
                own += [{k: str(x) for k, x in ln.items()} for ln in v if isinstance(ln, dict)]
        lines.append(own)
    return heads, lines


def xml_records(data: bytes) -> tuple[Records, list[Records]]:
    """Document-level records and, per document, its line records (defused parser)."""
    root = SafeET.fromstring(data)
    heads: Records = []
    lines: list[Records] = []
    for doc in root:
        heads.append({c.tag: c.text or "" for c in doc if len(c) == 0})
        own: Records = []
        for group in (c for c in doc if len(c) > 0):
            own += [{c.tag: c.text or "" for c in line} for line in group]
        lines.append(own)
    return heads, lines


def read_json(data: bytes) -> list[SourceColumn]:
    heads, lines = json_records(data)
    return _nested(heads, [ln for doc in lines for ln in doc])


def read_xml(data: bytes) -> list[SourceColumn]:
    heads, lines = xml_records(data)
    return _nested(heads, [ln for doc in lines for ln in doc])


READERS = {".csv": read_csv, ".xlsx": read_xlsx, ".json": read_json, ".xml": read_xml}


def read_file(path: Path) -> list[SourceColumn]:
    """Columns of ``path``; the reader is chosen by extension."""
    reader = READERS.get(path.suffix.lower())
    if reader is None:
        raise ValueError(f"unsupported file type: {path.suffix}")
    return reader(path.read_bytes())
