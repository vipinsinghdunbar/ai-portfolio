"""Markdown summary of a gate decision, for PR comments and CI job summaries."""

from __future__ import annotations

from portfolio_evidence.models import Decision, Outcome, RuleStatus

_ICON = {RuleStatus.PASS: "✅", RuleStatus.FAIL: "❌", RuleStatus.SKIPPED: "⏭️"}
_HEAD = {
    Outcome.PASS: "✅ Release gate passed",
    Outcome.FAIL: "❌ Release gate failed",
    Outcome.ADVISORY_FAIL: "⚠️ Release gate passed with advisory failures",
}


def decision_markdown(decision: Decision) -> str:
    """Render ``decision`` as a Markdown table."""
    lines = [
        f"### {_HEAD[decision.outcome]}: `{decision.use_case_id}` "
        f"(policy v{decision.policy_version})",
        "",
    ]
    if decision.data_kind == "sample":
        lines += ["> Sample data — not a performance claim (D-0012).", ""]
    lines += ["| | Check | Blocking | Detail |", "|---|---|---|---|"]
    for r in decision.results:
        lines.append(
            f"| {_ICON[r.status]} | {r.id} | {'yes' if r.blocking else 'no'} | {r.reason} |"
        )
    return "\n".join(lines) + "\n"
