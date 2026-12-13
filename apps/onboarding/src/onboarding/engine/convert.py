"""MappingSpec + partner file -> Peppol BIS Billing 3.0 UBL Invoice or CreditNote (P1-5).

A pure function of its inputs: no clock, no randomness, no network, no environment. Steps
(technical design §6): group rows into invoices -> evaluate header terms -> evaluate line terms
per line -> derive values only where the spec lists a derivation (never silently) -> build UBL
with lxml, children sorted in the BIS element order -> hash the C14N form.

The converter reports conversion problems (a transform that failed, a column that is missing,
a derivation without its inputs) as issues per term. It does not judge validity: XSD,
Schematron and reconciliation (P1-6, P1-7) do that on the output.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import cache
from typing import Any, Literal

from lxml import etree

from onboarding.domain import spec as sp
from onboarding.domain import transforms as tx
from onboarding.domain.bt_catalogue import DATA, load_catalogue, load_codelist
from onboarding.domain.money import money
from onboarding.engine.canonical import canonical_sha256
from onboarding.engine.source import Record, SourceInvoice, load_invoices

CONVERTER_VERSION = "1.0.0"
NS = {
    "Invoice": "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2",
    "CreditNote": "urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2",
    "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
    "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
}
# DEFAULT values of the BIS syntax binding (ubl-invoice.xml / ubl-creditnote.xml).
CUSTOMIZATION_ID = "urn:cen.eu:en16931:2017#compliant#urn:fdc:peppol.eu:2017:poacc:billing:3.0"
PROFILE_ID = "urn:fdc:peppol.eu:2017:poacc:billing:01:1.0"
TAX_SCHEME_PARENTS = ("cac:PartyTaxScheme", "cac:ClassifiedTaxCategory", "cac:TaxCategory")
AMOUNT_TYPES = frozenset({"Amount", "Unit Price Amount"})
NUMERIC_TYPES = AMOUNT_TYPES | {"Quantity", "Percentage"}
SIGNED_TYPES = AMOUNT_TYPES | {"Quantity"}
ZERO_RATED = frozenset({"AE", "E", "K", "G", "O", "Z"})
"""Categories whose rate is 0 by rule, so a missing BT-152 means 0 in the VAT breakdown."""
Kind = Literal["invoice", "creditnote"]


@dataclass(frozen=True)
class Issue:
    """A conversion problem. ``severity`` error means the output is incomplete for ``bt``."""

    severity: Literal["error", "warning"]
    message: str
    bt: str | None = None
    source_ref: str | None = None


@dataclass(frozen=True)
class ConvertedInvoice:
    invoice_id: str | None
    type_code: str
    xml: bytes
    sha256: str
    """SHA-256 of the C14N 2.0 form of ``xml``."""
    issues: tuple[Issue, ...]
    source_refs: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return not any(i.severity == "error" for i in self.issues)


@cache
def _layout() -> dict[str, Any]:
    raw: dict[str, Any] = json.loads((DATA / "ubl_layout.json").read_text(encoding="utf-8"))
    return raw


@cache
def _order(kind: Kind) -> dict[str, int]:
    return {p: i for i, p in enumerate(_layout()[kind]["order"])}


@cache
def _data_types() -> dict[str, str]:
    return {t.id: t.data_type for t in load_catalogue().terms}


def _steps(kind: Kind, bt: str) -> list[str]:
    """Path steps of ``bt`` below the document root, e.g. ``["cac:InvoiceLine", "cbc:ID"]``."""
    path: str = _layout()[kind]["bt_paths"][bt][0]
    return path.split("/")[2:]


def _qname(step: str) -> str:
    prefix, local = step.split(":")
    return f"{{{NS[prefix]}}}{local}"


def _text(value: tx.Value) -> str:
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, date):
        return value.isoformat()
    return "" if value is None else value


# ---- evaluating terms --------------------------------------------------------------------


class _Ctx:
    def __init__(self, spec: sp.MappingSpec, inv: SourceInvoice) -> None:
        self.spec = spec
        self.inv = inv
        self.issues: list[Issue] = []

    def error(self, msg: str, bt: str | None = None, ref: str | None = None) -> None:
        self.issues.append(Issue("error", msg, bt, ref))

    def warn(self, msg: str, bt: str | None = None, ref: str | None = None) -> None:
        self.issues.append(Issue("warning", msg, bt, ref))

    def coerce(self, bt: str, value: tx.Value) -> tx.Value:
        """Bring a value to the term's data type. Text left in a numeric term is parsed with
        the source's declared separators; a date term needs a date (ISO text is accepted)."""
        dtype = _data_types().get(bt, "Text")
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        if dtype in NUMERIC_TYPES:
            if isinstance(value, str):
                src = self.spec.source
                return tx.parse_decimal(value, src.decimal_separator, src.thousands_separator)
            if not isinstance(value, Decimal):
                raise tx.TransformError(bt, f"needs a number, got {type(value).__name__}")
            return value
        if dtype == "Date":
            if isinstance(value, date):
                return value
            if isinstance(value, str):
                try:
                    return date.fromisoformat(value.strip())
                except ValueError as exc:
                    raise tx.TransformError(bt, "needs a date; add parse_date") from exc
            raise tx.TransformError(bt, "needs a date; add parse_date")
        return _text(value).strip()

    def evaluate(self, m: sp.TermMapping, rec: Record, ref: str, negate: bool) -> tx.Value:
        try:
            if m.constant is not None:
                return self.coerce(m.bt, m.constant)
            assert m.source is not None
            if m.source not in rec:
                self.error(f"column {m.source!r} not found", m.bt, ref)
                return None
            raw = rec[m.source]
            fills = any(isinstance(s, sp.Default | sp.Coalesce) for s in m.transforms)
            if not raw.strip() and not fills:
                return None
            value = self.coerce(m.bt, sp.apply(m.transforms, raw, rec))
            if negate and isinstance(value, Decimal) and _data_types()[m.bt] in SIGNED_TYPES:
                value = -value
            return value
        except tx.TransformError as exc:
            self.error(str(exc), m.bt, ref)
            return None


def _document_type(ctx: _Ctx, head: dict[str, tx.Value]) -> str:
    if head.get("BT-3"):
        return _text(head["BT-3"])
    rule = ctx.spec.source.document_type_rule
    if rule is None:
        ctx.warn("no document type mapped or ruled; 380 (commercial invoice) used", "BT-3")
        return "380"
    cond = rule.if_
    records = [ctx.inv.header, *ctx.inv.lines]
    values = [r[cond.field].strip() for r in records if r.get(cond.field, "").strip()]
    if not any(cond.field in r for r in records):
        ctx.error(f"document type rule: column {cond.field!r} not found", "BT-3")
        return rule.else_
    hit = False
    if cond.eq is not None:
        hit = any(v == cond.eq for v in values)
    if cond.lt is not None:
        src = ctx.spec.source
        for v in values:
            try:
                num = tx.parse_decimal(v, src.decimal_separator, src.thousands_separator)
            except tx.TransformError as exc:
                ctx.error(f"document type rule: {exc}", "BT-3", ctx.inv.header_ref)
                continue
            hit = hit or num < Decimal(str(cond.lt))
    return rule.then if hit else rule.else_


# ---- derivations ---------------------------------------------------------------------------


def _rate_key(rate: Decimal) -> str:
    text = format(rate.normalize(), "f")
    return text


def _derive_lines(
    ctx: _Ctx, derived: dict[str, sp.Derivation], head: dict[str, tx.Value],
    lines: list[dict[str, tx.Value]],
) -> None:  # fmt: skip
    refs = ctx.inv.line_refs
    for n, (ln, ref) in enumerate(zip(lines, refs, strict=True), start=1):
        if "BT-126" in derived:
            ln["BT-126"] = str(n)
        d = derived.get("BT-152")
        if isinstance(d, sp.VatRateFromCategory):
            cat = _text(ln.get("BT-151"))
            if cat in d.table:
                ln["BT-152"] = Decimal(d.table[cat])
            else:
                ctx.error(
                    f"cannot derive the VAT rate: no rate for category {cat!r}", "BT-152", ref
                )
        d = derived.get("BT-151")
        if isinstance(d, sp.VatCategoryFromRate):
            rate = ln.get("BT-152")
            if not isinstance(rate, Decimal):
                ctx.error("cannot derive the VAT category: needs BT-152", "BT-151", ref)
            elif _rate_key(rate) not in d.table:
                ctx.error(f"cannot derive the VAT category: no category for rate {_rate_key(rate)}",
                          "BT-151", ref)  # fmt: skip
            else:
                cat = d.table[_rate_key(rate)]
                seller, buyer = head.get("BT-40"), head.get("BT-55")
                if d.cross_border_zero and rate == 0 and seller and buyer and seller != buyer:
                    cat = d.cross_border_zero
                ln["BT-151"] = cat
        if "BT-131" in derived:
            qty, price = ln.get("BT-129"), ln.get("BT-146")
            if isinstance(qty, Decimal) and isinstance(price, Decimal):
                ln["BT-131"] = money(qty * price)
            else:
                ctx.error("cannot derive the line net amount: needs BT-129 and BT-146",
                          "BT-131", ref)  # fmt: skip


Breakdown = list[tuple[str, Decimal, Decimal, Decimal]]  # category, rate, taxable, tax


def _breakdown(ctx: _Ctx, lines: list[dict[str, tx.Value]]) -> Breakdown:
    groups: dict[tuple[str, Decimal], Decimal] = {}
    for ln, ref in zip(lines, ctx.inv.line_refs, strict=True):
        cat, rate, net = ln.get("BT-151"), ln.get("BT-152"), ln.get("BT-131")
        if not isinstance(cat, str) or not cat or not isinstance(net, Decimal):
            ctx.error("VAT breakdown: line lacks VAT category or net amount", "BG-23", ref)
            continue
        if not isinstance(rate, Decimal):
            if cat not in ZERO_RATED:
                ctx.error(f"VAT breakdown: category {cat} needs a VAT rate", "BG-23", ref)
                continue
            rate = Decimal(0)
        key = (cat, rate)
        groups[key] = groups.get(key, Decimal(0)) + net
    return [
        (cat, rate, taxable, money(taxable * rate / 100))
        for (cat, rate), taxable in sorted(groups.items(), key=lambda kv: (kv[0][0], kv[0][1]))
    ]


def _derive_totals(
    ctx: _Ctx, derived: dict[str, sp.Derivation], head: dict[str, tx.Value],
    lines: list[dict[str, tx.Value]],
) -> Breakdown | None:  # fmt: skip
    breakdown = _breakdown(ctx, lines) if "BG-23" in derived else None
    nets = [ln.get("BT-131") for ln in lines]
    for bt in ("BT-106", "BT-109"):
        if bt in derived:
            if all(isinstance(v, Decimal) for v in nets):
                head[bt] = sum((v for v in nets if isinstance(v, Decimal)), Decimal("0.00"))
            else:
                ctx.error("cannot sum the lines: a line has no net amount (BT-131)", bt)
    if "BT-110" in derived:
        if breakdown is None:
            ctx.error("cannot derive the VAT total: needs the BG-23 VAT breakdown", "BT-110")
        else:
            head["BT-110"] = sum((b[3] for b in breakdown), Decimal("0.00"))
    if "BT-112" in derived:
        net, vat = head.get("BT-109"), head.get("BT-110")
        if isinstance(net, Decimal) and isinstance(vat, Decimal):
            head["BT-112"] = net + vat
        else:
            ctx.error("cannot derive the total with VAT: needs BT-109 and BT-110", "BT-112")
    if "BT-115" in derived:
        gross = head.get("BT-112")
        if isinstance(gross, Decimal):
            paid, rounding = head.get("BT-113"), head.get("BT-114")
            payable = gross - (paid if isinstance(paid, Decimal) else 0)
            head["BT-115"] = payable + (rounding if isinstance(rounding, Decimal) else 0)
        else:
            ctx.error("cannot derive the amount due: needs BT-112", "BT-115")
    return breakdown


# ---- building UBL --------------------------------------------------------------------------


def _child(parent: etree._Element, step: str) -> etree._Element:
    found = parent.find(_qname(step))
    return found if found is not None else etree.SubElement(parent, _qname(step))


def _put(parent: etree._Element, steps: list[str], text: str, attrs: dict[str, str]) -> None:
    *path, last = steps
    el = parent
    for step in path:
        el = _child(el, step)
    if last.startswith("@"):
        el.set(last[1:], text)
        return
    leaf = _child(el, last)
    leaf.text = text
    for k, v in attrs.items():
        leaf.set(k, v)


def _sort(el: etree._Element, path: str, order: dict[str, int]) -> None:
    prefixes = {v: k for k, v in NS.items()}
    keyed = []
    for i, child in enumerate(el):
        q = etree.QName(child)
        child_path = f"{path}/{prefixes[q.namespace]}:{q.localname}"
        keyed.append((order.get(child_path, len(order)), i, child, child_path))
    keyed.sort(key=lambda t: (t[0], t[1]))
    for _, _, child, child_path in keyed:
        el.append(child)  # re-appending moves the element to the end, in sorted order
        _sort(child, child_path, order)


def _build(
    kind: Kind, spec: sp.MappingSpec, head: dict[str, tx.Value],
    lines: list[dict[str, tx.Value]], breakdown: Breakdown | None,
    exemption: dict[str, str],
) -> etree._Element:  # fmt: skip
    root_name = "Invoice" if kind == "invoice" else "CreditNote"
    root = etree.Element(
        f"{{{NS[root_name]}}}{root_name}",
        nsmap={None: NS[root_name], "cac": NS["cac"], "cbc": NS["cbc"]},  # type: ignore[dict-item]
    )
    currency = _text(head.get("BT-5"))
    schemes = {m.bt: m.scheme_id for m in spec.terms if m.scheme_id}
    dtypes = _data_types()

    def attrs(bt: str) -> dict[str, str]:
        out: dict[str, str] = {}
        if dtypes.get(bt) in AMOUNT_TYPES and currency:
            out["currencyID"] = currency
        if bt in schemes:
            out["schemeID"] = schemes[bt]
        return out

    _put(root, ["cbc:CustomizationID"], CUSTOMIZATION_ID, {})
    _put(root, ["cbc:ProfileID"], PROFILE_ID, {})
    for bt, value in sorted(head.items(), key=lambda kv: int(kv[0].split("-")[1])):
        if value is not None and _text(value) != "":
            _put(root, _steps(kind, bt), _text(value), attrs(bt))
    if breakdown is not None:
        total = _child(root, "cac:TaxTotal")
        for cat, rate, taxable, tax in breakdown:
            sub = etree.SubElement(total, _qname("cac:TaxSubtotal"))
            _put(sub, ["cbc:TaxableAmount"], _text(taxable), attrs("BT-116"))
            _put(sub, ["cbc:TaxAmount"], _text(tax), attrs("BT-117"))
            _put(sub, ["cac:TaxCategory", "cbc:ID"], cat, {})
            _put(sub, ["cac:TaxCategory", "cbc:Percent"], _text(rate), {})
            if cat in exemption:
                _put(sub, ["cac:TaxCategory", "cbc:TaxExemptionReasonCode"], exemption[cat], {})
    line_step = "cac:InvoiceLine" if kind == "invoice" else "cac:CreditNoteLine"
    for ln in lines:
        line_el = etree.SubElement(root, _qname(line_step))
        # attributes (BT-130 unitCode) after their element: sort so "@" paths come last
        items = sorted(ln.items(), key=lambda kv: (_steps(kind, kv[0])[-1].startswith("@"),
                                                    int(kv[0].split("-")[1])))  # fmt: skip
        for bt, value in items:
            if value is not None and _text(value) != "":
                _put(line_el, _steps(kind, bt)[1:], _text(value), attrs(bt))
    for parent_step in TAX_SCHEME_PARENTS:
        for el in root.iter(_qname(parent_step)):
            if el.find(_qname("cac:TaxScheme")) is None:
                _put(el, ["cac:TaxScheme", "cbc:ID"], "VAT", {})
    _sort(root, f"/ubl:{root_name}", _order(kind))
    return root


# ---- entry points --------------------------------------------------------------------------


def convert_invoice(spec: sp.MappingSpec, inv: SourceInvoice) -> ConvertedInvoice:
    """Convert one grouped invoice."""
    ctx = _Ctx(spec, inv)
    for col, ref in inv.conflicts:
        ctx.warn(f"header column {col!r} differs from the invoice's first row", None, ref)
    header_terms = [m for m in spec.terms if m.level == "header"]
    line_terms = [m for m in spec.terms if m.level == "line"]
    head: dict[str, tx.Value] = {}
    line_constants: dict[str, tx.Value] = {}
    terms = {t.id: t for t in load_catalogue().terms}
    for bt, value in spec.constants.items():
        target = line_constants if sp.term_level(terms[bt]) == "line" else head
        try:
            target[bt] = ctx.coerce(bt, value)
        except tx.TransformError as exc:
            ctx.error(str(exc), bt)
    for m in header_terms:
        if m.bt == "BT-3":
            head[m.bt] = ctx.evaluate(m, inv.header, inv.header_ref, False)
    type_code = _document_type(ctx, head)
    head["BT-3"] = type_code
    kind: Kind = "creditnote" if type_code in load_codelist("UNCL1001-cn") else "invoice"
    negate = kind == "creditnote" and spec.source.credit_note_sign == "negative"
    for m in header_terms:
        if m.bt != "BT-3":
            head[m.bt] = ctx.evaluate(m, inv.header, inv.header_ref, negate)
    lines: list[dict[str, tx.Value]] = []
    for rec, ref in zip(inv.lines, inv.line_refs, strict=True):
        ln: dict[str, tx.Value] = dict(line_constants)
        for m in line_terms:
            ln[m.bt] = ctx.evaluate(m, rec, ref, negate)
        lines.append(ln)
    derived: dict[str, sp.Derivation] = {d.bt: d for d in spec.derived}
    _derive_lines(ctx, derived, head, lines)
    breakdown = _derive_totals(ctx, derived, head, lines)
    if kind == "creditnote" and head.get("BT-9") and not head.get("BT-81"):
        ctx.warn("a credit note carries the due date in payment means; map BT-81 to keep it",
                 "BT-9")  # fmt: skip
        head.pop("BT-9")
    vat = derived.get("BG-23")
    exemption = vat.exemption_codes if isinstance(vat, sp.VatBreakdown) else {}
    root = _build(kind, spec, head, lines, breakdown, exemption)
    xml = etree.tostring(root, xml_declaration=True, encoding="UTF-8", pretty_print=True)
    invoice_id = _text(head.get("BT-1")) or None
    return ConvertedInvoice(
        invoice_id=invoice_id,
        type_code=type_code,
        xml=xml,
        sha256=canonical_sha256(root),
        issues=tuple(ctx.issues),
        source_refs=(inv.header_ref, *inv.line_refs),
    )


def convert(spec: sp.MappingSpec, invoices: Iterable[SourceInvoice]) -> list[ConvertedInvoice]:
    """Convert grouped invoices; see :func:`onboarding.engine.source.load_invoices`."""
    return [convert_invoice(spec, inv) for inv in invoices]


def convert_file(spec: sp.MappingSpec, data: bytes) -> list[ConvertedInvoice]:
    """Group ``data`` per the spec and convert every invoice."""
    return convert(spec, load_invoices(spec, data))


__all__ = [
    "CONVERTER_VERSION",
    "ConvertedInvoice",
    "Issue",
    "convert",
    "convert_file",
    "convert_invoice",
]
