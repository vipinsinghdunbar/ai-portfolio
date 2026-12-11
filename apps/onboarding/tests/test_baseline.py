"""Baseline mapper (P1-B1): each scoring component, the assignment, and synthetic layouts."""

from __future__ import annotations

import csv
import io

import pytest
from onboarding.ai.baseline import (
    THRESHOLD,
    WEIGHTS,
    SourceColumn,
    infer_kind,
    map_columns,
    name_score,
    pattern_score,
    score,
    type_score,
)
from onboarding.domain import load_catalogue
from onboarding.synthetic import TEMPLATES, generate_invoices, render

CAT = load_catalogue()


@pytest.mark.parametrize(
    ("values", "kind"),
    [
        (["21-04-2026", "30-04-2026"], "date"),
        (["20260421"], "date"),
        (["1", "2", "3"], "integer"),
        (["1904,07", "13.804,51"], "decimal"),
        (["2,261.14", "-15.5"], "decimal"),
        (["DKK", "DKK", "DKK", "DKK"], "code"),
        (["INV-200-1000", "INV-200-1001", "INV-200-1001"], "identifier"),
        (["DK27187689"], "identifier"),
        (["pcs", "hours", "kg"], "code"),
        (["Freight, domestic", "Coffee beans 1 kg"], "text"),
        (["", " "], "empty"),
    ],
)
def test_infer_kind(values: list[str], kind: str) -> None:
    assert infer_kind(values) == kind


def test_name_score_uses_synonyms_in_both_languages() -> None:
    bt1 = CAT.get("BT-1")
    assert name_score(bt1, "Fakturanummer") == 1.0
    assert name_score(bt1, "Invoice No") == 1.0
    assert name_score(bt1, "Colour") < 0.5


def test_type_score_table() -> None:
    assert type_score(CAT.get("BT-131"), "decimal") == 1.0
    assert type_score(CAT.get("BT-131"), "text") == 0.0
    assert type_score(CAT.get("BT-2"), "date") == 1.0
    assert type_score(CAT.get("BT-153"), "text") == 1.0


def test_pattern_score() -> None:
    assert pattern_score(CAT.get("BT-5"), ["DKK", "EUR"]) == 1.0
    assert pattern_score(CAT.get("BT-5"), ["DKK", "kroner"]) == 0.5
    assert pattern_score(CAT.get("BT-48"), ["DK12345678"]) == 1.0
    assert pattern_score(CAT.get("BT-151"), ["S", "Z", "I25"]) == pytest.approx(2 / 3)
    assert pattern_score(CAT.get("BT-153"), ["anything"]) == 0.0  # no rule for free text
    assert pattern_score(CAT.get("BT-5"), []) == 0.0


def test_score_is_the_weighted_sum() -> None:
    col = SourceColumn(name="Valuta", examples=("DKK",), level="header")
    c = score(CAT.get("BT-5"), col)
    assert c.score == pytest.approx(
        WEIGHTS[0] * c.name + WEIGHTS[1] * c.type + WEIGHTS[2] * c.pattern
    )
    assert c.score == pytest.approx(1.0)


def test_assignment_is_one_to_one_and_thresholded() -> None:
    cols = [
        SourceColumn(name="Amount", examples=("10.00", "20.00"), level="line"),
        SourceColumn(name="Line Amount", examples=("10.00", "20.00"), level="line"),
        SourceColumn(name="Zzqx", examples=("foo bar", "baz qux"), level="line"),
    ]
    m = map_columns(cols)
    assert len({c.bt for c in m.mapped}) == len(m.mapped)
    assert len({c.column for c in m.mapped}) == len(m.mapped)
    assert "Zzqx" in m.unmapped_columns
    assert all(c.score >= THRESHOLD for c in m.mapped)
    assert len(m.candidates["BT-131"]) <= 3


def test_level_keeps_header_terms_off_line_columns() -> None:
    m = map_columns([SourceColumn(name="Due Date", examples=("2026-01-01",), level="line")])
    assert all(c.bt != "BT-9" for c in m.mapped)


def _columns(template_id: str) -> tuple[list[SourceColumn], dict[str, str]]:
    t = next(x for x in TEMPLATES if x.id == template_id)
    gold = t.gold_mapping()
    text = render(t, generate_invoices(11, 6)).decode(t.encoding)
    rows = list(csv.reader(io.StringIO("\n".join(text.splitlines()[1:])), delimiter=t.delimiter))
    header, body = rows[0], rows[1:]
    level = {c["column"]: c["level"] for c in gold["columns"]}
    cols = [
        SourceColumn(name=h, examples=tuple(r[i] for r in body), level=level[h])
        for i, h in enumerate(header)
    ]
    return cols, {c["column"]: c["bt"] for c in gold["columns"]}


@pytest.mark.parametrize("template_id", ["en-flat-comma", "da-flat-semicolon"])
def test_obvious_columns_on_synthetic_layouts(template_id: str) -> None:
    """Functional check only; mapping accuracy is measured by the evaluation runner (P1-E1)."""
    cols, truth = _columns(template_id)
    got = {c.column: c.bt for c in map_columns(cols).mapped}
    for bt in ("BT-1", "BT-2", "BT-5", "BT-129", "BT-153"):
        column = next(col for col, b in truth.items() if b == bt)
        assert got.get(column) == bt, (bt, column, got.get(column))
