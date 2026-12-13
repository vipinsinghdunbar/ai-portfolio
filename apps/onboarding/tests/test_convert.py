"""Conversion engine (P1-5): grouping, derivations, UBL output, determinism.

End-to-end tests convert synthetic files of the dev and test layouts (never held-out) through
a spec built from each layout's draft gold mapping, and compare with the canonical invoices the
files were rendered from. Sample data, not a performance claim.
"""

from __future__ import annotations

import os
import subprocess
import sys
from decimal import Decimal
from typing import Any, cast

import pytest
from lxml import etree
from onboarding.domain.spec import MappingSpec
from onboarding.engine.canonical import canonical_bytes, canonical_sha256
from onboarding.engine.convert import NS, ConvertedInvoice, convert_file
from onboarding.engine.source import SourceError, load_invoices
from onboarding.synthetic.model import CanonicalInvoice, generate_invoices
from onboarding.synthetic.splits import SPLIT_OF
from onboarding.synthetic.templates import FIELDS, TEMPLATES, LayoutTemplate, render

X = {"cac": NS["cac"], "cbc": NS["cbc"]}
OPEN_LAYOUTS = [t for t in TEMPLATES if SPLIT_OF[t.id].value in {"dev", "test"}]


def spec_from_gold(t: LayoutTemplate, inv: CanonicalInvoice) -> MappingSpec:
    """Translate a layout's draft gold mapping into a MappingSpec (test oracle)."""
    gold = t.gold_mapping()
    by_bt = {c["bt"]: c for c in gold["columns"]}
    terms: list[dict[str, Any]] = []
    for c in gold["columns"]:
        tr: list[dict[str, Any]] = []
        spec_t = c.get("transform", {})
        bt = c["bt"]
        if "parse_date" in spec_t:
            tr.append({"fn": "parse_date", "args": {"format": spec_t["parse_date"]}})
        if "parse_decimal" in spec_t:
            p = spec_t["parse_decimal"]
            tr.append({"fn": "parse_decimal",
                       "args": {"decimal_separator": p["decimal"],
                                "thousands_separator": p["thousands"]}})  # fmt: skip
        if "map" in spec_t:
            tr.append({"fn": "map_code", "args": {"table": spec_t["map"]}})
        if "vat_category_from_rate" in spec_t:
            if "BT-152" in by_bt:
                continue
            bt = "BT-152"
            tr = [{"fn": "regex_extract", "args": {"pattern": r"^(\d+)", "group": 1}}]
        terms.append({"bt": bt, "source": c["column"], "transforms": tr, "level": c["level"]})
    derived: list[dict[str, Any]] = [
        {"bt": "BG-23", "rule": "vat_breakdown", "exemption_codes": {"AE": "VATEX-EU-AE"}},
        {"bt": "BT-106", "rule": "sum_lines"},
        {"bt": "BT-115", "rule": "payable"},
    ]
    constants: dict[str, str] = {}
    doc_rule = None
    mapped = {t["bt"] for t in terms}
    for d in gold["derived"]:
        bt, rule = d["bt"], d["rule"]
        if bt == "BT-3" and rule.startswith("381"):
            doc_rule = {"if": {"field": by_bt["BT-131"]["column"], "lt": 0},
                        "then": "381", "else": "380"}  # fmt: skip
        elif bt == "BT-151" and rule.startswith("from BT-152"):
            derived.append({"bt": "BT-151", "rule": "vat_category_from_rate",
                            "table": {"25": "S", "0": "Z"}, "cross_border_zero": "AE"})  # fmt: skip
        elif bt == "BT-151":
            constants["BT-151"] = "S"
        elif bt == "BT-152" and "BT-151" in mapped:
            derived.append(
                {
                    "bt": "BT-152",
                    "rule": "vat_rate_from_category",
                    "table": {"S": "25", "Z": "0", "AE": "0", "E": "0", "K": "0"},
                }
            )
        elif bt == "BT-152":
            constants["BT-152"] = "25"
        elif bt in {"BT-109"}:
            derived.append({"bt": bt, "rule": "sum_lines"})
        elif bt == "BT-110":
            derived.append({"bt": bt, "rule": "sum_vat_breakdown"})
        elif bt == "BT-112":
            derived.append({"bt": bt, "rule": "net_plus_vat"})
        elif bt == "BT-126":
            derived.append({"bt": bt, "rule": "line_sequence"})
        elif bt in {"BT-27", "BT-31", "BT-40"}:
            seller = inv.seller
            constants[bt] = {"BT-27": seller.name, "BT-31": seller.vat_id,
                             "BT-40": seller.country}[bt]  # fmt: skip
        elif bt == "BT-55":
            prefix = {"fn": "regex_extract", "args": {"pattern": "^([A-Z]{2})", "group": 1}}
            terms.append({"bt": "BT-55", "source": by_bt["BT-48"]["column"],
                          "level": "header", "transforms": [prefix]})  # fmt: skip
    if "BT-110" not in mapped and not any(d["bt"] == "BT-110" for d in derived):
        derived.append({"bt": "BT-110", "rule": "sum_vat_breakdown"})
    selector = {
        "flat": {"mode": "rows_per_line"},
        "records": {"mode": "record_type", "record_type_column": t.record_type_column,
                    "line_record_value": "L"},
        "wide": {"mode": "repeated_columns"},
        "nested": {"mode": "nested"},
    }[t.structure]  # fmt: skip
    return MappingSpec.model_validate(
        {
            "source": {
                "format": t.fmt,
                "encoding": t.encoding if t.fmt == "csv" else None,
                "delimiter": t.delimiter if t.fmt == "csv" else None,
                "decimal_separator": t.decimal,
                "thousands_separator": t.thousands,
                "invoice_key": [by_bt["BT-1"]["column"]] if t.structure == "flat" else [],
                "line_selector": selector,
                "document_type_rule": doc_rule,
                "credit_note_sign": "negative" if t.credit_style == "negative" else "positive",
            },
            "terms": terms,
            "constants": constants,
            "derived": derived,
        }
    )


def _xp(el: Any, path: str) -> list[Any]:
    return cast(list[Any], el.xpath(path, namespaces=X))


def _x(doc: ConvertedInvoice, path: str) -> list[str]:
    return [str(v) for v in _xp(etree.fromstring(doc.xml), path)]


@pytest.fixture(scope="module")
def invoices() -> list[CanonicalInvoice]:
    return generate_invoices(seed=4242, count=12)


@pytest.mark.parametrize("t", OPEN_LAYOUTS, ids=lambda t: t.id)
def test_layout_converts_to_matching_ubl(
    t: LayoutTemplate, invoices: list[CanonicalInvoice]
) -> None:
    spec = spec_from_gold(t, invoices[0])
    docs = convert_file(spec, render(t, invoices))
    assert [d.invoice_id for d in docs] == [i.number for i in invoices]
    has_vat_info = any(FIELDS[f][2] == "vat" or f == "vat_rate" for f, _ in t.columns)
    for doc, inv in zip(docs, invoices, strict=True):
        assert doc.ok, doc.issues
        assert doc.type_code == inv.type_code
        line = "cac:InvoiceLine" if inv.type_code == "380" else "cac:CreditNoteLine"
        nets = [Decimal(v) for v in _x(doc, f"//{line}/cbc:LineExtensionAmount/text()")]
        assert nets == [ln.net for ln in inv.lines]
        assert _x(doc, f"//{line}/cac:Item/cbc:Name/text()") == [ln.item_name for ln in inv.lines]
        qty = "cbc:InvoicedQuantity" if inv.type_code == "380" else "cbc:CreditedQuantity"
        assert _x(doc, f"//{line}/{qty}/@unitCode") == [ln.unit for ln in inv.lines]
        assert [Decimal(v) for v in _x(doc, f"//{line}/{qty}/text()")] == [
            ln.quantity for ln in inv.lines
        ]
        assert _x(doc, "/*/cbc:IssueDate/text()") == [inv.issue_date.isoformat()]
        payable = Decimal(_x(doc, "//cac:LegalMonetaryTotal/cbc:PayableAmount/text()")[0])
        if has_vat_info:
            assert payable == inv.total_gross
            cats = _x(doc, f"//{line}/cac:Item/cac:ClassifiedTaxCategory/cbc:ID/text()")
            assert cats == [ln.vat_category for ln in inv.lines]


def test_ubl_structure_and_element_order(invoices: list[CanonicalInvoice]) -> None:
    t = next(t for t in TEMPLATES if t.id == "da-records")
    doc = convert_file(spec_from_gold(t, invoices[0]), render(t, invoices[:1]))[0]
    root = etree.fromstring(doc.xml)
    assert etree.QName(root).localname == ("Invoice" if doc.type_code == "380" else "CreditNote")
    top = [etree.QName(c).localname for c in root]
    assert top[:3] == ["CustomizationID", "ProfileID", "ID"]
    expected_order = ["IssueDate", "DueDate", "DocumentCurrencyCode", "AccountingSupplierParty",
                      "AccountingCustomerParty", "TaxTotal", "LegalMonetaryTotal"]  # fmt: skip
    positions = [top.index(n) for n in expected_order if n in top]
    assert positions == sorted(positions)
    assert _xp(root, "//cac:PartyTaxScheme/cac:TaxScheme/cbc:ID/text()") == [
        "VAT", "VAT"
    ]  # fmt: skip
    currency = _xp(root, "cbc:DocumentCurrencyCode/text()")[0]
    for el in _xp(root, "//cbc:*[contains(local-name(), 'Amount')]"):
        assert el.get("currencyID") == currency, el.tag
    line = _xp(root, "//cac:InvoiceLine | //cac:CreditNoteLine")[0]
    assert [etree.QName(c).localname for c in line][:1] + [etree.QName(c).localname for c in line][
        2:
    ] == ["ID", "LineExtensionAmount", "Item", "Price"]


def test_credit_note_amounts_are_positive(invoices: list[CanonicalInvoice]) -> None:
    t = next(t for t in TEMPLATES if t.id == "en-flat-comma")
    credit = [i for i in invoices if i.type_code == "381"] or pytest.skip("no credit note")
    doc = convert_file(spec_from_gold(t, invoices[0]), render(t, credit[:1]))[0]
    assert doc.type_code == "381"
    root = etree.fromstring(doc.xml)
    assert etree.QName(root).localname == "CreditNote"
    assert root.find(f"{{{NS['cbc']}}}CreditNoteTypeCode") is not None
    amounts = _xp(root, "//cbc:*[@currencyID]/text()")
    assert amounts
    assert all(Decimal(a) >= 0 for a in amounts)
    assert any(i.bt == "BT-9" and i.severity == "warning" for i in doc.issues)


def test_reverse_charge_gets_ae_and_exemption_code() -> None:
    invs = generate_invoices(seed=4242, count=40)
    rc = [i for i in invs if i.reverse_charge][:1] or pytest.skip("no reverse charge invoice")
    t = next(t for t in TEMPLATES if t.id == "da-flat-semicolon")  # VAT rate only, no category
    doc = convert_file(spec_from_gold(t, invs[0]), render(t, rc))[0]
    assert doc.ok, doc.issues
    assert set(_x(doc, "//cac:ClassifiedTaxCategory/cbc:ID/text()")) == {"AE"}
    assert _x(doc, "//cac:TaxSubtotal/cac:TaxCategory/cbc:TaxExemptionReasonCode/text()") == [
        "VATEX-EU-AE"
    ]


# ---- determinism ---------------------------------------------------------------------------


def test_determinism_100_runs(invoices: list[CanonicalInvoice]) -> None:
    t = next(t for t in TEMPLATES if t.id == "generic-json-en")
    spec, data = spec_from_gold(t, invoices[0]), render(t, invoices)
    first = [d.sha256 for d in convert_file(spec, data)]
    for _ in range(99):
        assert [d.sha256 for d in convert_file(spec, data)] == first


def test_hash_stable_across_processes(tmp_path: Any) -> None:
    code = (
        "from tests.test_convert import spec_from_gold;"
        "from onboarding.synthetic.model import generate_invoices as g;"
        "from onboarding.synthetic.templates import TEMPLATES, render;"
        "from onboarding.engine.convert import convert_file;"
        "t=[t for t in TEMPLATES if t.id=='da-records'][0]; i=g(4242, 6);"
        "print(','.join(d.sha256 for d in convert_file(spec_from_gold(t,i[0]), render(t,i))))"
    )
    outs = set()
    for seed in ("1", "2"):
        env = dict(os.environ, PYTHONHASHSEED=seed)
        cwd = os.path.dirname(os.path.dirname(__file__))
        res = subprocess.run(  # noqa: S603 - fixed interpreter and code
            [sys.executable, "-c", code], env=env, cwd=cwd, capture_output=True, text=True,
            check=True,
        )  # fmt: skip
        outs.add(res.stdout.strip())
    assert len(outs) == 1


def test_canonical_hash_ignores_formatting() -> None:
    a = b'<?xml version="1.0"?><a xmlns="urn:x"><b k="1">t</b></a>'
    b = b"<a xmlns='urn:x'>\n  <b k='1'>t</b>\n</a>"
    assert canonical_bytes(a) == canonical_bytes(b)
    assert canonical_sha256(a) == canonical_sha256(b)


# ---- issues and grouping -------------------------------------------------------------------


def _mini_spec(**source: Any) -> MappingSpec:
    return MappingSpec.model_validate(
        {
            "source": {"format": "csv", "delimiter": ";", "invoice_key": ["No"],
                       "line_selector": {"mode": "rows_per_line"}, **source},
            "terms": [
                {"bt": "BT-1", "source": "No", "level": "header"},
                {"bt": "BT-2", "source": "Date", "level": "header",
                 "transforms": [{"fn": "parse_date", "args": {"format": "%d.%m.%Y"}}]},
                {"bt": "BT-5", "constant": "DKK", "level": "header"},
                {"bt": "BT-131", "source": "Net", "level": "line"},
                {"bt": "BT-153", "source": "Text", "level": "line"},
            ],
            "constants": {"BT-3": "380"},
            "derived": [{"bt": "BT-106", "rule": "sum_lines"}],
        }
    )  # fmt: skip


def test_bad_cells_become_issues_per_term() -> None:
    data = b"No;Date;Net;Text\nA1;31.02.2026;10.00;x\nA1;31.02.2026;abc;y\n"
    doc = convert_file(_mini_spec(), data)[0]
    bts = {(i.bt, i.source_ref) for i in doc.issues if i.severity == "error"}
    assert ("BT-2", "row 1") in bts
    assert ("BT-131", "row 2") in bts
    assert ("BT-106", None) in bts  # cannot sum with a failed line
    assert not doc.ok
    assert _x(doc, "/*/cbc:IssueDate") == []


def test_header_conflicts_are_warned() -> None:
    data = b"No;Date;Net;Text\nA1;01.02.2026;10;x\nA1;02.02.2026;5;y\n"
    doc = convert_file(_mini_spec(), data)[0]
    assert any(i.severity == "warning" and i.source_ref == "row 2" for i in doc.issues)
    assert _x(doc, "//cac:LegalMonetaryTotal/cbc:LineExtensionAmount/text()") == ["15.00"]


def test_missing_column_and_key_errors() -> None:
    with pytest.raises(SourceError, match="columns not in file"):
        load_invoices(_mini_spec(invoice_key=["Nope"]), b"No;Date\nA;1\n")
    doc = convert_file(_mini_spec(), b"No;Date;Net\nA;01.01.2026;1\n")[0]
    assert any("'Text' not found" in i.message for i in doc.issues)


def test_record_type_needs_header_first() -> None:
    spec = _mini_spec(invoice_key=[], line_selector={"mode": "record_type",
                      "record_type_column": "T", "line_record_value": "L"})  # fmt: skip
    with pytest.raises(SourceError, match="before any header"):
        load_invoices(spec, b"T;No;Net\nL;;1\n")


def test_empty_optional_cell_is_omitted_not_an_issue() -> None:
    data = b"No;Date;Net;Text\nA1;01.02.2026;10;\n"
    doc = convert_file(_mini_spec(), data)[0]
    assert doc.ok
    assert _x(doc, "//cac:Item/cbc:Name") == []


def test_spec_rejects_derived_and_mapped_term() -> None:
    raw = _mini_spec().model_dump(by_alias=True, exclude_none=True)
    raw["derived"].append({"bt": "BT-131", "rule": "quantity_times_price"})
    with pytest.raises(ValueError, match="derived and also mapped"):
        MappingSpec.model_validate(raw)


def test_spec_scheme_id_only_on_endpoints() -> None:
    raw = _mini_spec().model_dump(by_alias=True, exclude_none=True)
    raw["terms"][0]["scheme_id"] = "0184"
    with pytest.raises(ValueError, match="only for BT-34"):
        MappingSpec.model_validate(raw)
    raw["terms"][0].pop("scheme_id")
    raw["terms"].append({"bt": "BT-34", "constant": "12345678", "level": "header",
                         "scheme_id": "0184"})  # fmt: skip
    doc = convert_file(MappingSpec.model_validate(raw), b"No;Date;Net;Text\nA;01.01.2026;1;x\n")[0]
    assert _x(doc, "//cac:AccountingSupplierParty/cac:Party/cbc:EndpointID/@schemeID") == ["0184"]
