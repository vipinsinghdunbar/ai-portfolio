"""PII filter (P1-9): the synthetic PII test set must be fully redacted and keep business values."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from onboarding.ai.pii import EMAIL, IBAN, NAME, PHONE, is_person_column, redact

CASES = json.loads(
    (Path(__file__).parent / "fixtures/pii/SYNTHETIC_pii_cases.json").read_text(encoding="utf-8")
)["cases"]
PLACEHOLDERS = (EMAIL, PHONE, IBAN, NAME)


@pytest.mark.parametrize("case", CASES, ids=[c["text"][:40] for c in CASES])
def test_case(case: dict[str, object]) -> None:
    out, red = redact(str(case["text"]), person_column=bool(case.get("person_column")))
    assert dict(red.counts) == case["expect"], out
    for kept in case["keep"]:  # type: ignore[attr-defined]
        assert kept in out, (kept, out)
    for placeholder in PLACEHOLDERS:
        assert out.count(placeholder) == red.counts[placeholder]


def test_set_totals() -> None:
    """Recall over PII items and retention of non-PII values, over the whole set."""
    expected = sum(sum(c["expect"].values()) for c in CASES)
    found = 0
    kept = 0
    keep_total = sum(len(c["keep"]) for c in CASES)
    for c in CASES:
        out, red = redact(c["text"], person_column=bool(c.get("person_column")))
        found += sum(min(red.counts[k], v) for k, v in c["expect"].items())
        kept += sum(k in out for k in c["keep"])
    assert expected >= 25
    assert found == expected
    assert kept == keep_total


def test_person_columns() -> None:
    for header in ["Kontaktperson", "Att.", "Contact name", "Ansprechpartner", "Sales rep"]:
        assert is_person_column(header), header
    for header in ["Fakturanr", "Invoice No", "Customer VAT", "Beløb", "Your Reference"]:
        assert not is_person_column(header), header
