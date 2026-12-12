"""Non-AI baseline mapper (technical design §6.2), also the fallback when the LLM is down.

score(column, term) = 0.5 x name similarity + 0.3 x type compatibility + 0.2 x value pattern.
Columns and terms are matched one-to-one per level with the Hungarian algorithm; pairs
scoring below the threshold stay unmapped.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Literal

import numpy as np
from pydantic import BaseModel, ConfigDict
from rapidfuzz import fuzz
from rapidfuzz.utils import default_process
from scipy.optimize import linear_sum_assignment  # type: ignore[import-untyped]

from onboarding.ai.synonyms import SYNONYMS
from onboarding.domain import BusinessTerm, load_catalogue, load_codelist

Kind = Literal["decimal", "integer", "date", "code", "identifier", "text", "empty"]
Level = Literal["header", "line", "unknown"]
WEIGHTS = (0.5, 0.3, 0.2)
THRESHOLD = 0.5
DATE_FORMATS = ("%Y-%m-%d", "%d-%m-%Y", "%d.%m.%Y", "%d/%m/%Y", "%m/%d/%Y", "%Y%m%d", "%d-%m-%y")

# Terms the baseline considers: every mandatory term plus commonly used optional ones.
COMMON_OPTIONAL = (
    "BT-9", "BT-10", "BT-13", "BT-22", "BT-31", "BT-35", "BT-37", "BT-38",
    "BT-48", "BT-50", "BT-52", "BT-53", "BT-110", "BT-126", "BT-146", "BT-152",
)  # fmt: skip
VAT_ID = re.compile(r"^[A-Z]{2}[0-9A-Z]{8,12}$")
NBSP = chr(0xA0)
PERCENT = re.compile(r"^\d{1,2}([.,]\d+)?\s?%?$")


class SourceColumn(BaseModel):
    """What the mapper knows about a column (the profiler P1-3 will produce these)."""

    model_config = ConfigDict(frozen=True)

    name: str
    examples: tuple[str, ...]
    level: Level = "unknown"
    kind: Kind | None = None

    @property
    def inferred_kind(self) -> Kind:
        return self.kind or infer_kind(self.examples)


def suggest_transform(term: BusinessTerm, column: SourceColumn) -> dict[str, Any] | None:
    """Parse hint for the pair, inferred from the column's values (dates and numbers only)."""
    vals = [v.strip() for v in column.examples if v and v.strip()]
    if not vals:
        return None
    if term.data_type == "Date":
        for f in DATE_FORMATS:
            if all(_parses(v, f) for v in vals):
                return {"parse_date": f}
        return None
    if term.data_type in {"Amount", "Quantity", "Percentage"}:
        return {"parse_decimal": detect_number_format(vals)}
    return None


def _parses(value: str, fmt: str) -> bool:
    try:
        datetime.strptime(value, fmt)
    except ValueError:
        return False
    return True


def detect_number_format(values: Sequence[str]) -> dict[str, str]:
    """Guess decimal mark and thousands separator from how separators appear in the values."""
    decimal = thousands = ""
    for v in values:
        s = v.lstrip("-").rstrip("%").strip()
        marks = [c for c in s if c in ".,"]
        if len(set(marks)) == 2:  # both used: the last one is the decimal mark
            decimal = marks[-1]
            thousands = "," if decimal == "." else "."
            break
        if len(marks) == 1:
            frac = s.rsplit(marks[0], 1)[1]
            if len(frac) != 3:  # 1, 2 or 4+ digits after a single mark: a decimal mark
                decimal = decimal or marks[0]
        elif len(marks) > 1:  # the same mark repeated: thousands separator
            thousands = thousands or marks[0]
    if not decimal:
        decimal = "," if thousands == "." else "."
    return {"decimal": decimal, "thousands": thousands}


class Candidate(BaseModel):
    """One scored (column, term) pair with its component scores, for review and the AI context."""

    column: str
    bt: str
    score: float
    name: float
    type: float
    pattern: float


class BaselineMapping(BaseModel):
    """The baseline's answer: chosen pairs, unmapped columns, and top-3 candidates per term."""

    mapped: list[Candidate]
    unmapped_columns: list[str]
    unmapped_mandatory: list[str]
    candidates: dict[str, list[Candidate]]


# ---- type inference ---------------------------------------------------------------------
def _is_decimal(v: str) -> bool:
    s = v.replace(" ", "").replace(NBSP, "")
    if not re.fullmatch(r"-?[\d.,]+", s) or not any(c.isdigit() for c in s):
        return False
    # last separator is the decimal mark when followed by 1-2 digits or by exactly 3 with both
    s = s.replace(",", ".") if s.count(",") == 1 and "." not in s else s.replace(",", "")
    try:
        Decimal(s)
    except InvalidOperation:
        return False
    return True


def _is_date(v: str) -> bool:
    for f in DATE_FORMATS:
        try:
            datetime.strptime(v, f)
        except ValueError:
            continue
        return True
    return False


def infer_kind(values: Sequence[str]) -> Kind:
    """Coarse type of a column from its non-empty example values."""
    vals = [v.strip() for v in values if v and v.strip()]
    if not vals:
        return "empty"
    if all(_is_date(v) for v in vals) and not all(v.isdigit() and len(v) < 8 for v in vals):
        return "date"
    if all(re.fullmatch(r"-?\d+", v) for v in vals):
        return "integer"
    if all(_is_decimal(v) for v in vals):
        return "decimal"
    if all(len(v) <= 6 and " " not in v for v in vals) and len(set(vals)) <= 20:
        return "code"  # short tokens from a small vocabulary: currencies, units, VAT codes
    if all(len(v) <= 40 and " " not in v for v in vals):
        return "identifier"
    return "text"


# ---- components -------------------------------------------------------------------------
TYPE_TABLE: dict[str, dict[Kind, float]] = {
    "Amount": {"decimal": 1.0, "integer": 0.7},
    "Quantity": {"decimal": 1.0, "integer": 1.0},
    "Percentage": {"decimal": 0.8, "integer": 0.9, "code": 0.5},
    "Date": {"date": 1.0, "integer": 0.3},
    "Code": {"code": 1.0, "identifier": 0.4, "integer": 0.4},
    "Identifier": {"identifier": 1.0, "code": 0.6, "integer": 0.7, "text": 0.3},
    "Text": {"text": 1.0, "identifier": 0.5, "code": 0.4},
}


def type_score(term: BusinessTerm, kind: Kind) -> float:
    """How well a column kind fits the term's data type (0..1)."""
    return TYPE_TABLE.get(term.data_type, {}).get(kind, 0.0)


def name_score(term: BusinessTerm, column: str) -> float:
    """Best token-set similarity of the header against the term name and its synonyms (0..1)."""
    names = (term.name, *SYNONYMS.get(term.id, ()))
    col = default_process(column)
    return max(fuzz.token_set_ratio(col, default_process(n)) for n in names) / 100


def pattern_score(term: BusinessTerm, examples: Sequence[str]) -> float:
    """Share of example values that look right for the term (0..1); 0 when no rule applies."""
    vals = [v.strip() for v in examples if v and v.strip()]
    if not vals:
        return 0.0
    checks = {
        "BT-5": lambda v: v in load_codelist("ISO4217"),
        "BT-6": lambda v: v in load_codelist("ISO4217"),
        "BT-31": lambda v: bool(VAT_ID.match(v)),
        "BT-48": lambda v: bool(VAT_ID.match(v)),
        "BT-40": lambda v: v in load_codelist("ISO3166"),
        "BT-55": lambda v: v in load_codelist("ISO3166"),
        "BT-130": lambda v: v in load_codelist("UNECERec20"),
        "BT-151": lambda v: v in load_codelist("UNCL5305"),
        "BT-152": lambda v: bool(PERCENT.match(v)),
        "BT-3": lambda v: v in load_codelist("UNCL1001-inv"),
    }
    check = checks.get(term.id)
    if check is None:
        return 0.0
    return sum(1 for v in vals if check(v)) / len(vals)


def score(term: BusinessTerm, column: SourceColumn) -> Candidate:
    n = name_score(term, column.name)
    t = type_score(term, column.inferred_kind)
    p = pattern_score(term, column.examples)
    total = WEIGHTS[0] * n + WEIGHTS[1] * t + WEIGHTS[2] * p
    return Candidate(column=column.name, bt=term.id, score=total, name=n, type=t, pattern=p)


def _term_level(term: BusinessTerm) -> Level:
    return "line" if any("/cac:InvoiceLine/" in x for x in term.xpaths) else "header"


def candidate_terms() -> list[BusinessTerm]:
    cat = load_catalogue()
    wanted = {t.id for t in cat.mandatory} | set(COMMON_OPTIONAL)
    return [t for t in cat.terms if t.id in wanted and t.data_type]


def map_columns(
    columns: Sequence[SourceColumn], *, threshold: float = THRESHOLD
) -> BaselineMapping:
    """Assign each column at most one term and each term at most one column, per level."""
    terms = candidate_terms()
    candidates: dict[str, list[Candidate]] = {}
    mapped: list[Candidate] = []
    for level in ("header", "line"):
        lvl_terms = [t for t in terms if _term_level(t) == level]
        lvl_cols = [c for c in columns if c.level in (level, "unknown")]
        if not lvl_terms or not lvl_cols:
            continue
        matrix = [[score(t, c) for c in lvl_cols] for t in lvl_terms]
        for t, row in zip(lvl_terms, matrix, strict=True):
            candidates[t.id] = sorted(row, key=lambda x: -x.score)[:3]
        cost = -np.array([[cand.score for cand in row] for row in matrix])
        rows, cols = linear_sum_assignment(cost)
        mapped += [
            matrix[r][c] for r, c in zip(rows, cols, strict=True) if matrix[r][c].score >= threshold
        ]
    # a column of unknown level may have been taken on both levels: keep the better pair
    best: dict[str, Candidate] = {}
    for cand in mapped:
        if cand.column not in best or cand.score > best[cand.column].score:
            best[cand.column] = cand
    chosen = sorted(best.values(), key=lambda x: [c.name for c in columns].index(x.column))
    taken_cols = {c.column for c in chosen}
    taken_terms = {c.bt for c in chosen}
    return BaselineMapping(
        mapped=chosen,
        unmapped_columns=[c.name for c in columns if c.name not in taken_cols],
        unmapped_mandatory=[t.id for t in terms if t.mandatory and t.id not in taken_terms],
        candidates=candidates,
    )
