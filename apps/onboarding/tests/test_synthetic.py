"""Synthetic partner generator (P1-D2): coverage, markers, determinism, correct gold mappings."""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from defusedxml import ElementTree as SafeET
from onboarding.domain import load_catalogue
from onboarding.synthetic import TEMPLATES, LayoutTemplate, generate_invoices, render
from onboarding.synthetic.__main__ import write_dataset
from onboarding.synthetic.model import _CVR_WEIGHTS, CanonicalInvoice
from onboarding.synthetic.templates import FIELDS, MARKER
from openpyxl import load_workbook

INVOICES = generate_invoices(seed=42, count=12)


def test_template_coverage() -> None:
    ids = [t.id for t in TEMPLATES]
    assert len(ids) >= 20
    assert len(set(ids)) == len(ids)
    assert {t.fmt for t in TEMPLATES} == {"csv", "xlsx", "xml", "json"}
    assert {t.structure for t in TEMPLATES} == {"flat", "records", "wide", "nested"}
    families = {t.family for t in TEMPLATES}
    for f in ("economic-like", "dynamics-like", "sap-like", "navision-like"):
        assert f in families
    csvs = [t for t in TEMPLATES if t.fmt == "csv"]
    assert len({t.delimiter for t in csvs}) >= 4
    assert len({t.encoding for t in TEMPLATES}) >= 3
    assert {t.decimal for t in TEMPLATES} == {",", "."}
    assert len({t.date_format for t in TEMPLATES}) >= 5
    assert {t.vat_style for t in TEMPLATES} == {"category", "percent", "code_map"}
    assert {t.credit_style for t in TEMPLATES} == {"negative", "type_column"}


def test_invoice_mix_and_arithmetic() -> None:
    invs = generate_invoices(seed=3, count=60)
    assert any(i.type_code == "381" for i in invs)
    assert any(i.reverse_charge for i in invs)
    for inv in invs:
        assert inv.total_gross == inv.total_net + inv.total_vat
        assert inv.total_net == sum(ln.net for ln in inv.lines)
        if inv.reverse_charge:
            assert inv.total_vat == 0
            assert inv.buyer.country != inv.seller.country
        assert "Synthetic" in inv.seller.name


def test_danish_vat_numbers_cannot_be_real() -> None:
    for inv in generate_invoices(seed=9, count=40):
        for party in (inv.seller, inv.buyer):
            if party.country == "DK":
                digits = [int(c) for c in party.vat_id[2:]]
                assert sum(d * w for d, w in zip(digits, _CVR_WEIGHTS, strict=True)) % 11 != 0


@pytest.mark.parametrize("t", TEMPLATES, ids=lambda t: t.id)
def test_every_file_is_marked_synthetic(t: LayoutTemplate) -> None:
    data = render(t, INVOICES[:3])
    if t.fmt == "xlsx":
        wb = load_workbook(io.BytesIO(data))
        assert wb.properties.title == "SYNTHETIC"
        assert wb["README"]["A1"].value == MARKER
    else:
        assert MARKER in data.decode(t.encoding)


@pytest.mark.parametrize("t", TEMPLATES, ids=lambda t: t.id)
def test_rendering_is_seedable(t: LayoutTemplate) -> None:
    a = render(t, generate_invoices(5, 4))
    b = render(t, generate_invoices(5, 4))
    c = render(t, generate_invoices(6, 4))
    if t.fmt == "xlsx":
        a_rows, b_rows, c_rows = (_xlsx_rows(x) for x in (a, b, c))
        assert a_rows == b_rows != c_rows
    else:
        assert a == b != c


def test_gold_mappings_are_drafts_on_real_terms() -> None:
    cat = load_catalogue()
    for t in TEMPLATES:
        gold = t.gold_mapping()
        assert gold["labels_status"] == "draft"
        assert gold["synthetic"] is True
        terms = [c["bt"] for c in gold["columns"]] + [d["bt"] for d in gold["derived"]]
        for bt in terms:
            cat.get(bt)  # raises if unknown
        # every mandatory term the generator models is either a column or a derivation
        modelled = {bt for bt, _, _ in FIELDS.values()}
        mandatory = {m.id for m in cat.mandatory} & modelled
        assert mandatory <= set(terms), (t.id, mandatory - set(terms))


# ---- round trip: read each file with ONLY its gold mapping, recover the canonical values ----
def _xlsx_rows(data: bytes) -> list[list[str]]:
    ws = load_workbook(io.BytesIO(data))["Invoices"]
    return [["" if v is None else str(v) for v in row] for row in ws.iter_rows(values_only=True)]


def _parse_decimal(text: str, hint: dict[str, Any]) -> Decimal:
    if hint["parse_decimal"]["thousands"]:
        text = text.replace(hint["parse_decimal"]["thousands"], "")
    return Decimal(text.replace(hint["parse_decimal"]["decimal"], "."))


def _records(t: LayoutTemplate, data: bytes, gold: dict[str, Any]) -> list[dict[str, Any]]:
    """Return one dict per invoice: header columns plus a 'lines' list of line-column dicts."""
    by_level = {c["column"]: c["level"] for c in gold["columns"]}
    if t.fmt in {"csv", "xlsx"}:
        if t.fmt == "csv":
            text = data.decode(gold["parse"]["encoding"])
            lines = text.splitlines()[gold["parse"]["preamble_lines"] :]
            rows = list(csv.reader(lines, delimiter=gold["parse"]["delimiter"]))
        else:
            rows = _xlsx_rows(data)
        header, body = rows[0], rows[1:]
        dicts = [dict(zip(header, r, strict=True)) for r in body]
        if t.structure == "flat":
            docs: dict[str, dict[str, Any]] = {}
            key = next(c["column"] for c in gold["columns"] if c["bt"] == "BT-1")
            for d in dicts:
                doc = docs.setdefault(
                    d[key], {k: v for k, v in d.items() if by_level[k] == "header"} | {"lines": []}
                )
                doc["lines"].append({k: v for k, v in d.items() if by_level[k] == "line"})
            return list(docs.values())
        if t.structure == "records":
            rt = gold["parse"]["record_type_column"]
            out: list[dict[str, Any]] = []
            for d in dicts:
                if d[rt] == "H":
                    out.append({k: v for k, v in d.items() if by_level.get(k) == "header"})
                    out[-1]["lines"] = []
                else:
                    out[-1]["lines"].append(
                        {k: v for k, v in d.items() if by_level.get(k) == "line"}
                    )
            return out
        # wide: line columns carry " <n>" suffixes
        line_cols = [c["column"] for c in gold["columns"] if c["level"] == "line"]
        out = []
        for d in dicts:
            doc = {k: d[k] for k in d if by_level.get(k) == "header"} | {"lines": []}
            n = 1
            while f"{line_cols[0]} {n}" in d and d[f"{line_cols[0]} {n}"]:
                doc["lines"].append({c: d[f"{c} {n}"] for c in line_cols})
                n += 1
            out.append(doc)
        return out
    if t.fmt == "json":
        docs_json = json.loads(data)["documents"]
        return [d for d in docs_json]
    root = SafeET.fromstring(data)
    known = {c["column"] for c in gold["columns"]}  # XML gold columns are element names
    out = []
    for doc_el in root.findall("Document"):
        doc = {c.tag: c.text or "" for c in doc_el if c.tag != "Lines"}
        assert set(doc) <= known
        lines_el = doc_el.find("Lines")
        assert lines_el is not None
        doc["lines"] = [{c.tag: c.text or "" for c in line} for line in lines_el]
        out.append(doc)
    return out


@pytest.mark.parametrize("t", TEMPLATES, ids=lambda t: t.id)
def test_gold_mapping_recovers_canonical_values(t: LayoutTemplate) -> None:
    _check_round_trip(t, t.gold_mapping())


def test_round_trip_check_catches_a_wrong_gold_mapping() -> None:
    t = next(x for x in TEMPLATES if x.id == "da-flat-cp1252")
    gold = t.gold_mapping()
    for c in gold["columns"]:
        if c["bt"] == "BT-2":
            c["transform"]["parse_date"] = "%m.%d.%Y"  # swapped day and month
    with pytest.raises((AssertionError, ValueError)):
        _check_round_trip(t, gold)


def _check_round_trip(t: LayoutTemplate, gold: dict[str, Any]) -> None:
    docs = _records(t, render(t, INVOICES), gold)
    assert len(docs) == len(INVOICES)
    col = {c["bt"]: c for c in gold["columns"]}
    for doc, inv in zip(docs, INVOICES, strict=True):
        assert _value(doc, col["BT-1"]) == inv.number
        assert _value(doc, col["BT-2"]) == inv.issue_date
        if "BT-9" in col:
            assert _value(doc, col["BT-9"]) == inv.due_date
        assert len(doc["lines"]) == len(inv.lines)
        for got, ln in zip(doc["lines"], inv.lines, strict=True):
            net = _value(got, col["BT-131"])
            credit = _is_credit(doc, col, net, inv)
            assert abs(net) == ln.net
            assert credit == (inv.type_code == "381")
            assert abs(_value(got, col["BT-129"])) == ln.quantity
            assert _value(got, col["BT-130"]) == ln.unit
            if "BT-151" in col:
                assert _value(got, col["BT-151"]) == ln.vat_category
        if "BT-112" in col:
            assert abs(_value(doc, col["BT-112"])) == inv.total_gross


def _value(row: dict[str, Any], c: dict[str, Any]) -> Any:
    text = row[c["column"]]
    tr = c.get("transform", {})
    if "parse_date" in tr:
        return datetime.strptime(text, tr["parse_date"]).date()
    if "parse_decimal" in tr:
        return _parse_decimal(text, tr)
    if "map" in tr:
        return tr["map"][text]
    return text


def _is_credit(
    doc: dict[str, Any], col: dict[str, Any], net: Decimal, inv: CanonicalInvoice
) -> bool:
    if "BT-3" in col:
        return bool(_value(doc, col["BT-3"]) == "381")
    return net < 0


def test_write_dataset(tmp_path: Path) -> None:
    manifest = write_dataset(tmp_path, seed=1, files=1, invoices=2)
    files = manifest["files"]
    assert isinstance(files, list)
    assert len(files) == len(TEMPLATES)
    for entry in files:
        assert Path(entry["file"]).name.startswith("SYNTHETIC_")
        assert (tmp_path / entry["file"]).exists()
    assert len(list((tmp_path / "gold").glob("*.json"))) == len(TEMPLATES)
    assert json.loads((tmp_path / "manifest.json").read_text())["synthetic"] is True
