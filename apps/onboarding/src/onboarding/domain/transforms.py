"""Allow-listed transformations a MappingSpec may use (PRD E9-S1). No other code ever runs.

Each transform is a small pure function of ``(value, row)``: ``value`` is the output of the
previous step (initially the source cell as text) and ``row`` gives read-only access to other
columns, for ``concat`` and ``coalesce``. Failures raise :class:`TransformError`, so a bad
cell becomes a reported issue, never a silently wrong invoice.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

import regex

from onboarding.domain.money import quantize

Value = str | Decimal | date | None

REGEX_MAX_LEN = 200
REGEX_TIMEOUT_S = 0.05
MAX_INPUT = 1000
DATE_DIRECTIVES = re.compile(r"^(?:%[dmyYbB]|[-./ ,])+$")
DECIMAL_MARKS = frozenset({",", "."})
THOUSANDS_MARKS = frozenset({"", ".", ",", " ", "'", "\u00a0"})
# Nested quantifiers such as (a+)+ or (a*)* are the classic catastrophic-backtracking shape.
_NESTED_QUANTIFIER = re.compile(r"\([^()]*[+*}][^()]*\)\s*[+*{]")
_BACKREF = re.compile(r"\\[1-9]|\(\?P=|\\k<")


class TransformError(ValueError):
    """A transform could not handle a value; the message is shown to the user."""

    def __init__(self, fn: str, message: str) -> None:
        super().__init__(f"{fn}: {message}")
        self.fn = fn


def _text(fn: str, value: Value) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise TransformError(fn, f"expects text, got {type(value).__name__}")
    if len(value) > MAX_INPUT:
        raise TransformError(fn, f"value longer than {MAX_INPUT} characters")
    return value


def _number(fn: str, value: Value) -> Decimal:
    if not isinstance(value, Decimal):
        raise TransformError(fn, "expects a number; add parse_decimal first")
    return value


def check_date_format(fmt: str) -> str:
    """Only day, month, year and month-name directives with simple separators."""
    if not DATE_DIRECTIVES.match(fmt) or "%" not in fmt:
        raise ValueError(f"date format {fmt!r} is not allowed")
    return fmt


def check_regex(pattern: str) -> str:
    """Length cap, compiles, no back-references and no nested quantifiers."""
    if len(pattern) > REGEX_MAX_LEN:
        raise ValueError(f"regex longer than {REGEX_MAX_LEN} characters")
    if _BACKREF.search(pattern):
        raise ValueError("regex back-references are not allowed")
    if _NESTED_QUANTIFIER.search(pattern):
        raise ValueError("nested quantifiers such as (a+)+ are not allowed")
    try:
        regex.compile(pattern)
    except regex.error as exc:
        raise ValueError(f"invalid regex: {exc}") from exc
    return pattern


def trim(value: Value) -> Value:
    return _text("trim", value).strip()


def upper(value: Value) -> Value:
    return _text("upper", value).upper()


def parse_date(value: Value, fmt: str) -> date:
    text = _text("parse_date", value).strip()
    try:
        return datetime.strptime(text, fmt).date()
    except ValueError as exc:
        raise TransformError("parse_date", f"{text!r} does not match {fmt}") from exc


def _decimal_pattern(decimal_sep: str, thousands_sep: str) -> re.Pattern[str]:
    d = re.escape(decimal_sep)
    if thousands_sep:
        t = re.escape(thousands_sep)
        whole = rf"(?:\d{{1,3}}(?:{t}\d{{3}})+|\d+)"
    else:
        whole = r"\d+"
    return re.compile(rf"^[+-]?{whole}(?:{d}\d+)?$")


def parse_decimal(value: Value, decimal_sep: str, thousands_sep: str = "") -> Decimal:
    """Strict: digit groups must be well formed, so ``1,234`` with a comma decimal mark is
    1.234 and ``1.23.4`` is an error rather than a guess."""
    text = _text("parse_decimal", value).strip()
    if not _decimal_pattern(decimal_sep, thousands_sep).match(text):
        raise TransformError(
            "parse_decimal", f"{text!r} is not a number with decimal {decimal_sep!r}"
        )
    plain = text.replace(thousands_sep, "") if thousands_sep else text
    try:
        return Decimal(plain.replace(decimal_sep, "."))
    except InvalidOperation as exc:  # pragma: no cover - the pattern already excludes this
        raise TransformError("parse_decimal", f"{text!r} is not a number") from exc


def map_code(value: Value, table: Mapping[str, str], default: str | None = None) -> str:
    key = _text("map_code", value).strip()
    if key in table:
        return table[key]
    if default is not None:
        return default
    raise TransformError("map_code", f"no mapping for {key!r}")


def lookup(value: Value, table: Mapping[str, str]) -> str:
    key = _text("lookup", value).strip()
    if key not in table:
        raise TransformError("lookup", f"{key!r} not found")
    return table[key]


def concat(value: Value, row: Mapping[str, str], sources: list[str], separator: str) -> str:
    parts = [_text("concat", value).strip()] + [row.get(s, "").strip() for s in sources]
    return separator.join(p for p in parts if p)


def split(value: Value, separator: str, index: int) -> str:
    parts = _text("split", value).split(separator)
    try:
        return parts[index].strip()
    except IndexError as exc:
        raise TransformError("split", f"no part {index} after splitting on {separator!r}") from exc


def default(value: Value, fallback: str) -> Value:
    if value is None or (isinstance(value, str) and not value.strip()):
        return fallback
    return value


def round_dp(value: Value, dp: int) -> Decimal:
    return quantize(_number("round", value), dp)


def negate(value: Value) -> Decimal:
    return -_number("negate", value)


def coalesce(value: Value, row: Mapping[str, str], sources: list[str]) -> Value:
    if value is not None and not (isinstance(value, str) and not value.strip()):
        return value
    return next((row[s] for s in sources if row.get(s, "").strip()), "")


def regex_extract(value: Value, pattern: str, group: int = 0) -> str:
    text = _text("regex_extract", value)
    try:
        m = regex.search(pattern, text, timeout=REGEX_TIMEOUT_S)
    except TimeoutError as exc:
        raise TransformError("regex_extract", "pattern took too long on this value") from exc
    if m is None:
        raise TransformError("regex_extract", f"no match in {text!r}")
    try:
        return str(m.group(group))
    except IndexError as exc:
        raise TransformError("regex_extract", f"pattern has no group {group}") from exc
