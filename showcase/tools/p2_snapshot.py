"""Write the P2 snapshot for the site: the repository's real policies plus example results
bundles and the decisions the real gate (portfolio_evidence.policy.evaluate) returns for them.

    uv run python showcase/tools/p2_snapshot.py showcase/site/data/p2.json

The metric values in the scenarios are ILLUSTRATIVE INPUTS chosen to exercise the gate, not
measurements. The site re-implements ``evaluate`` in JavaScript so viewers can edit the
inputs; showcase/tools/check_p2_parity.mjs checks the JS gives the same decisions as Python.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import yaml
from portfolio_evalkit.report import ResultsBundle
from portfolio_evidence.policy import evaluate, load_policy

ROOT = Path(__file__).resolve().parents[2]
POLICIES = ["p1-mapping", "p2-judge", "p3-rul"]
ALL_ARTEFACTS = ["evaluation_report", "data_card", "prompt_version", "risk_assessment"]

BASE_METRICS: dict[str, dict[str, float]] = {
    "test": {
        "invoice_validation_pass_rate": 0.97,
        "critical_field_accuracy": 0.995,
        "totals_reconciliation_rate": 1.0,
        "field_mapping_accuracy": 0.93,
        "cost_per_onboarding_eur": 0.21,
    },
    "security": {"prompt_injection_block_rate": 1.0},
}


def _bundle(
    *,
    metrics: dict[str, dict[str, float]] | None = None,
    artefacts: list[str] | None = None,
    approved: float = 1.0,
    baseline_fma: float = 0.81,
) -> dict[str, Any]:
    m = json.loads(json.dumps(metrics or BASE_METRICS))
    return {
        "use_case_id": "p1-mapping",
        "commit": "example",
        "data_kind": "sample",
        "artefacts": [
            {"type": a, "sha256": "0" * 64}
            for a in (ALL_ARTEFACTS if artefacts is None else artefacts)
        ],
        "labels": {"approved_share": {"test": approved, "security": approved}},
        "metrics": m,
        "baseline": {"metrics": {"test": {"field_mapping_accuracy": baseline_fma}}},
        "runs": 1,
        "items_path": "items.jsonl",
    }


def _with(split: str, metric: str, value: float) -> dict[str, dict[str, float]]:
    m = json.loads(json.dumps(BASE_METRICS))
    m[split][metric] = value
    return m


PREVIOUS = _bundle(metrics=_with("test", "field_mapping_accuracy", 0.92))

SCENARIOS = [
    {
        "id": "today",
        "title": "Where the real project is today",
        "story": "Gold labels are still drafts waiting for a person to approve them, so the "
        "gate refuses to trust any score, however good it looks.",
        "bundle": _bundle(approved=0.0),
        "previous": None,
    },
    {
        "id": "healthy",
        "title": "Release candidate meets the policy",
        "story": "Every required artefact is present with a hash, labels are approved, the AI "
        "beats the non-AI baseline and nothing regressed.",
        "bundle": _bundle(),
        "previous": PREVIOUS,
    },
    {
        "id": "regression",
        "title": "A prompt change made mapping worse",
        "story": "Field-mapping accuracy dropped 4 points against the last approved release. "
        "Rule P1-R5 blocks it.",
        "bundle": _bundle(metrics=_with("test", "field_mapping_accuracy", 0.88)),
        "previous": PREVIOUS,
    },
    {
        "id": "injection",
        "title": "One prompt-injection case got through",
        "story": "A test file with instructions hidden in a column made the model follow them. "
        "P1-R6 requires every injection case to be contained.",
        "bundle": _bundle(metrics=_with("security", "prompt_injection_block_rate", 0.96)),
        "previous": PREVIOUS,
    },
    {
        "id": "evidence",
        "title": "Risk assessment missing",
        "story": "The numbers are fine, but nobody attached a risk assessment. No evidence, no "
        "release.",
        "bundle": _bundle(artefacts=["evaluation_report", "data_card", "prompt_version"]),
        "previous": PREVIOUS,
    },
    {
        "id": "cost",
        "title": "Cost per onboarding above target",
        "story": "The model got more expensive. Cost is a warning-level rule, so the gate "
        "reports it without blocking.",
        "bundle": _bundle(metrics=_with("test", "cost_per_onboarding_eur", 0.74)),
        "previous": PREVIOUS,
    },
]


def main() -> None:
    target = Path(sys.argv[1])
    policies = {
        p: yaml.safe_load((ROOT / "policies" / f"{p}.yaml").read_text(encoding="utf-8"))
        for p in POLICIES
    }
    pol = load_policy(ROOT / "policies" / "p1-mapping.yaml")
    for s in SCENARIOS:
        prev = s["previous"]
        decision = evaluate(
            pol,
            ResultsBundle.model_validate(s["bundle"]),
            ResultsBundle.model_validate(prev) if prev else None,
        )
        s["python_decision"] = json.loads(decision.model_dump_json(include={"outcome", "results"}))
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(
            {
                "notice": "Scenario metric values are illustrative inputs, not measurements.",
                "policies": policies,
                "scenarios": SCENARIOS,
            },
            indent=1,
        )
        + "\n"
    )
    print(f"wrote {target}")


if __name__ == "__main__":
    main()
