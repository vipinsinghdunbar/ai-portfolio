"""Money reconciliation of a UBL Invoice or CreditNote (P1-7, PRD E4-S2, design §6.6).

All arithmetic is ``Decimal`` with ROUND_HALF_UP to two decimals where EN 16931 rounds
(line net, VAT per breakdown group). Tolerance is 0.00: the payable rounding amount (BT-114)
is the only place a document may absorb rounding, and it is part of the BT-115 check.

Rules (each finding states expected and actual):

==================  ==============================================================
REC-LINE-NET        line net = quantity x price / base quantity + charges - allowances
REC-LINES           BT-106 = sum of line nets
REC-NET             BT-109 = BT-106 - BT-107 + BT-108
REC-VAT-GROUPS      every line VAT category and rate has a breakdown, and no extra ones
REC-VAT-BASE        breakdown taxable amount = its lines + its charges - its allowances
REC-VAT-AMOUNT      breakdown VAT = taxable x rate / 100, rounded
REC-VAT-TOTAL       BT-110 = sum of breakdown VAT
REC-GROSS           BT-112 = BT-109 + BT-110
REC-PAYABLE         BT-115 = BT-112 - BT-113 + BT-114
==================  ==============================================================
"""

from __future__ import annotations

from collections.abc import Iterator
from decimal import Decimal, InvalidOperation
from typing import cast

from lxml import etree

from onboarding.domain.money import money
from onboarding.validation.findings import Finding

CAC = "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
CBC = "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
X = {"cac": CAC, "cbc": CBC}
ZERO = Decimal("0")
_PARSER = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)


class _Doc:
    def __init__(self, root: etree._Element) -> None:
        self.root = root
        self.findings: list[Finding] = []
        self.unreadable: set[str] = set()

    def nodes(self, path: str, at: etree._Element | None = None) -> list[etree._Element]:
        return cast(
            list[etree._Element], (self.root if at is None else at).xpath(path, namespaces=X)
        )

    def text(self, path: str, at: etree._Element | None = None) -> str:
        found = self.nodes(path, at)
        return (found[0].text or "").strip() if found else ""

    def amount(self, path: str, at: etree._Element | None = None) -> Decimal | None:
        found = self.nodes(path, at)
        if not found:
            return None
        text = (found[0].text or "").strip()
        try:
            return Decimal(text)
        except InvalidOperation:
            self.unreadable.add(path)
            self.fail("REC-NUMBER", f"{path}: {text!r} is not a number", path)
            return None

    def total(self, path: str, at: etree._Element | None = None) -> Decimal:
        return sum((self.amount(".", n) or ZERO for n in self.nodes(path, at)), ZERO)

    def fail(self, rule: str, message: str, location: str | None = None) -> None:
        self.findings.append(Finding("reconcile", rule, "fatal", message, location))

    def check(
        self, rule: str, label: str, expected: Decimal, actual: Decimal | None, location: str
    ) -> None:
        if actual is None:
            self.fail(rule, f"{label}: missing, expected {expected}", location)
        elif actual != expected:
            self.fail(rule, f"{label}: expected {expected}, found {actual}", location)


def _key(category: str, rate: Decimal) -> tuple[str, Decimal]:
    return category, rate.normalize()


def _allowance_charges(
    doc: _Doc, at: etree._Element | None = None
) -> Iterator[tuple[int, Decimal, str, Decimal]]:
    """(sign, amount, category, rate) per AllowanceCharge child of ``at`` (document if None)."""
    for ac in doc.nodes("cac:AllowanceCharge", at):
        is_charge = doc.text("cbc:ChargeIndicator", ac).lower() == "true"
        amount = doc.amount("cbc:Amount", ac) or ZERO
        rate = doc.amount("cac:TaxCategory/cbc:Percent", ac) or ZERO
        yield (1 if is_charge else -1), amount, doc.text("cac:TaxCategory/cbc:ID", ac), rate


def _lines(doc: _Doc) -> list[etree._Element]:
    return doc.nodes("cac:InvoiceLine | cac:CreditNoteLine")


def _check_lines(doc: _Doc) -> dict[tuple[str, Decimal], Decimal]:
    """Line-level checks; returns line net per VAT (category, rate)."""
    by_vat: dict[tuple[str, Decimal], Decimal] = {}
    for n, line in enumerate(_lines(doc), start=1):
        where = f"line {n}"
        net = doc.amount("cbc:LineExtensionAmount", line)
        qty = doc.amount("cbc:InvoicedQuantity | cbc:CreditedQuantity", line)
        price = doc.amount("cac:Price/cbc:PriceAmount", line)
        base = doc.amount("cac:Price/cbc:BaseQuantity", line) or Decimal(1)
        if qty is not None and price is not None and base != 0:
            adjust = sum((s * a for s, a, _, _ in _allowance_charges(doc, line)), ZERO)
            doc.check("REC-LINE-NET", f"{where} net amount", money(qty * price / base + adjust),
                      net, where)  # fmt: skip
        cat = doc.text("cac:Item/cac:ClassifiedTaxCategory/cbc:ID", line)
        rate = doc.amount("cac:Item/cac:ClassifiedTaxCategory/cbc:Percent", line) or ZERO
        key = _key(cat, rate)
        by_vat[key] = by_vat.get(key, ZERO) + (net or ZERO)
    return by_vat


def _check_breakdown(doc: _Doc, line_vat: dict[tuple[str, Decimal], Decimal]) -> Decimal:
    """VAT breakdown checks; returns the sum of breakdown VAT amounts."""
    expected_base = dict(line_vat)
    for sign, amount, cat, rate in _allowance_charges(doc):
        key = _key(cat, rate)
        expected_base[key] = expected_base.get(key, ZERO) + sign * amount
    seen: set[tuple[str, Decimal]] = set()
    vat_sum = ZERO
    for n, sub in enumerate(doc.nodes("cac:TaxTotal/cac:TaxSubtotal"), start=1):
        cat = doc.text("cac:TaxCategory/cbc:ID", sub)
        rate = doc.amount("cac:TaxCategory/cbc:Percent", sub) or ZERO
        key = _key(cat, rate)
        where = f"VAT breakdown {n} ({cat} {format(rate.normalize(), 'f')}%)"
        taxable = doc.amount("cbc:TaxableAmount", sub)
        tax = doc.amount("cbc:TaxAmount", sub)
        vat_sum += tax or ZERO
        if key in seen:
            doc.fail("REC-VAT-GROUPS", f"{where}: category and rate appear twice", where)
            continue
        seen.add(key)
        if key not in expected_base:
            doc.fail("REC-VAT-GROUPS", f"{where}: no line or allowance/charge has it", where)
            continue
        doc.check("REC-VAT-BASE", f"{where} taxable amount", expected_base[key], taxable, where)
        if taxable is not None:
            doc.check("REC-VAT-AMOUNT", f"{where} VAT amount", money(taxable * rate / 100),
                      tax, where)  # fmt: skip
    for cat, rate in sorted(set(expected_base) - seen):
        label = f"{cat} {format(rate, 'f')}%"
        doc.fail("REC-VAT-GROUPS", f"VAT category {label} has no breakdown", "TaxTotal")
    return vat_sum


def reconcile_tree(root: etree._Element) -> list[Finding]:
    """Reconciliation findings for a parsed UBL document (empty when everything adds up)."""
    doc = _Doc(root)
    line_vat = _check_lines(doc)
    total = "cac:LegalMonetaryTotal"
    line_sum = sum(line_vat.values(), ZERO)
    bt106 = doc.amount(f"{total}/cbc:LineExtensionAmount")
    doc.check("REC-LINES", "sum of line net amounts (BT-106)", line_sum, bt106, total)
    allowances = doc.amount(f"{total}/cbc:AllowanceTotalAmount") or ZERO
    charges = doc.amount(f"{total}/cbc:ChargeTotalAmount") or ZERO
    bt109 = doc.amount(f"{total}/cbc:TaxExclusiveAmount")
    doc.check("REC-NET", "total without VAT (BT-109)", (bt106 or ZERO) - allowances + charges,
              bt109, total)  # fmt: skip
    vat_sum = _check_breakdown(doc, line_vat)
    code = doc.text("cbc:DocumentCurrencyCode")
    vat_totals = [
        el for el in doc.nodes("cac:TaxTotal/cbc:TaxAmount") if el.get("currencyID") == code
    ]
    bt110 = doc.amount(".", vat_totals[0]) if vat_totals else None
    doc.check("REC-VAT-TOTAL", "VAT total (BT-110)", vat_sum, bt110, "TaxTotal")
    bt112 = doc.amount(f"{total}/cbc:TaxInclusiveAmount")
    doc.check("REC-GROSS", "total with VAT (BT-112)", (bt109 or ZERO) + (bt110 or ZERO), bt112,
              total)  # fmt: skip
    paid = doc.amount(f"{total}/cbc:PrepaidAmount") or ZERO
    rounding = doc.amount(f"{total}/cbc:PayableRoundingAmount") or ZERO
    bt115 = doc.amount(f"{total}/cbc:PayableAmount")
    doc.check("REC-PAYABLE", "amount due (BT-115)", (bt112 or ZERO) - paid + rounding, bt115,
              total)  # fmt: skip
    return doc.findings


def reconcile(xml: bytes) -> list[Finding]:
    """Reconciliation findings for a serialised UBL document."""
    return reconcile_tree(etree.fromstring(xml, _PARSER))


RULES = (
    "REC-LINE-NET",
    "REC-LINES",
    "REC-NET",
    "REC-VAT-GROUPS",
    "REC-VAT-BASE",
    "REC-VAT-AMOUNT",
    "REC-VAT-TOTAL",
    "REC-GROSS",
    "REC-PAYABLE",
)

__all__ = ["RULES", "reconcile", "reconcile_tree"]
