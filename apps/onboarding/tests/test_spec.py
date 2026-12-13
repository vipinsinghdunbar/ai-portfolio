"""MappingSpec and the transformation allow-list (P1-4), with Hypothesis property tests."""

from __future__ import annotations

import contextlib
import time
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from onboarding.domain import transforms as tx
from onboarding.domain.money import money, quantize
from onboarding.domain.spec import (
    ALLOWED_FUNCTIONS,
    SCHEMA_PATH,
    MappingSpec,
    TermMapping,
    apply,
    schema_json,
)
from pydantic import TypeAdapter, ValidationError

NBSP = chr(0xA0)

DESIGN_EXAMPLE: dict[str, Any] = {
    "spec_version": "1.0",
    "source": {
        "format": "csv",
        "encoding": "utf-8",
        "delimiter": ";",
        "decimal_separator": ",",
        "thousands_separator": ".",
        "invoice_key": ["Fakturanr"],
        "line_selector": {"mode": "rows_per_line"},
        "document_type_rule": {
            "if": {"field": "Beløb total", "lt": 0},
            "then": "381",
            "else": "380",
        },
    },
    "terms": [
        {
            "bt": "BT-1",
            "source": "Fakturanr",
            "transforms": [{"fn": "trim"}],
            "level": "header",
            "confidence": 0.97,
            "rationale": "Danish for invoice number.",
            "evidence": ["10023", "10024", "10025"],
        },
        {
            "bt": "BT-2",
            "source": "Dato",
            "transforms": [{"fn": "parse_date", "args": {"format": "%d.%m.%Y"}}],
            "level": "header",
            "confidence": 0.93,
        },
        {
            "bt": "BT-151",
            "source": "Momskode",
            "transforms": [{"fn": "map_code", "args": {"table": {"25": "S", "0": "Z"}}}],
            "level": "line",
            "confidence": 0.71,
        },
    ],
    "constants": {
        "BT-24": "urn:cen.eu:en16931:2017#compliant#urn:fdc:peppol.eu:2017:poacc:billing:3.0"
    },
    "unmapped_mandatory": [{"bt": "BT-49", "reason": "No buyer endpoint", "options": ["constant"]}],
}


def _spec(**term: Any) -> dict[str, Any]:
    base = {"bt": "BT-1", "source": "Nr", "level": "header"}
    return {**DESIGN_EXAMPLE, "terms": [{**base, **term}]}


def test_design_example_validates_and_lists_its_columns() -> None:
    spec = MappingSpec.model_validate(DESIGN_EXAMPLE)
    assert spec.source_columns() == {"Fakturanr", "Dato", "Momskode"}
    assert spec.source.document_type_rule is not None


def test_published_schema_is_current_and_enforces_the_allow_list() -> None:
    assert SCHEMA_PATH.read_text(encoding="utf-8") == schema_json()
    text = schema_json()
    for fn in ALLOWED_FUNCTIONS:
        assert f'"{fn}"' in text
    assert "eval" not in ALLOWED_FUNCTIONS


@pytest.mark.parametrize(
    ("term", "message"),
    [
        ({"transforms": [{"fn": "eval", "args": {"code": "1"}}]}, "eval"),
        ({"transforms": [{"fn": "trim", "args": {"x": 1}}]}, "Extra inputs"),
        ({"bt": "BT-999"}, "not in the Peppol BIS catalogue"),
        ({"bt": "BT-131", "level": "header"}, "line-level term"),
        ({"source": None}, "exactly one of source or constant"),
        ({"constant": "X"}, "exactly one of source or constant"),
        ({"rationale": "word " * 41}, "40 words"),
        ({"transforms": [{"fn": "parse_date", "args": {"format": "%H:%M"}}]}, "not allowed"),
        (
            {
                "transforms": [
                    {
                        "fn": "parse_decimal",
                        "args": {"decimal_separator": ",", "thousands_separator": ","},
                    }
                ]
            },
            "must differ",
        ),
        (
            {"transforms": [{"fn": "regex_extract", "args": {"pattern": "(a+)+$"}}]},
            "nested quantifiers",
        ),
        (
            {"transforms": [{"fn": "regex_extract", "args": {"pattern": r"(a)\1"}}]},
            "back-references",
        ),
        ({"transforms": [{"fn": "regex_extract", "args": {"pattern": "a" * 201}}]}, "at most 200"),
        (
            {"transforms": [{"fn": "regex_extract", "args": {"pattern": "(unclosed"}}]},
            "invalid regex",
        ),
        ({"transforms": [{"fn": "round", "args": {"dp": 9}}]}, "less than or equal"),
    ],
)
def test_invalid_specs_are_rejected(term: dict[str, Any], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        MappingSpec.model_validate(_spec(**term))


def test_term_mapped_twice_is_rejected_unless_repeatable() -> None:
    twice = {**DESIGN_EXAMPLE, "terms": [*DESIGN_EXAMPLE["terms"], DESIGN_EXAMPLE["terms"][0]]}
    with pytest.raises(ValidationError, match="mapped twice"):
        MappingSpec.model_validate(twice)


def test_unknown_constant_term_is_rejected() -> None:
    with pytest.raises(ValidationError, match="BT-998"):
        MappingSpec.model_validate({**DESIGN_EXAMPLE, "constants": {"BT-998": "x"}})


def _chain(steps: list[dict[str, Any]]) -> TermMapping:
    return TermMapping.model_validate(
        {"bt": "BT-1", "source": "A", "level": "header", "transforms": steps}
    )


ROW = {"A": " a-12 ", "B": "Street 1", "C": "", "D": "2800"}


@pytest.mark.parametrize(
    ("steps", "value", "expected"),
    [
        ([{"fn": "trim"}, {"fn": "upper"}], " ab ", "AB"),
        (
            [{"fn": "parse_decimal", "args": {"decimal_separator": ","}}, {"fn": "negate"}],
            "10,5",
            Decimal("-10.5"),
        ),
        (
            [
                {"fn": "parse_decimal", "args": {"decimal_separator": "."}},
                {"fn": "round", "args": {"dp": 2}},
            ],
            "2.345",
            Decimal("2.35"),
        ),
        ([{"fn": "map_code", "args": {"table": {"stk": "C62"}, "default": "H87"}}], "kg", "H87"),
        ([{"fn": "lookup", "args": {"table": {"DK": "Denmark"}}}], "DK", "Denmark"),
        (
            [{"fn": "concat", "args": {"sources": ["C", "D"], "separator": ", "}}],
            "Street",
            "Street, 2800",
        ),
        ([{"fn": "split", "args": {"separator": "-", "index": 1}}], "a-12", "12"),
        ([{"fn": "default", "args": {"value": "N/A"}}], " ", "N/A"),
        ([{"fn": "coalesce", "args": {"sources": ["C", "B"]}}], "", "Street 1"),
        ([{"fn": "regex_extract", "args": {"pattern": r"(\d+)", "group": 1}}], "a-12", "12"),
        ([{"fn": "parse_date", "args": {"format": "%d-%m-%Y"}}], "31-12-2026", date(2026, 12, 31)),
    ],
)
def test_transform_chains(steps: list[dict[str, Any]], value: str, expected: object) -> None:
    assert apply(_chain(steps).transforms, value, ROW) == expected


@pytest.mark.parametrize(
    ("steps", "value", "fn"),
    [
        ([{"fn": "map_code", "args": {"table": {"stk": "C62"}}}], "kg", "map_code"),
        ([{"fn": "lookup", "args": {"table": {}}}], "x", "lookup"),
        ([{"fn": "negate"}], "1", "negate"),
        ([{"fn": "round", "args": {"dp": 1}}], "1", "round"),
        ([{"fn": "split", "args": {"separator": "-", "index": 3}}], "a-b", "split"),
        ([{"fn": "regex_extract", "args": {"pattern": r"\d+"}}], "abc", "regex_extract"),
        ([{"fn": "regex_extract", "args": {"pattern": r"\d+", "group": 2}}], "1", "regex_extract"),
        ([{"fn": "parse_date", "args": {"format": "%d-%m-%Y"}}], "2026-12-31", "parse_date"),
        ([{"fn": "parse_decimal", "args": {"decimal_separator": ","}}], "1.2.3", "parse_decimal"),
        (
            [{"fn": "parse_date", "args": {"format": "%d-%m-%Y"}}, {"fn": "trim"}],
            "01-01-2026",
            "trim",
        ),
        ([{"fn": "trim"}], "x" * 1001, "trim"),
    ],
)
def test_transform_errors_name_the_function(
    steps: list[dict[str, Any]], value: str, fn: str
) -> None:
    with pytest.raises(tx.TransformError) as err:
        apply(_chain(steps).transforms, value, ROW)
    assert err.value.fn == fn


def test_regex_runtime_timeout_guard() -> None:
    start = time.perf_counter()
    with pytest.raises(tx.TransformError, match="too long"):
        tx.regex_extract("a" * 900 + "!", r"(\w+\s?)*$")  # bypasses the schema check on purpose
    assert time.perf_counter() - start < 1.0


def test_money_rounds_half_up() -> None:
    assert money(Decimal("2.345")) == Decimal("2.35")
    assert money(Decimal("-2.345")) == Decimal("-2.35")
    assert quantize(Decimal("1.5"), 0) == Decimal("2")


# ---- property tests ---------------------------------------------------------------------

SEPARATORS = [(",", ""), (",", "."), (",", " "), (".", ""), (".", ","), (".", "'"), (",", NBSP)]


def _format(value: Decimal, decimal_sep: str, thousands_sep: str, group: bool) -> str:
    sign = "-" if value < 0 else ""
    whole, _, frac = f"{abs(value):.2f}".partition(".")
    if thousands_sep and group:
        parts: list[str] = []
        while len(whole) > 3:
            parts.insert(0, whole[-3:])
            whole = whole[:-3]
        whole = thousands_sep.join([whole, *parts])
    return f"{sign}{whole}{decimal_sep}{frac}"


@settings(max_examples=300, deadline=None)
@given(
    value=st.decimals(
        min_value=-(10**9), max_value=10**9, places=2, allow_nan=False, allow_infinity=False
    ),
    seps=st.sampled_from(SEPARATORS),
    group=st.booleans(),
)
def test_parse_decimal_round_trips(value: Decimal, seps: tuple[str, str], group: bool) -> None:
    decimal_sep, thousands_sep = seps
    text = _format(value, decimal_sep, thousands_sep, group)
    assert tx.parse_decimal(text, decimal_sep, thousands_sep) == value


@settings(max_examples=300, deadline=None)
@given(
    text=st.text(alphabet="0123456789,.- '" + NBSP + "abc", max_size=20),
    seps=st.sampled_from(SEPARATORS),
)
def test_parse_decimal_never_guesses(text: str, seps: tuple[str, str]) -> None:
    decimal_sep, thousands_sep = seps
    try:
        result = tx.parse_decimal(text, decimal_sep, thousands_sep)
    except tx.TransformError:
        return
    # Whatever parsed must re-format to the same digits once separators are normalised.
    canonical = text.strip().replace(thousands_sep, "") if thousands_sep else text.strip()
    assert Decimal(canonical.replace(decimal_sep, ".")) == result


@settings(max_examples=200, deadline=None)
@given(
    day=st.dates(min_value=date(1950, 1, 1), max_value=date(2099, 12, 31)),
    fmt=st.sampled_from(
        ["%d-%m-%Y", "%d.%m.%Y", "%d/%m/%Y", "%Y-%m-%d", "%Y%m%d", "%m/%d/%Y", "%d. %b %Y"]
    ),
)
def test_parse_date_round_trips(day: date, fmt: str) -> None:
    tx.check_date_format(fmt)
    assert tx.parse_date(day.strftime(fmt), fmt) == day


@settings(max_examples=100, deadline=None)
@given(text=st.text(max_size=1000))
def test_regex_extract_is_bounded(text: str) -> None:
    start = time.perf_counter()
    with contextlib.suppress(tx.TransformError):
        tx.regex_extract(text, r"(\d+)-(\d+)", 1)
    assert time.perf_counter() - start < 0.5


def test_type_adapter_rejects_unknown_fn_quickly() -> None:
    from onboarding.domain.spec import Transform

    with pytest.raises(ValidationError):
        TypeAdapter(Transform).validate_python({"fn": "os.system"})
