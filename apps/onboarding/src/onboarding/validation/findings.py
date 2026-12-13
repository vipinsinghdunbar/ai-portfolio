"""Validation findings and results, shared by every layer."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Layer = Literal["xml", "xsd", "en16931", "peppol", "reconcile"]
Severity = Literal["fatal", "warning", "information"]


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
