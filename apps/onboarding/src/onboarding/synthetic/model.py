"""Canonical invoice model and a seeded generator of plausible, clearly fake invoices.

Names come from fixed word lists and always contain "Synthetic". Danish CVR-based VAT numbers
are drawn so they FAIL the CVR modulus-11 check, so they cannot belong to a real company;
other countries' identifiers are random digits and documented as fake.
"""

from __future__ import annotations

import random
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, computed_field

CENT = Decimal("0.01")
VatCategory = Literal["S", "Z", "E", "AE", "K"]

_PREFIX = ["Nordic", "Baltic", "Harbour", "Fjord", "Meadow", "Granite", "Copper", "Linden"]
_NOUN = ["Supplies", "Logistics", "Components", "Foods", "Textiles", "Tools", "Media", "Energy"]
_FORM = {"DK": "ApS", "SE": "AB", "DE": "GmbH", "NO": "AS"}
_ITEMS = [
    ("Pallet wrap 50 cm", "ROL"),
    ("Consulting hour", "HUR"),
    ("Steel bolt M8", "C62"),
    ("Office chair", "C62"),
    ("Freight, domestic", "C62"),
    ("Coffee beans 1 kg", "KGM"),
    ("Cable, 10 m", "MTR"),
    ("Software licence, monthly", "MON"),
    ("Cleaning service", "HUR"),
    ("Printer toner", "C62"),
]
_CVR_WEIGHTS = (2, 7, 6, 5, 4, 3, 2, 1)


def money(value: Decimal) -> Decimal:
    """Round half up to cents (EN 16931 amounts have at most two decimals)."""
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def fake_cvr(rng: random.Random) -> str:
    """Eight digits that fail the CVR modulus-11 check (never a real company)."""
    while True:
        digits = [rng.randrange(1, 10)] + [rng.randrange(10) for _ in range(7)]
        if sum(d * w for d, w in zip(digits, _CVR_WEIGHTS, strict=True)) % 11 != 0:
            return "".join(map(str, digits))


class Party(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    vat_id: str
    country: str
    street: str
    city: str
    postcode: str


class Line(BaseModel):
    model_config = ConfigDict(frozen=True)

    line_id: str
    item_name: str
    quantity: Decimal
    unit: str
    unit_price: Decimal
    vat_category: VatCategory
    vat_rate: Decimal

    @computed_field  # type: ignore[prop-decorator]
    @property
    def net(self) -> Decimal:
        return money(self.quantity * self.unit_price)


class CanonicalInvoice(BaseModel):
    """The truth every layout is rendered from. Credit notes keep positive amounts here."""

    model_config = ConfigDict(frozen=True)

    number: str
    type_code: Literal["380", "381"]
    issue_date: date
    due_date: date
    currency: str
    buyer_reference: str
    order_reference: str | None
    seller: Party
    buyer: Party
    lines: tuple[Line, ...]
    note: str | None = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def total_net(self) -> Decimal:
        return sum((ln.net for ln in self.lines), Decimal("0.00"))

    @computed_field  # type: ignore[prop-decorator]
    @property
    def total_vat(self) -> Decimal:
        """VAT per category/rate group, rounded per group (EN 16931 BR-CO-17 style)."""
        groups: dict[tuple[str, Decimal], Decimal] = {}
        for ln in self.lines:
            key = (ln.vat_category, ln.vat_rate)
            groups[key] = groups.get(key, Decimal("0")) + ln.net
        return sum((money(net * rate / 100) for (_, rate), net in groups.items()), Decimal("0.00"))

    @computed_field  # type: ignore[prop-decorator]
    @property
    def total_gross(self) -> Decimal:
        return self.total_net + self.total_vat

    @property
    def reverse_charge(self) -> bool:
        return any(ln.vat_category == "AE" for ln in self.lines)


def _party(rng: random.Random, country: str) -> Party:
    name = f"Synthetic {rng.choice(_PREFIX)} {rng.choice(_NOUN)} {_FORM[country]}"
    digits = fake_cvr(rng) if country == "DK" else "".join(str(rng.randrange(10)) for _ in range(9))
    if country == "SE":
        digits += "01"
    return Party(
        name=name,
        vat_id=f"{country}{digits}",
        country=country,
        street=f"{rng.choice(_PREFIX)}vej {rng.randrange(1, 200)}",
        city=rng.choice(["Aarhus", "Odense", "Malmo", "Hamburg", "Bergen", "Aalborg"]),
        postcode=str(rng.randrange(1000, 9999)),
    )


def generate_invoices(
    seed: int, count: int, *, seller_country: str = "DK"
) -> list[CanonicalInvoice]:
    """``count`` invoices for one synthetic partner (same seller), reproducible for ``seed``.

    Mix: about 15% credit notes and 15% reverse-charge invoices to a buyer in another country.
    """
    rng = random.Random(seed)  # noqa: S311 - test data, not security
    seller = _party(rng, seller_country)
    domestic = _party(rng, seller_country)
    foreign = _party(rng, rng.choice([c for c in _FORM if c != seller_country]))
    start = date(2026, 1, 5) + timedelta(days=rng.randrange(0, 120))
    out: list[CanonicalInvoice] = []
    for i in range(count):
        reverse = rng.random() < 0.15
        credit = rng.random() < 0.15
        buyer = foreign if reverse else domestic
        lines = []
        for n in range(1, rng.randrange(1, 6) + 1):
            item, unit = rng.choice(_ITEMS)
            qty = Decimal(rng.choice(["1", "2", "3", "5", "10", "12", "0.5", "7.25"]))
            price = money(Decimal(rng.randrange(150, 250000)) / 100)
            if reverse:
                cat, rate = "AE", Decimal("0")
            else:
                cat, rate = rng.choices([("S", Decimal("25")), ("Z", Decimal("0"))], [9, 1])[0]
            lines.append(
                Line(
                    line_id=str(n),
                    item_name=item,
                    quantity=qty,
                    unit=unit,
                    unit_price=price,
                    vat_category=cat,
                    vat_rate=rate,
                )
            )
        issue = start + timedelta(days=7 * i + rng.randrange(0, 5))
        out.append(
            CanonicalInvoice(
                number=f"{'CN' if credit else 'INV'}-{seed % 1000:03d}-{1000 + i}",
                type_code="381" if credit else "380",
                issue_date=issue,
                due_date=issue + timedelta(days=rng.choice([8, 14, 30])),
                currency="DKK" if seller_country == "DK" else "EUR",
                buyer_reference=f"REF-{rng.randrange(10000, 99999)}",
                order_reference=f"PO{rng.randrange(100000, 999999)}"
                if rng.random() < 0.6
                else None,
                seller=seller,
                buyer=buyer,
                lines=tuple(lines),
                note="Reverse charge" if reverse else None,
            )
        )
    return out
