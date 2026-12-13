"""Run all validation layers on one UBL document and collect findings (P1-6)."""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, cast

from lxml import etree

from onboarding.validation.manifest import manifest

Layer = Literal["xml", "xsd", "en16931", "peppol"]
Severity = Literal["fatal", "warning", "information"]
SVRL = "{http://purl.oclc.org/dsdl/svrl}"
ROOTS = {
    "{urn:oasis:names:specification:ubl:schema:xsd:Invoice-2}Invoice": "driver-Invoice.xsd",
    "{urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2}CreditNote": (
        "driver-CreditNote.xsd"
    ),
}
_PARSER = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, huge_tree=False)


class ArtefactsMissingError(RuntimeError):
    """The artefact directory is missing or was fetched for other pinned versions."""


@dataclass(frozen=True)
class Finding:
    layer: Layer
    rule_id: str
    severity: Severity
    message: str
    location: str | None = None


@dataclass(frozen=True)
class ValidationResult:
    findings: tuple[Finding, ...]
    versions: dict[str, str]

    @property
    def passed(self) -> bool:
        """No fatal finding in any layer (warnings do not block)."""
        return not any(f.severity == "fatal" for f in self.findings)

    def fatal(self) -> list[Finding]:
        return [f for f in self.findings if f.severity == "fatal"]


def _severity(flag: str | None) -> Severity:
    if flag == "warning":
        return "warning"
    if flag in {"information", "info"}:
        return "information"
    return "fatal"  # SVRL asserts without a flag are errors


class Validator:
    """Loads the XSD and compiled Schematron once; :meth:`validate` is then cheap."""

    def __init__(self, root: Path) -> None:
        self.root = root
        stamp = root / "VERSION.json"
        if not stamp.exists():
            raise ArtefactsMissingError(
                f"no validation artefacts in {root}; run python -m onboarding.validation.fetch"
            )
        if json.loads(stamp.read_text(encoding="utf-8")) != manifest():
            raise ArtefactsMissingError(
                f"artefacts in {root} do not match the pinned versions; refetch"
            )
        xsd_dir = root / "xsd"
        self._schemas = {
            tag: etree.XMLSchema(etree.parse(str(xsd_dir / name), _PARSER))
            for tag, name in ROOTS.items()
        }
        from saxonche import PySaxonProcessor

        self._proc = PySaxonProcessor(license=False)
        x30 = self._proc.new_xslt30_processor()
        self._schematron = {
            layer: x30.compile_stylesheet(stylesheet_file=str(root / "compiled" / f"{layer}.xslt"))
            for layer in ("en16931", "peppol")
        }
        self.versions = versions()

    def _xsd(self, doc: etree._Element) -> list[Finding]:
        schema = self._schemas.get(doc.tag)
        if schema is None:
            return [Finding("xsd", "UBL-ROOT", "fatal", f"root element {doc.tag} is not a UBL "
                            "Invoice or CreditNote")]  # fmt: skip
        if schema.validate(doc):
            return []
        return [
            Finding("xsd", "UBL-XSD", "fatal", e.message, f"line {e.line}")
            for e in cast(Iterable[Any], schema.error_log)
        ]

    def _schematron_layer(self, layer: Layer, xml: str) -> list[Finding]:
        node = self._proc.parse_xml(xml_text=xml)
        svrl = etree.fromstring(self._schematron[layer].transform_to_string(xdm_node=node).encode())
        out = []
        for el in svrl.iter(f"{SVRL}failed-assert", f"{SVRL}successful-report"):
            text = el.find(f"{SVRL}text")
            message = " ".join((text.text or "").split()) if text is not None else ""
            out.append(
                Finding(layer, el.get("id") or "?", _severity(el.get("flag")), message,
                        el.get("location"))
            )  # fmt: skip
        return out

    def validate(self, xml: bytes) -> ValidationResult:
        """All layers, in order. Not well-formed XML stops after the parse finding."""
        try:
            doc = etree.fromstring(xml, _PARSER)
        except etree.XMLSyntaxError as exc:
            return ValidationResult((Finding("xml", "XML", "fatal", str(exc)),), self.versions)
        findings = self._xsd(doc)
        text = etree.tostring(doc, encoding="unicode")
        layers: tuple[Layer, ...] = ("en16931", "peppol")
        for layer in layers:
            findings += self._schematron_layer(layer, text)
        ordered = sorted(findings, key=lambda f: (f.layer != "xsd", f.severity != "fatal"))
        return ValidationResult(tuple(ordered), self.versions)


def versions() -> dict[str, str]:
    """Pinned artefact versions, shown next to every validation result (PRD E4-S1 AC3)."""
    m: dict[str, Any] = manifest()
    return {
        "peppol_bis_commit": m["peppol_bis"]["commit"],
        "schxslt": m["schxslt"]["version"],
        "ubl_xsd": m["ubl_xsd"]["version"],
        "saxonche": m["saxonche"],
    }
