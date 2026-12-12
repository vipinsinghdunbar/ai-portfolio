"""Policy, rule, decision and evidence-record models (P2 technical design §3)."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any, Literal

from portfolio_core.ids import new_id
from portfolio_core.timeutil import utcnow
from pydantic import BaseModel, ConfigDict, Field

Op = Literal[">=", "<=", "==", "delta_vs_baseline>=", "delta_vs_previous>="]


class Mode(StrEnum):
    """``enforcing`` rules can block a release; ``advisory`` rules only report."""

    ENFORCING = "enforcing"
    ADVISORY = "advisory"


class Severity(StrEnum):
    """``blocking`` failures fail the release (in enforcing mode); ``warning`` never blocks."""

    BLOCKING = "blocking"
    WARNING = "warning"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Rule(_Strict):
    """One threshold check on one metric of one split."""

    id: str
    metric: str
    op: Op
    threshold: float
    split: str
    severity: Severity
    description: str
    mode: Mode | None = None
    provisional: bool = Field(
        default=False,
        description="Threshold chosen before any measurement; evaluated as advisory until "
        "Vipin confirms it in the decision log.",
    )
    override: Literal["allowed", "never"] = "allowed"


class Labels(_Strict):
    """Minimum share of human-approved labels in every split a rule uses."""

    min_approved_share: float = Field(ge=0, le=1)


class Budget(_Strict):
    """Monthly cost ceiling for the use case's gateway key."""

    monthly_eur: float = Field(ge=0)


class Policy(_Strict):
    """A release policy for one AI use case."""

    use_case_id: str
    version: int = Field(ge=1)
    owner: str
    mode: Mode = Mode.ENFORCING
    requires: list[str] = []
    labels: Labels | None = None
    budget: Budget | None = None
    rules: list[Rule] = Field(min_length=1)

    def effective_mode(self, rule: Rule) -> Mode:
        """Rule mode, else policy mode; provisional thresholds are always advisory."""
        if rule.provisional:
            return Mode.ADVISORY
        return rule.mode or self.mode


class RuleStatus(StrEnum):
    """Outcome of one rule."""

    PASS = "pass"  # noqa: S105 - status value, not a password
    FAIL = "fail"
    SKIPPED = "skipped"


class RuleResult(BaseModel):
    """Result of evaluating one rule or requirement."""

    id: str
    status: RuleStatus
    blocking: bool
    observed: float | None = None
    threshold: float | None = None
    reason: str


class Outcome(StrEnum):
    """Release decision."""

    PASS = "pass"  # noqa: S105
    FAIL = "fail"
    ADVISORY_FAIL = "advisory_fail"


class Decision(BaseModel):
    """The gate's decision for one results bundle against one policy."""

    use_case_id: str
    policy_version: int
    outcome: Outcome
    results: list[RuleResult]
    data_kind: str | None = None
    created_at: datetime = Field(default_factory=utcnow)


class EvidenceRecord(BaseModel):
    """What products push to the P2 evidence API after an evaluation or release."""

    id: str = Field(default_factory=new_id)
    use_case_id: str
    artefact_type: Literal["prompt", "model", "mapping", "policy", "dataset", "code"]
    artefact_version: str
    dataset_version: str | None = None
    metrics: dict[str, Any] = {}
    thresholds: dict[str, Any] = {}
    decision: Literal["pass", "fail", "override"]
    approver_id: str | None = None
    override_reason: str | None = None
    created_at: datetime = Field(default_factory=utcnow)
    links: list[str] = []
