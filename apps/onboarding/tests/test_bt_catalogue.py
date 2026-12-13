"""Business-term catalogue and code lists (P1-D1)."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from onboarding.domain import load_catalogue, load_codelist
from onboarding.domain.bt_catalogue import DATA


def test_catalogue_covers_bis_terms() -> None:
    cat = load_catalogue()
    ids = {t.id for t in cat.terms}
    assert len(ids) == len(cat.terms) == 163
    numbers = {int(i.split("-")[1]) for i in ids}
    # EN 16931 has no BT-4; Peppol BIS 3.0 does not use BT-21 (invoice note subject code).
    assert set(range(1, 166)) - numbers == {4, 21}
    assert cat.commit == "35f81dfd97a01043af84e4c546686fd6ff824877"


@pytest.mark.parametrize(
    ("bt", "xpath", "mandatory", "critical"),
    [
        ("BT-1", "/ubl:Invoice/cbc:ID", True, False),
        ("BT-2", "/ubl:Invoice/cbc:IssueDate", True, True),
        ("BT-5", "/ubl:Invoice/cbc:DocumentCurrencyCode", True, True),
        ("BT-9", "/ubl:Invoice/cbc:DueDate", False, True),
        ("BT-112", "/ubl:Invoice/cac:LegalMonetaryTotal/cbc:TaxInclusiveAmount", True, True),
        ("BT-130", "/ubl:Invoice/cac:InvoiceLine/cbc:InvoicedQuantity/@unitCode", True, False),
        (
            "BT-151",
            "/ubl:Invoice/cac:InvoiceLine/cac:Item/cac:ClassifiedTaxCategory/cbc:ID",
            True,
            True,
        ),
        ("BT-153", "/ubl:Invoice/cac:InvoiceLine/cac:Item/cbc:Name", True, False),
    ],
)
def test_known_terms(bt: str, xpath: str, mandatory: bool, critical: bool) -> None:
    t = load_catalogue().get(bt)
    assert t.xpaths[0] == xpath
    assert t.mandatory is mandatory
    assert t.critical is critical


def test_mandatory_needs_mandatory_ancestors() -> None:
    # BT-84 is 1..1 inside the optional PaymentMeans group, so not mandatory for the invoice.
    t = load_catalogue().get("BT-84")
    assert t.min == 1
    assert not t.mandatory
    assert t.level == 2


def test_critical_covers_amounts_dates_vat_currency_party_ids() -> None:
    cat = load_catalogue()
    for t in cat.terms:
        if t.data_type in {"Amount", "Date"}:
            assert t.critical, t.id
    for bt in ("BT-5", "BT-31", "BT-48", "BT-118", "BT-119", "BT-151", "BT-152"):
        assert cat.get(bt).critical, bt


def test_supplement_is_marked() -> None:
    t = load_catalogue().get("BT-150")
    assert t.supplement
    assert t.xpaths[0].endswith("cbc:BaseQuantity/@unitCode")


def test_unknown_term() -> None:
    with pytest.raises(KeyError):
        load_catalogue().get("BT-999")


def test_codelists_have_provenance_and_resolve() -> None:
    vat = load_codelist("UNCL5305")
    assert {"S", "Z", "E", "AE", "K", "G", "O", "L", "M"} <= set(vat.codes)
    assert vat.version
    assert vat.source_url.startswith("https://github.com/OpenPEPPOL/peppol-bis-invoice-3/blob/")
    assert vat.retrieved == "2026-12-11"
    assert "DKK" in load_codelist("ISO4217")
    with pytest.raises(KeyError):
        load_codelist("NOPE")
    index = {e["identifier"] for e in json.loads((DATA / "codelists/index.json").read_text())}
    for t in load_catalogue().terms:
        for cl in t.code_lists:
            assert cl in index, (t.id, cl)


@pytest.mark.skipif(not os.environ.get("BIS_DIR"), reason="set BIS_DIR to a BIS checkout")
def test_generated_files_are_reproducible(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from onboarding.domain import catalogue_build as build

    (tmp_path / "codelists").mkdir()
    monkeypatch.setattr(build, "DATA", tmp_path)
    build.main(["--bis-dir", os.environ["BIS_DIR"], "--retrieved", "2026-12-11"])
    for rel in [
        "bt_catalogue.json",
        "ubl_layout.json",
        "codelists/index.json",
        "codelists/UNCL5305.csv",
    ]:
        assert (tmp_path / rel).read_text() == (DATA / rel).read_text(), rel
