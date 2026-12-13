"""Translate a layout's draft gold mapping into a MappingSpec (the reference spec).

Used by converter and validator tests and, later, as the oracle for end-to-end evaluation.
Built from *draft* gold labels, so nothing produced with it counts as a headline metric until
the labels are approved (P1-D3).
"""

from __future__ import annotations

from typing import Any

from onboarding.domain.spec import MappingSpec
from onboarding.synthetic.model import CanonicalInvoice
from onboarding.synthetic.templates import LayoutTemplate


def spec_from_gold(t: LayoutTemplate, inv: CanonicalInvoice) -> MappingSpec:
    """The MappingSpec a correct mapper would write for layout ``t``.

    ``inv`` supplies the partner-record values a specialist enters in the onboarding form
    (seller name, VAT number, country, electronic address).
    """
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
    # partner record (onboarding form): seller electronic address and legal registration
    cvr = inv.seller.vat_id.removeprefix(inv.seller.country)
    terms.append({"bt": "BT-34", "constant": cvr, "level": "header", "scheme_id": "0184"})
    terms.append({"bt": "BT-30", "constant": cvr, "level": "header", "scheme_id": "0184"})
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


__all__ = ["spec_from_gold"]
