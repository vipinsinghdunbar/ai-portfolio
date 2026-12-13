"""Validators (P1-6): XSD + EN 16931 + Peppol Schematron with pinned artefacts.

Needs the artefacts from ``python -m onboarding.validation.fetch <dir>`` in
``VALIDATION_ROOT`` (CI fetches them); skipped otherwise.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, cast

import pytest
from lxml import etree
from onboarding.engine.convert import convert_file
from onboarding.synthetic.gold_spec import spec_from_gold
from onboarding.synthetic.model import generate_invoices
from onboarding.synthetic.splits import SPLIT_OF
from onboarding.synthetic.templates import TEMPLATES, LayoutTemplate, render
from onboarding.validation import ArtefactsMissingError, Validator
from onboarding.validation.fetch import write_drivers
from onboarding.validation.manifest import manifest

ROOT = os.environ.get("VALIDATION_ROOT")
needs_artefacts = pytest.mark.skipif(not ROOT, reason="VALIDATION_ROOT not set")
VEFA = "{http://difi.no/xsd/vefa/validator/1.0}"
# Rules the synthetic layouts cannot satisfy: none carries the buyer's electronic address.
OPEN_LAYOUTS = [t for t in TEMPLATES if SPLIT_OF[t.id].value in {"dev", "test"}]
BUYER_ENDPOINT_RULES = {"PEPPOL-EN16931-R010", "PEPPOL-EN16931-R219", "PEPPOL-EN16931-R150"}


@pytest.fixture(scope="module")
def validator() -> Validator:
    assert ROOT
    return Validator(Path(ROOT))


def test_missing_or_stale_artefacts_are_refused(tmp_path: Path) -> None:
    with pytest.raises(ArtefactsMissingError, match="no validation artefacts"):
        Validator(tmp_path)
    (tmp_path / "VERSION.json").write_text(json.dumps({"peppol_bis": {"commit": "old"}}))
    with pytest.raises(ArtefactsMissingError, match="do not match"):
        Validator(tmp_path)


def test_driver_schemas_import_preloads_first(tmp_path: Path) -> None:
    write_drivers(tmp_path, manifest()["ubl_xsd"]["preload"])
    doc = etree.parse(str(tmp_path / "driver-Invoice.xsd")).getroot()
    locations = [el.get("schemaLocation") for el in doc]
    assert locations[-1] == "maindoc/UBL-Invoice-2.1.xsd"
    assert "extra/CCTS_CCT_SchemaModule.xsd" in locations[:-1]


@needs_artefacts
def test_versions_are_reported(validator: Validator) -> None:
    result = validator.validate(b"<not-xml")
    assert result.versions["peppol_bis_commit"] == manifest()["peppol_bis"]["commit"]
    assert not result.passed
    assert result.findings[0].layer == "xml"


@needs_artefacts
def test_official_examples_pass(validator: Validator) -> None:
    examples = sorted((Path(ROOT or "") / "bis/rules/examples").glob("*.xml"))
    assert len(examples) == 10
    for ex in examples:
        result = validator.validate(ex.read_bytes())
        assert result.passed, (ex.name, result.fatal())


@needs_artefacts
def test_official_peppol_unit_tests_match(validator: Validator) -> None:
    """Every expectation in the official Peppol unit tests (rules/unit-UBL-PEPPOL)."""
    checked, wrong = 0, []
    for tf in sorted((Path(ROOT or "") / "bis/rules/unit-UBL-PEPPOL").glob("*.xml")):
        for test in etree.parse(str(tf)).getroot().iter(f"{VEFA}test"):
            expect = test.find(f"{VEFA}assert")
            payload = [c for c in test if isinstance(c.tag, str) and not c.tag.startswith(VEFA)]
            if expect is None or not payload:
                continue
            got = {
                f.rule_id: f.severity
                for f in validator.validate(etree.tostring(payload[0])).findings
                if f.layer == "peppol"
            }
            for exp in expect:
                kind = etree.QName(exp).localname if isinstance(exp.tag, str) else ""
                if kind not in {"success", "error", "warning", "fatal"}:
                    continue
                for rid in (exp.text or "").split():
                    want = (
                        None if kind == "success" else ("warning" if kind == "warning" else "fatal")
                    )
                    checked += 1
                    if got.get(rid) != want:
                        wrong.append((tf.name, rid, kind, got.get(rid)))
    assert checked >= 369
    assert wrong == []


@needs_artefacts
@pytest.mark.parametrize(
    ("element", "layer", "rule"),
    [
        ("DocumentCurrencyCode", "en16931", "BR-05"),  # optional in UBL, mandatory in EN 16931
        ("PayableAmount", "xsd", "UBL-XSD"),  # mandatory in the UBL schema
    ],
)
def test_broken_examples_fail(validator: Validator, element: str, layer: str, rule: str) -> None:
    base = Path(ROOT or "") / "bis/rules/examples/base-example.xml"
    doc = etree.parse(str(base))
    for el in cast(list[Any], doc.xpath(f"//*[local-name()='{element}']")):
        el.getparent().remove(el)
    result = validator.validate(etree.tostring(doc))
    assert not result.passed
    assert any(f.layer == layer and f.rule_id == rule for f in result.fatal())


@needs_artefacts
def test_wrong_total_fails_business_rule(validator: Validator) -> None:
    base = Path(ROOT or "") / "bis/rules/examples/base-example.xml"
    doc = etree.parse(str(base))
    payable = cast(list[Any], doc.xpath("//*[local-name()='PayableAmount']"))[0]
    payable.text = "1.00"
    result = validator.validate(etree.tostring(doc))
    assert "BR-CO-16" in {f.rule_id for f in result.fatal()}


@needs_artefacts
@pytest.mark.parametrize("t", OPEN_LAYOUTS, ids=lambda t: t.id)
def test_converted_synthetic_invoices_validate(validator: Validator, t: LayoutTemplate) -> None:
    """Converted dev/test layouts: XSD-valid and no fatal rule apart from data the layout does
    not carry (the buyer's electronic address; buyer/order reference where both are missing).
    Sample data, not a performance claim."""
    invoices = generate_invoices(seed=4242, count=12)
    allowed = set(BUYER_ENDPOINT_RULES)
    fields = {f for f, _ in t.columns}
    if not fields & {"buyer_reference", "order_reference"}:
        allowed.add("PEPPOL-EN16931-R003")  # layout has neither buyer nor order reference
    for doc in convert_file(spec_from_gold(t, invoices[0]), render(t, invoices)):
        fatal = {(f.layer, f.rule_id) for f in validator.validate(doc.xml).fatal()}
        unexpected = {f for f in fatal if f[1] not in allowed}
        assert unexpected == set(), (doc.invoice_id, unexpected)


# ---- fetch helpers (no network) -----------------------------------------------------------


def _zip(entries: dict[str, bytes]) -> bytes:
    import io
    import zipfile

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return buf.getvalue()


def test_extract_keeps_prefix_and_refuses_traversal(tmp_path: Path) -> None:
    from onboarding.validation import fetch

    data = _zip({"schemas/a.xsd": b"<a/>", "other/b.xsd": b"<b/>"})
    assert fetch._extract(data, "schemas/", tmp_path) == 1
    assert (tmp_path / "a.xsd").read_bytes() == b"<a/>"
    with pytest.raises(ValueError, match="unsafe path"):
        fetch._extract(_zip({"schemas/../../evil.xsd": b"x"}), "schemas/", tmp_path)


def test_download_checks_host_hash_and_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    import hashlib

    import httpx
    from onboarding.validation import fetch

    with pytest.raises(ValueError, match="unexpected artefact host"):
        fetch._download("https://example.com/x.jar", "0" * 64)
    calls: list[str] = []

    def fake_get(url: str, **_: Any) -> httpx.Response:
        calls.append(url)
        request = httpx.Request("GET", url)
        if len(calls) == 1:
            return httpx.Response(429, request=request)
        return httpx.Response(200, content=b"jar", request=request)

    monkeypatch.setattr(httpx, "get", fake_get)
    monkeypatch.setattr("time.sleep", lambda _s: None)
    url = "https://repo1.maven.org/x.jar"
    assert fetch._download(url, hashlib.sha256(b"jar").hexdigest()) == b"jar"
    assert len(calls) == 2
    with pytest.raises(ValueError, match="does not match"):
        fetch._download(url, "0" * 64)


@needs_artefacts
def test_reconciliation_is_a_validator_layer(validator: Validator) -> None:
    base = Path(ROOT or "") / "bis/rules/examples/base-example.xml"
    doc = etree.parse(str(base))
    line = cast(
        list[Any],
        doc.xpath("//*[local-name()='InvoiceLine'][1]/*[local-name()='LineExtensionAmount']"),
    )[0]
    line.text = "1.00"
    layers = {(f.layer, f.rule_id) for f in validator.validate(etree.tostring(doc)).fatal()}
    assert ("reconcile", "REC-LINES") in layers
    assert ("reconcile", "REC-LINE-NET") in layers
