"""F0-7: draft labels never reach headline metrics; held-out access is guarded and logged."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from portfolio_core.errors import PolicyDenied, ValidationFailed
from portfolio_evalkit import (
    DataKind,
    EvalItem,
    LabelStatus,
    Split,
    bootstrap_ci,
    build_report,
    dataset_sha256,
    evaluate,
    exact_match,
    load_jsonl,
    mean,
)
from structlog.testing import capture_logs

APPROVED = {"labels_status": "approved", "labeller": "vipin", "labelled_at": "2026-12-11T10:00:00Z"}


def write(tmp_path: Path, rows: list[dict[str, Any]]) -> Path:
    p = tmp_path / "ds.jsonl"
    p.write_text("".join(json.dumps(r) + "\n" for r in rows) + "\n", encoding="utf-8")
    return p


def rows() -> list[dict[str, Any]]:
    return [
        {"id": "a", "input": 1, "expected": 1, "split": "dev", **APPROVED, "synthetic": True},
        {"id": "b", "input": 2, "expected": 2, "split": "dev", **APPROVED},
        {"id": "c", "input": 3, "expected": 99, "split": "dev"},  # draft label
        {"id": "d", "input": 4, "expected": 4, "split": "test", **APPROVED},
        {"id": "h", "input": 5, "expected": 5, "split": "heldout", **APPROVED},
    ]


def test_load_filters_split(tmp_path: Path) -> None:
    items = load_jsonl(write(tmp_path, rows()))
    assert [i.id for i in items] == ["a", "b", "c"]
    assert items[0].synthetic
    both = load_jsonl(write(tmp_path, rows()), [Split.DEV, Split.TEST])
    assert len(both) == 4


def test_heldout_needs_explicit_purpose_and_is_logged(tmp_path: Path) -> None:
    path = write(tmp_path, rows())
    with pytest.raises(PolicyDenied):
        load_jsonl(path, [Split.HELDOUT])
    with pytest.raises(PolicyDenied):
        load_jsonl(path, [Split.HELDOUT], allow_heldout=True)
    with capture_logs() as logs:
        items = load_jsonl(path, [Split.HELDOUT], allow_heldout=True, purpose="release p1-v1.0")
    assert [i.id for i in items] == ["h"]
    assert any(e["event"] == "heldout_access" and e["purpose"] == "release p1-v1.0" for e in logs)


@pytest.mark.parametrize(
    ("bad", "message"),
    [
        ('{"id": "x", "split": "dev"', "Expecting"),
        ('{"id": "x", "input": 1, "expected": 1, "split": "train"}', "split"),
        (
            '{"id": "x", "input": 1, "expected": 1, "split": "dev", "labels_status": "approved"}',
            "labeller",
        ),
    ],
)
def test_invalid_lines_are_rejected_with_location(tmp_path: Path, bad: str, message: str) -> None:
    p = tmp_path / "bad.jsonl"
    p.write_text(bad + "\n", encoding="utf-8")
    with pytest.raises(ValidationFailed, match=rf"(?s)bad\.jsonl:1: .*{message}"):
        load_jsonl(p)


def test_duplicate_ids_rejected(tmp_path: Path) -> None:
    r = rows()
    r[1]["id"] = "a"
    with pytest.raises(ValidationFailed, match="duplicate"):
        load_jsonl(write(tmp_path, r))


def test_draft_labels_excluded_from_headline(tmp_path: Path) -> None:
    items = load_jsonl(write(tmp_path, rows()))
    result = evaluate(items, lambda x: x, {"exact": exact_match})
    assert result.headline["exact"].mean == 1.0  # only a and b
    assert result.headline["exact"].n == 2
    assert result.draft_only["exact"].mean == 0.0  # c, wrong draft label
    assert result.approved_share == pytest.approx(2 / 3)


def test_crashes_score_zero_and_are_kept() -> None:
    items = [
        EvalItem(id="x", input=0, expected=1, split=Split.DEV, labels_status=LabelStatus.DRAFT)
    ]

    def boom(_: Any) -> Any:
        raise RuntimeError("no answer")

    result = evaluate(items, boom, {"exact": exact_match}, runs=2)
    assert all(r.error == "RuntimeError: no answer" for r in result.items)
    assert len(result.items) == 2
    assert result.draft_only["exact"].mean == 0.0


def test_runs_validation() -> None:
    with pytest.raises(ValueError, match="runs"):
        evaluate([], lambda x: x, {"exact": exact_match}, runs=0)
    assert evaluate([], lambda x: x, {"exact": exact_match}).approved_share == 0.0


def test_bootstrap_is_deterministic_and_brackets_mean() -> None:
    values = [0.0, 1.0] * 50
    lo, hi = bootstrap_ci(values, seed=7)
    assert (lo, hi) == bootstrap_ci(values, seed=7)
    assert lo <= mean(values) <= hi
    with pytest.raises(ValueError, match="empty"):
        bootstrap_ci([])
    with pytest.raises(ValueError, match="confidence"):
        bootstrap_ci([1.0], confidence=1.5)
    with pytest.raises(ValueError, match="empty"):
        mean([])


def test_report_marks_sample_data_and_keeps_drafts_out_of_bundle(tmp_path: Path) -> None:
    ds = write(tmp_path, rows())
    items = load_jsonl(ds)
    result = evaluate(items, lambda x: x, {"exact": exact_match}, runs=3)
    baseline = evaluate(items, lambda _: None, {"exact": exact_match})
    bundle = build_report(
        tmp_path / "out",
        use_case_id="p1-mapping",
        commit="abc123",
        split="dev",
        result=result,
        data_kind=DataKind.SAMPLE,
        baseline=baseline,
    )
    report = (tmp_path / "out" / "report.md").read_text()
    assert "not a performance claim" in report
    assert "Draft-label metrics" in report
    assert bundle.metrics == {"dev": {"exact": 1.0}}
    assert bundle.baseline == {"metrics": {"dev": {"exact": 0.0}}}
    assert bundle.runs == 3
    saved = json.loads((tmp_path / "out" / "bundle.json").read_text())
    assert saved["data_kind"] == "sample"
    assert len(dataset_sha256(ds)) == 64


def test_report_without_approved_labels_says_tbd(tmp_path: Path) -> None:
    items = [EvalItem(id="x", input=1, expected=1, split=Split.DEV)]
    result = evaluate(items, lambda x: x, {"exact": exact_match})
    bundle = build_report(
        tmp_path,
        use_case_id="p3-rul",
        commit="c",
        split="dev",
        result=result,
        data_kind=DataKind.REAL,
    )
    assert "TBD (not yet measured)" in (tmp_path / "report.md").read_text()
    assert bundle.metrics == {"dev": {}}
    assert "not a performance claim" not in (tmp_path / "report.md").read_text()
