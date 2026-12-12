"""Load, validate and evaluate release policies. Pure functions, no I/O beyond loading."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import yaml
from portfolio_core.errors import ValidationFailed
from portfolio_evalkit.report import ResultsBundle
from pydantic import ValidationError

from portfolio_evidence.models import (
    Decision,
    Mode,
    Outcome,
    Policy,
    Rule,
    RuleResult,
    RuleStatus,
    Severity,
)

TOLERANCE = 1e-9
SCHEMA_PATH = Path(__file__).with_name("policy_schema.json")


def policy_json_schema() -> dict[str, Any]:
    """JSON Schema of the policy format (kept in ``policy_schema.json``)."""
    return Policy.model_json_schema()


def load_policy(path: Path) -> Policy:
    """Read and validate a YAML policy; unknown keys are errors."""
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        return Policy.model_validate(raw)
    except (yaml.YAMLError, ValidationError) as exc:
        raise ValidationFailed(f"invalid policy {path}: {exc}") from exc


def load_bundle(path: Path) -> ResultsBundle:
    """Read a results bundle (``bundle.json`` or a directory containing it)."""
    file = path / "bundle.json" if path.is_dir() else path
    try:
        return ResultsBundle.model_validate(json.loads(file.read_text(encoding="utf-8")))
    except (OSError, json.JSONDecodeError, ValidationError) as exc:
        raise ValidationFailed(f"invalid results bundle {file}: {exc}") from exc


def _compare(op: str, observed: float, threshold: float) -> bool:
    if op == "==":
        return math.isclose(observed, threshold, abs_tol=TOLERANCE)
    if op == "<=":
        return observed <= threshold + TOLERANCE
    return observed >= threshold - TOLERANCE  # ">=" and both delta ops


def _metric(bundle: ResultsBundle | None, split: str, metric: str) -> float | None:
    if bundle is None:
        return None
    return bundle.metrics.get(split, {}).get(metric)


def _baseline(bundle: ResultsBundle, split: str, metric: str) -> float | None:
    metrics = bundle.baseline.get("metrics", {})
    value = metrics.get(split, {}).get(metric) if isinstance(metrics, dict) else None
    return float(value) if value is not None else None


def _evaluate_rule(
    policy: Policy, rule: Rule, bundle: ResultsBundle, previous: ResultsBundle | None
) -> RuleResult:
    blocking = rule.severity is Severity.BLOCKING and policy.effective_mode(rule) is Mode.ENFORCING
    observed = _metric(bundle, rule.split, rule.metric)
    if observed is None:
        return RuleResult(
            id=rule.id,
            status=RuleStatus.FAIL,
            blocking=blocking,
            threshold=rule.threshold,
            reason=f"metric {rule.metric!r} missing for split {rule.split!r}",
        )
    reason_prefix = ""
    value = observed
    if rule.op == "delta_vs_baseline>=":
        base = _baseline(bundle, rule.split, rule.metric)
        if base is None:
            return RuleResult(
                id=rule.id,
                status=RuleStatus.FAIL,
                blocking=blocking,
                threshold=rule.threshold,
                reason="baseline metric missing",
            )
        value, reason_prefix = observed - base, f"vs baseline {base:.4f}: "
    elif rule.op == "delta_vs_previous>=":
        prev = _metric(previous, rule.split, rule.metric)
        if prev is None:
            return RuleResult(
                id=rule.id,
                status=RuleStatus.SKIPPED,
                blocking=False,
                threshold=rule.threshold,
                reason="no previous release to compare (first release)",
            )
        value, reason_prefix = observed - prev, f"vs previous {prev:.4f}: "
    ok = _compare(rule.op, value, rule.threshold)
    advisory = "" if blocking else " (advisory)"
    return RuleResult(
        id=rule.id,
        status=RuleStatus.PASS if ok else RuleStatus.FAIL,
        blocking=blocking,
        observed=round(value, 4),
        threshold=rule.threshold,
        reason=f"{reason_prefix}{value:.4f} {rule.op} {rule.threshold}{advisory}",
    )


def evaluate(
    policy: Policy, bundle: ResultsBundle, previous: ResultsBundle | None = None
) -> Decision:
    """Evaluate ``bundle`` against ``policy`` (semantics: P2 technical design §3)."""
    if bundle.use_case_id != policy.use_case_id:
        raise ValidationFailed(
            f"bundle is for {bundle.use_case_id!r}, policy for {policy.use_case_id!r}"
        )
    enforcing = policy.mode is Mode.ENFORCING
    results: list[RuleResult] = []
    present = {a.type for a in bundle.artefacts if a.sha256}
    for req in policy.requires:
        results.append(
            RuleResult(
                id=f"requires:{req}",
                status=RuleStatus.PASS if req in present else RuleStatus.FAIL,
                blocking=enforcing,
                reason="present with hash" if req in present else "required artefact missing",
            )
        )
    if policy.labels:
        for split in sorted({r.split for r in policy.rules}):
            share = bundle.labels.get("approved_share", {}).get(split)
            if share is None:
                continue  # split not evaluated in this bundle; its rules fail as missing
            ok = share >= policy.labels.min_approved_share - TOLERANCE
            results.append(
                RuleResult(
                    id=f"labels:{split}",
                    status=RuleStatus.PASS if ok else RuleStatus.FAIL,
                    blocking=enforcing,
                    observed=share,
                    threshold=policy.labels.min_approved_share,
                    reason=f"approved label share {share:.2%}",
                )
            )
    results += [_evaluate_rule(policy, r, bundle, previous) for r in policy.rules]
    failed = [r for r in results if r.status is RuleStatus.FAIL]
    if any(r.blocking for r in failed):
        outcome = Outcome.FAIL
    elif failed:
        outcome = Outcome.ADVISORY_FAIL
    else:
        outcome = Outcome.PASS
    return Decision(
        use_case_id=policy.use_case_id,
        policy_version=policy.version,
        outcome=outcome,
        results=results,
        data_kind=bundle.data_kind.value,
    )
