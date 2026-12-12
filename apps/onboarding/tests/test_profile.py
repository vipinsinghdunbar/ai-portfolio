"""Profiler (P1-3): column statistics, formats, structure and levels.

Structure checks run on the dev and test layouts only; held-out layouts stay unseen.
"""

from __future__ import annotations

import time

import pytest
from onboarding.ingest.profile import date_format, profile_file, profile_values
from onboarding.synthetic.model import generate_invoices
from onboarding.synthetic.splits import SPLIT_OF
from onboarding.synthetic.templates import TEMPLATES, LayoutTemplate, render
from portfolio_evalkit.dataset import Split

SEEN = [t for t in TEMPLATES if SPLIT_OF[t.id] is not Split.HELDOUT]


def test_date_formats() -> None:
    assert date_format(["31-12-2026", "01-01-2027"]) == ("%d-%m-%Y", 1.0)
    assert date_format(["2026-12-31"]) == ("%Y-%m-%d", 1.0)
    assert date_format(["12/31/2026", "01/15/2027"]) == ("%m/%d/%Y", 1.0)
    pattern, conf = date_format(["05/06/2026"])  # day-first and month-first both parse
    assert pattern == "%d/%m/%Y"
    assert conf == 0.5
    assert date_format(["", " "]) == (None, 0.0)


def test_column_statistics() -> None:
    col = profile_values("Beløb", ["1.234,50", "", "10,00", "10,00", " "], "line", 1.0)
    assert col.kind == "decimal"
    assert col.format == {"decimal": ",", "thousands": "."}
    assert col.null_rate == 0.4
    assert col.distinct_count == 2
    assert col.examples == ["1.234,50", "10,00"]
    assert profile_values("x", [], "unknown", 0.0).null_rate == 1.0


@pytest.mark.parametrize("template", SEEN, ids=lambda t: t.id)
def test_structure_and_levels_on_seen_layouts(template: LayoutTemplate) -> None:
    prof = profile_file(render(template, generate_invoices(21, 6)), template.fmt)
    gold = template.gold_mapping()
    assert prof.structure == template.structure
    if template.structure == "flat":
        key = next(c["column"] for c in gold["columns"] if c["bt"] == "BT-1")
        assert prof.invoice_key == key
        assert prof.invoices == 6
    if template.structure == "records":
        assert prof.record_type_column == template.record_type_column
    levels = {c.name: c for c in prof.columns}
    for g in gold["columns"]:
        col = levels[g["column"]]
        if col.level_confidence >= 0.75:  # confident answers must be right
            assert col.level == g["level"], g["column"]
        else:  # anything else is shown to the user as "please confirm"
            assert col.level_confidence <= 0.5


def test_flat_file_without_repeating_key_is_unknown() -> None:
    csv = b"a;b\n1;x\n2;y\n3;z\n"
    prof = profile_file(csv, "csv")
    assert prof.structure == "flat"
    assert prof.invoice_key is None
    assert prof.structure_confidence == 0.0
    assert {c.level for c in prof.columns} == {"unknown"}


def test_records_column_that_is_always_empty_is_unknown() -> None:
    csv = b"T;Inv;Note;Qty\nH;1;;\nL;;;2\nL;;;3\nH;2;;\nL;;;1\n"
    prof = profile_file(csv, "csv")
    assert prof.structure == "records"
    levels = {c.name: c.level for c in prof.columns}
    assert levels == {"T": "unknown", "Inv": "header", "Note": "unknown", "Qty": "line"}
    assert prof.invoices == 2


def test_5000_rows_profile_in_under_10_seconds() -> None:
    template = next(t for t in TEMPLATES if t.id == "da-flat-semicolon")
    data = render(template, generate_invoices(5, 1700))
    assert data.count(b"\n") >= 5000
    start = time.perf_counter()
    prof = profile_file(data, "csv")
    elapsed = time.perf_counter() - start
    assert prof.rows >= 5000
    assert elapsed < 10, f"profiling took {elapsed:.1f}s"


def test_unknown_kind_is_refused() -> None:
    with pytest.raises(ValueError, match="cannot profile"):
        profile_file(b"", "pdf")
