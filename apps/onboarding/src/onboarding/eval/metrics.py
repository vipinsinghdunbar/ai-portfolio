"""P1 mapping metrics (testing plan §3.2).

A prediction is ``{"mapping": {bt: {"column", "transform"}}, "samples": {column: [values]}}``.
Field-mapping correctness needs the right column AND equivalent transform semantics: both
transforms are applied to the column's sample values and the outputs compared.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from onboarding.domain import load_catalogue

_SKIP_KEYS = {"negative_means_credit_note"}  # sign handling is judged by validation, not here


def apply_transform(transform: dict[str, Any] | None, value: str) -> object:
    """Apply a (gold or predicted) transform to one raw value; failures become an error marker."""
    t = {k: v for k, v in (transform or {}).items() if k not in _SKIP_KEYS}
    try:
        if "parse_date" in t:
            return datetime.strptime(value.strip(), t["parse_date"]).date()
        if "parse_decimal" in t:
            hint = t["parse_decimal"]
            s = value.strip().rstrip("%")
            if hint.get("thousands"):
                s = s.replace(hint["thousands"], "")
            return Decimal(s.replace(hint["decimal"], "."))
        if "map" in t:
            return t["map"][value.strip()]
        if "vat_category_from_rate" in t:
            rate = value.strip().rstrip("%").replace(",", ".")
            return t["vat_category_from_rate"].get(str(Decimal(rate).normalize()), "?")
    except (ValueError, KeyError, InvalidOperation, ArithmeticError):
        return ("error", value)
    return value.strip()


def equivalent(
    gold: dict[str, Any] | None, pred: dict[str, Any] | None, samples: list[str]
) -> bool:
    """Same outputs on every sample value (vacuously true without samples)."""
    return all(apply_transform(gold, v) == apply_transform(pred, v) for v in samples)


def _gold_columns(expected: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {c["bt"]: c for c in expected["columns"]}


def _correct(bt: str, prediction: dict[str, Any], expected: dict[str, Any]) -> bool:
    gold = _gold_columns(expected)[bt]
    pred = prediction["mapping"].get(bt)
    if pred is None or pred["column"] != gold["column"]:
        return False
    samples = prediction["samples"].get(gold["column"], [])
    return equivalent(gold.get("transform"), pred.get("transform"), samples)


def field_mapping_accuracy(prediction: dict[str, Any], expected: dict[str, Any]) -> float:
    gold = _gold_columns(expected)
    return sum(_correct(bt, prediction, expected) for bt in gold) / len(gold)


def critical_field_accuracy(prediction: dict[str, Any], expected: dict[str, Any]) -> float:
    cat = load_catalogue()
    critical = [bt for bt in _gold_columns(expected) if cat.get(bt).critical]
    if not critical:
        return 1.0
    return sum(_correct(bt, prediction, expected) for bt in critical) / len(critical)


def _absent_mandatory(expected: dict[str, Any]) -> set[str]:
    """Mandatory terms the file does not carry (gold lists them under ``derived``)."""
    cat = load_catalogue()
    return {d["bt"] for d in expected["derived"] if cat.get(d["bt"]).mandatory}


def unmapped_mandatory_recall(prediction: dict[str, Any], expected: dict[str, Any]) -> float:
    """Share of absent mandatory terms the mapper left unmapped instead of inventing a column.

    1.0 when the layout carries every mandatory term (nothing to report)."""
    absent = _absent_mandatory(expected)
    if not absent:
        return 1.0
    return sum(bt not in prediction["mapping"] for bt in absent) / len(absent)


def hallucinated_mapping_rate(prediction: dict[str, Any], expected: dict[str, Any]) -> float:
    """Predicted mappings to terms the file does not carry, over all predicted mappings."""
    predicted = prediction["mapping"]
    if not predicted:
        return 0.0
    in_source = set(_gold_columns(expected))
    return sum(bt not in in_source for bt in predicted) / len(predicted)


METRICS = {
    "field_mapping_accuracy": field_mapping_accuracy,
    "critical_field_accuracy": critical_field_accuracy,
    "unmapped_mandatory_recall": unmapped_mandatory_recall,
    "hallucinated_mapping_rate": hallucinated_mapping_rate,
}
