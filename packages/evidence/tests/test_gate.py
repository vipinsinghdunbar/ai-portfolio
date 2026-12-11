"""F0-6: policy schema validation, evaluation semantics and ``aigate`` exit codes."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
import yaml
from portfolio_core.errors import ValidationFailed
from portfolio_evalkit.report import Artefact, DataKind, ResultsBundle
from portfolio_evidence import (
    EvidenceRecord,
    Outcome,
    RuleStatus,
    evaluate,
    load_bundle,
    load_policy,
    policy_json_schema,
)
from portfolio_evidence.cli import app
from portfolio_evidence.policy import SCHEMA_PATH
from typer.testing import CliRunner

ROOT = Path(__file__).resolve().parents[3]
runner = CliRunner()


def policy_dict(**over: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "use_case_id": "p1-mapping",
        "version": 1,
        "owner": "vipin",
        "mode": "enforcing",
        "requires": ["evaluation_report"],
        "labels": {"min_approved_share": 1.0},
        "rules": [
            {
                "id": "R1",
                "metric": "acc",
                "op": ">=",
                "threshold": 0.9,
                "split": "test",
                "severity": "blocking",
                "description": "accuracy",
            },
            {
                "id": "R2",
                "metric": "cost",
                "op": "<=",
                "threshold": 0.5,
                "split": "test",
                "severity": "warning",
                "description": "cost",
            },
            {
                "id": "R3",
                "metric": "acc",
                "op": "delta_vs_baseline>=",
                "threshold": 0.0,
                "split": "test",
                "severity": "blocking",
                "description": "beats baseline",
            },
            {
                "id": "R4",
                "metric": "acc",
                "op": "delta_vs_previous>=",
                "threshold": -0.01,
                "split": "test",
                "severity": "blocking",
                "description": "no regression",
            },
        ],
    }
    base.update(over)
    return base


def bundle(
    acc: float = 0.95,
    cost: float = 0.1,
    base: float = 0.8,
    share: float = 1.0,
    report: bool = True,
    use_case: str = "p1-mapping",
) -> ResultsBundle:
    arts = [Artefact(type="evaluation_report", path="r.md", sha256="ab" * 32)] if report else []
    return ResultsBundle(
        use_case_id=use_case,
        commit="c",
        data_kind=DataKind.SAMPLE,
        artefacts=arts,
        labels={"approved_share": {"test": share}},
        metrics={"test": {"acc": acc, "cost": cost}},
        baseline={"metrics": {"test": {"acc": base}}},
        runs=3,
        items_path="items.jsonl",
    )


def write_policy(tmp: Path, data: dict[str, Any]) -> Path:
    p = tmp / "policy.yaml"
    p.write_text(yaml.safe_dump(data), encoding="utf-8")
    return p


def write_bundle(tmp: Path, b: ResultsBundle, name: str = "out") -> Path:
    d = tmp / name
    d.mkdir()
    (d / "bundle.json").write_text(json.dumps(b.model_dump(mode="json")), encoding="utf-8")
    return d


def statuses(decision: Any) -> dict[str, RuleStatus]:
    return {r.id: r.status for r in decision.results}


def test_all_pass_and_first_release_skips_previous(tmp_path: Path) -> None:
    d = evaluate(load_policy(write_policy(tmp_path, policy_dict())), bundle())
    assert d.outcome is Outcome.PASS
    assert statuses(d)["R4"] is RuleStatus.SKIPPED
    assert d.data_kind == "sample"


def test_blocking_failure_fails(tmp_path: Path) -> None:
    d = evaluate(load_policy(write_policy(tmp_path, policy_dict())), bundle(acc=0.85, base=0.8))
    assert d.outcome is Outcome.FAIL
    assert statuses(d)["R1"] is RuleStatus.FAIL


def test_warning_failure_is_advisory_only(tmp_path: Path) -> None:
    d = evaluate(load_policy(write_policy(tmp_path, policy_dict())), bundle(cost=0.9))
    assert d.outcome is Outcome.ADVISORY_FAIL


def test_provisional_and_advisory_modes_never_block(tmp_path: Path) -> None:
    pd = policy_dict()
    pd["rules"][0]["provisional"] = True
    d = evaluate(load_policy(write_policy(tmp_path, pd)), bundle(acc=0.85, base=0.8))
    assert d.outcome is Outcome.ADVISORY_FAIL
    pd2 = policy_dict(mode="advisory")
    d2 = evaluate(load_policy(write_policy(tmp_path, pd2)), bundle(acc=0.1, report=False))
    assert d2.outcome is Outcome.ADVISORY_FAIL


def test_delta_vs_baseline_and_previous(tmp_path: Path) -> None:
    pol = load_policy(write_policy(tmp_path, policy_dict()))
    worse_than_baseline = evaluate(pol, bundle(acc=0.95, base=0.96))
    assert statuses(worse_than_baseline)["R3"] is RuleStatus.FAIL
    regressed = evaluate(pol, bundle(acc=0.95), previous=bundle(acc=0.97))
    assert statuses(regressed)["R4"] is RuleStatus.FAIL
    held = evaluate(pol, bundle(acc=0.95), previous=bundle(acc=0.955))
    assert statuses(held)["R4"] is RuleStatus.PASS


def test_missing_metric_baseline_artefact_and_labels_fail(tmp_path: Path) -> None:
    pol = load_policy(write_policy(tmp_path, policy_dict()))
    b = bundle(report=False, share=0.8).model_copy(
        update={"metrics": {"test": {"cost": 0.1}}, "baseline": {}}
    )
    s = statuses(evaluate(pol, b))
    assert s["requires:evaluation_report"] is RuleStatus.FAIL
    assert s["labels:test"] is RuleStatus.FAIL
    assert s["R1"] is RuleStatus.FAIL
    assert s["R3"] is RuleStatus.FAIL


def test_equality_uses_tolerance(tmp_path: Path) -> None:
    pd = policy_dict(
        rules=[
            {
                "id": "E",
                "metric": "acc",
                "op": "==",
                "threshold": 1.0,
                "split": "test",
                "severity": "blocking",
                "description": "all",
            }
        ]
    )
    pol = load_policy(write_policy(tmp_path, pd))
    assert evaluate(pol, bundle(acc=1.0 - 1e-12)).outcome is Outcome.PASS
    assert evaluate(pol, bundle(acc=0.999)).outcome is Outcome.FAIL


def test_use_case_mismatch_rejected(tmp_path: Path) -> None:
    pol = load_policy(write_policy(tmp_path, policy_dict()))
    with pytest.raises(ValidationFailed, match="bundle is for"):
        evaluate(pol, bundle(use_case="p3-rul"))


@pytest.mark.parametrize(
    "mutate",
    [
        lambda p: p.update(unknown_key=1),
        lambda p: p["rules"][0].update(op=">"),
        lambda p: p["rules"][0].update(severity="fatal"),
        lambda p: p.update(rules=[]),
    ],
)
def test_schema_rejects_invalid_policies(tmp_path: Path, mutate: Any) -> None:
    pd = policy_dict()
    mutate(pd)
    with pytest.raises(ValidationFailed, match="invalid policy"):
        load_policy(write_policy(tmp_path, pd))


def test_bad_yaml_and_bad_bundle(tmp_path: Path) -> None:
    p = tmp_path / "x.yaml"
    p.write_text("a: [", encoding="utf-8")
    with pytest.raises(ValidationFailed):
        load_policy(p)
    with pytest.raises(ValidationFailed, match="invalid results bundle"):
        load_bundle(tmp_path / "missing.json")


def test_repository_policies_are_valid_and_schema_file_in_sync() -> None:
    for name in ("p1-mapping", "p2-judge", "p3-rul"):
        pol = load_policy(ROOT / "policies" / f"{name}.yaml")
        assert pol.use_case_id == name
    assert json.loads(SCHEMA_PATH.read_text()) == policy_json_schema()


def test_cli_exit_codes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pol = write_policy(tmp_path, policy_dict())
    good = write_bundle(tmp_path, bundle(), "good")
    bad = write_bundle(tmp_path, bundle(acc=0.5), "bad")
    warn = write_bundle(tmp_path, bundle(cost=2.0), "warn")
    prev = write_bundle(tmp_path, bundle(acc=0.99), "prev")
    args = ["check", "--use-case", "p1-mapping", "--policy", str(pol), "--results"]
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    r = runner.invoke(app, [*args, str(good), "--comment-pr"])
    assert r.exit_code == 0, r.output
    assert "passed" in summary.read_text()
    assert runner.invoke(app, [*args, str(bad)]).exit_code == 1
    w = runner.invoke(app, [*args, str(warn)])
    assert w.exit_code == 0
    assert "advisory" in w.output
    assert runner.invoke(app, [*args, str(good), "--previous", str(prev)]).exit_code == 1
    wrong = ["check", "--use-case", "p3-rul", "--policy", str(pol), "--results", str(good)]
    assert runner.invoke(app, wrong).exit_code == 2


def test_cli_policy_lint(tmp_path: Path) -> None:
    ok = runner.invoke(app, ["policy", "lint", str(ROOT / "policies" / "p1-mapping.yaml")])
    assert ok.exit_code == 0
    broken = write_policy(tmp_path, {"use_case_id": "x"})
    assert runner.invoke(app, ["policy", "lint", str(broken)]).exit_code == 2


def test_cli_eval_needs_registered_evaluator_and_refuses_heldout(tmp_path: Path) -> None:
    r = runner.invoke(
        app, ["eval", "--use-case", "p1-mapping", "--split", "dev", "--out", str(tmp_path)]
    )
    assert r.exit_code == 3  # no evaluator registered
    h = runner.invoke(app, ["eval", "--use-case", "p1-mapping", "--split", "heldout"])
    assert h.exit_code == 2


def test_cli_eval_runs_registered_evaluator(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[str, Path]] = []

    class EP:
        name = "demo"

        def load(self) -> Any:
            return lambda split, out: calls.append((split, out))

    monkeypatch.setattr("portfolio_evidence.cli.entry_points", lambda group: [EP()])
    r = runner.invoke(app, ["eval", "--use-case", "demo", "--split", "dev", "--out", str(tmp_path)])
    assert r.exit_code == 0
    assert calls == [("dev", tmp_path)]


def test_evidence_record_defaults() -> None:
    rec = EvidenceRecord(
        use_case_id="p1-mapping", artefact_type="prompt", artefact_version="v1", decision="pass"
    )
    assert len(rec.id) == 26
