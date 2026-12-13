"""Reconciliation (P1-7): balanced invoices pass, perturbed ones fail with the right rule.

Invoices come from the synthetic generator and the converter (dev layouts only), so every
generated document is balanced by construction; each perturbation changes one amount.
"""

from __future__ import annotations

import os
from decimal import Decimal
from pathlib import Path
from typing import Any, cast

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from lxml import etree
from onboarding.domain.money import money
from onboarding.engine.convert import convert_file
from onboarding.synthetic.gold_spec import spec_from_gold
from onboarding.synthetic.model import generate_invoices
from onboarding.synthetic.templates import TEMPLATES, render
from onboarding.validation import reconcile
from onboarding.validation.reconcile import RULES, X

LAYOUT = next(t for t in TEMPLATES if t.id == "en-flat-comma")  # dev split, totals in file
DERIVED = next(t for t in TEMPLATES if t.id == "da-flat-semicolon")  # dev split, derived
ROOT = os.environ.get("VALIDATION_ROOT")

# perturbation -> (xpath of the amount to change, rules that must fire)
PERTURB: dict[str, tuple[str, set[str]]] = {
    "line_net": ("(//cac:InvoiceLine|//cac:CreditNoteLine)[1]/cbc:LineExtensionAmount",
                 {"REC-LINE-NET", "REC-LINES"}),
    "bt106": ("//cac:LegalMonetaryTotal/cbc:LineExtensionAmount", {"REC-LINES"}),
    "bt109": ("//cac:LegalMonetaryTotal/cbc:TaxExclusiveAmount", {"REC-NET"}),
    "taxable": ("//cac:TaxSubtotal[1]/cbc:TaxableAmount", {"REC-VAT-BASE"}),
    "sub_vat": ("//cac:TaxSubtotal[1]/cbc:TaxAmount", {"REC-VAT-AMOUNT", "REC-VAT-TOTAL"}),
    "bt110": ("/*/cac:TaxTotal/cbc:TaxAmount", {"REC-VAT-TOTAL"}),
    "bt112": ("//cac:LegalMonetaryTotal/cbc:TaxInclusiveAmount", {"REC-GROSS"}),
    "bt115": ("//cac:LegalMonetaryTotal/cbc:PayableAmount", {"REC-PAYABLE"}),
    "unit_price": ("(//cac:InvoiceLine|//cac:CreditNoteLine)[1]/cac:Price/cbc:PriceAmount",
                   {"REC-LINE-NET"}),
}  # fmt: skip


def _xp(el: Any, path: str) -> list[Any]:
    return cast(list[Any], el.xpath(path, namespaces=X))


def _documents(seed: int, count: int, layout: Any = LAYOUT) -> list[bytes]:
    invoices = generate_invoices(seed=seed, count=count)
    return [
        d.xml for d in convert_file(spec_from_gold(layout, invoices[0]), render(layout, invoices))
    ]


def _rules(xml: bytes) -> set[str]:
    return {f.rule_id for f in reconcile(xml)}


@settings(max_examples=60, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(seed=st.integers(0, 50_000), count=st.integers(1, 4))
def test_balanced_invoices_pass(seed: int, count: int) -> None:
    for xml in _documents(seed, count) + _documents(seed, count, DERIVED):
        assert reconcile(xml) == []


@settings(max_examples=120, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(
    seed=st.integers(0, 50_000),
    kind=st.sampled_from(sorted(PERTURB)),
    delta=st.sampled_from([Decimal("0.01"), Decimal("-0.01"), Decimal("1"), Decimal("250.5")]),
)
def test_perturbed_invoices_fail_with_the_right_rule(seed: int, kind: str, delta: Decimal) -> None:
    xml = _documents(seed, 1)[0]
    path, expected = PERTURB[kind]
    root = etree.fromstring(xml)
    (el,) = _xp(root, path)[:1]
    el.text = format(Decimal(el.text) + delta, "f")
    fired = _rules(etree.tostring(root))
    if kind == "unit_price":
        # a price change below the rounding step can leave the rounded line net unchanged
        line = _xp(root, "(//cac:InvoiceLine|//cac:CreditNoteLine)[1]")[0]
        qty = Decimal(_xp(line, "cbc:InvoicedQuantity|cbc:CreditedQuantity")[0].text)
        net = Decimal(_xp(line, "cbc:LineExtensionAmount")[0].text)
        if money(qty * Decimal(el.text)) == net:
            expected = set()
    assert expected <= fired, (kind, fired)
    assert fired <= set(RULES)


def test_missing_breakdown_group_and_extra_group() -> None:
    xml = _documents(7, 1)[0]
    root = etree.fromstring(xml)
    sub = _xp(root, "//cac:TaxSubtotal")[0]
    sub.getparent().remove(sub)
    assert "REC-VAT-GROUPS" in _rules(etree.tostring(root))
    root = etree.fromstring(xml)
    sub = _xp(root, "//cac:TaxSubtotal")[0]
    _xp(sub, "cac:TaxCategory/cbc:ID")[0].text = "E"
    assert "REC-VAT-GROUPS" in _rules(etree.tostring(root))


def test_missing_total_and_unreadable_number() -> None:
    root = etree.fromstring(_documents(3, 1)[0])
    el = _xp(root, "//cac:LegalMonetaryTotal/cbc:PayableAmount")[0]
    el.getparent().remove(el)
    findings = reconcile(etree.tostring(root))
    assert any(f.rule_id == "REC-PAYABLE" and "missing" in f.message for f in findings)
    root = etree.fromstring(_documents(3, 1)[0])
    _xp(root, "//cac:LegalMonetaryTotal/cbc:TaxInclusiveAmount")[0].text = "12,50"
    assert "REC-NUMBER" in _rules(etree.tostring(root))


def test_message_states_expected_and_actual() -> None:
    root = etree.fromstring(_documents(11, 1)[0])
    el = _xp(root, "//cac:LegalMonetaryTotal/cbc:PayableAmount")[0]
    good = el.text
    el.text = "0.00"
    (finding,) = [f for f in reconcile(etree.tostring(root)) if f.rule_id == "REC-PAYABLE"]
    assert f"expected {good}" in finding.message
    assert "found 0.00" in finding.message
    assert finding.layer == "reconcile"
    assert finding.severity == "fatal"


@pytest.mark.skipif(not ROOT, reason="VALIDATION_ROOT not set")
def test_official_examples_reconcile() -> None:
    """Includes allowances and charges (Allowance-example.xml) and a credit note."""
    examples = sorted((Path(ROOT or "") / "bis/rules/examples").glob("*.xml"))
    assert examples
    for ex in examples:
        assert reconcile(ex.read_bytes()) == [], ex.name
