"""Run a P1 mapper over an evaluation split and summarise per metric and per layout."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from portfolio_evalkit import EvalItem, EvalResult, Split, evaluate, load_jsonl
from portfolio_evalkit.metrics import bootstrap_ci, mean
from pydantic import BaseModel

from onboarding.ai.baseline import map_columns, suggest_transform
from onboarding.domain import load_catalogue
from onboarding.eval.metrics import METRICS
from onboarding.ingest.read import read_file

Mapper = Callable[[Path], dict[str, Any]]


def baseline_mapper(path: Path) -> dict[str, Any]:
    """Prediction of the non-AI baseline for one file (no gold information is used)."""
    columns = read_file(path)
    by_name = {c.name: c for c in columns}
    cat = load_catalogue()
    mapping = {}
    for cand in map_columns(columns).mapped:
        transform = suggest_transform(cat.get(cand.bt), by_name[cand.column])
        mapping[cand.bt] = {"column": cand.column, "transform": transform, "score": cand.score}
    return {"mapping": mapping, "samples": {c.name: list(c.examples) for c in columns}}


class LayoutRow(BaseModel):
    template_id: str
    n: int
    metrics: dict[str, float]


class P1Evaluation(BaseModel):
    """evalkit result plus the per-layout table and CIs over layouts (testing plan §3.4)."""

    split: str
    result: EvalResult
    per_layout: list[LayoutRow]
    over_layouts: dict[str, dict[str, float | tuple[float, float]]]
    worst: list[dict[str, Any]]


def run(
    eval_root: Path, split: Split = Split.DEV, mapper: Mapper = baseline_mapper, runs: int = 1
) -> P1Evaluation:
    """Evaluate ``mapper`` on ``split`` (dev or test; held-out is refused by evalkit)."""
    items = load_jsonl(eval_root / f"{split.value}.jsonl", [split])
    if not items:
        raise ValueError(f"no items in {split.value}")
    result = evaluate(items, lambda inp: mapper(eval_root / inp["file"]), METRICS, runs=runs)
    template_of = {i.id: i.input["template_id"] for i in items}
    per: dict[str, dict[str, list[float]]] = {}
    for r in result.items:
        bucket = per.setdefault(template_of[r.item_id], {m: [] for m in METRICS})
        for m, v in r.scores.items():
            bucket[m].append(v)
    rows = [
        LayoutRow(
            template_id=t,
            n=len(v["field_mapping_accuracy"]),
            metrics={m: mean(x) for m, x in v.items()},
        )
        for t, v in sorted(per.items())
    ]
    over: dict[str, dict[str, float | tuple[float, float]]] = {}
    for m in METRICS:
        values = [row.metrics[m] for row in rows]
        over[m] = {"mean": mean(values), "ci95": bootstrap_ci(values)}
    return P1Evaluation(
        split=split.value,
        result=result,
        per_layout=rows,
        over_layouts=over,
        worst=_worst(items, result),
    )


def _worst(items: list[EvalItem], result: EvalResult, k: int = 5) -> list[dict[str, Any]]:
    """The k items with the lowest field-mapping accuracy (for the error analysis section)."""
    ranked = sorted(result.items, key=lambda r: r.scores.get("field_mapping_accuracy", 0.0))
    return [
        {
            "item_id": r.item_id,
            "field_mapping_accuracy": r.scores.get("field_mapping_accuracy"),
            "error": r.error,
        }
        for r in ranked[:k]
    ]
