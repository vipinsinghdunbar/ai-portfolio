"""Run a predictor over evaluation items and score it, keeping draft labels out of headlines."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from pydantic import BaseModel

from portfolio_evalkit.dataset import EvalItem, LabelStatus
from portfolio_evalkit.metrics import bootstrap_ci, mean

Predictor = Callable[[Any], Any]
Metric = Callable[[Any, Any], float]


class ItemResult(BaseModel):
    """Score of one item in one run."""

    item_id: str
    run: int
    labels_status: LabelStatus
    scores: dict[str, float]
    error: str | None = None


class MetricSummary(BaseModel):
    """Mean and 95% bootstrap interval of one metric over a set of items."""

    mean: float
    ci95: tuple[float, float]
    n: int


class EvalResult(BaseModel):
    """Headline metrics use approved labels only; draft-label metrics are reported apart."""

    runs: int
    headline: dict[str, MetricSummary]
    draft_only: dict[str, MetricSummary]
    approved_share: float
    items: list[ItemResult]


def _summarise(results: Sequence[ItemResult], names: Sequence[str]) -> dict[str, MetricSummary]:
    out: dict[str, MetricSummary] = {}
    for name in names:
        per_item: dict[str, list[float]] = {}
        for r in results:
            per_item.setdefault(r.item_id, []).append(r.scores[name])
        values = [mean(v) for v in per_item.values()]  # average runs per item first
        if values:
            out[name] = MetricSummary(mean=mean(values), ci95=bootstrap_ci(values), n=len(values))
    return out


def evaluate(
    items: Sequence[EvalItem],
    predict: Predictor,
    metrics: Mapping[str, Metric],
    *,
    runs: int = 1,
) -> EvalResult:
    """Score ``predict`` on ``items`` ``runs`` times.

    A prediction that raises scores 0 on every metric and keeps the error message, so crashes
    lower the score instead of disappearing from it.
    """
    if runs < 1:
        raise ValueError("runs must be >= 1")
    results: list[ItemResult] = []
    for run in range(runs):
        for item in items:
            try:
                prediction = predict(item.input)
                scores = {n: float(m(prediction, item.expected)) for n, m in metrics.items()}
                error = None
            except Exception as exc:
                scores = dict.fromkeys(metrics, 0.0)
                error = f"{type(exc).__name__}: {exc}"
            results.append(
                ItemResult(
                    item_id=item.id,
                    run=run,
                    labels_status=item.labels_status,
                    scores=scores,
                    error=error,
                )
            )
    approved = [r for r in results if r.labels_status is LabelStatus.APPROVED]
    drafts = [r for r in results if r.labels_status is LabelStatus.DRAFT]
    n_approved = sum(1 for i in items if i.labels_status is LabelStatus.APPROVED)
    return EvalResult(
        runs=runs,
        headline=_summarise(approved, list(metrics)),
        draft_only=_summarise(drafts, list(metrics)),
        approved_share=n_approved / len(items) if items else 0.0,
        items=results,
    )


def exact_match(prediction: Any, expected: Any) -> float:
    """1.0 if prediction equals expected, else 0.0."""
    return 1.0 if prediction == expected else 0.0
