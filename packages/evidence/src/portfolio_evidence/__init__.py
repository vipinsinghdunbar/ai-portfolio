"""Evidence records, policy-as-code evaluation and the ``aigate`` CLI."""

from portfolio_evidence.models import (
    Decision,
    EvidenceRecord,
    Mode,
    Outcome,
    Policy,
    Rule,
    RuleResult,
    RuleStatus,
    Severity,
)
from portfolio_evidence.policy import evaluate, load_bundle, load_policy, policy_json_schema

__version__ = "0.0.0"

__all__ = [
    "Decision",
    "EvidenceRecord",
    "Mode",
    "Outcome",
    "Policy",
    "Rule",
    "RuleResult",
    "RuleStatus",
    "Severity",
    "evaluate",
    "load_bundle",
    "load_policy",
    "policy_json_schema",
]
