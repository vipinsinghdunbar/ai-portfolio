"""Results bundle (consumed by ``aigate``) and the Markdown evaluation report."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

from portfolio_core.timeutil import utcnow
from pydantic import BaseModel, Field

from portfolio_evalkit.runner import EvalResult

SAMPLE_NOTICE = "Sample data — not a performance claim (D-0012)."


class DataKind(StrEnum):
    """Whether results come from synthetic sample data or real data (plug-and-play, D-0012)."""

    SAMPLE = "sample"
    REAL = "real"


class Artefact(BaseModel):
    """A versioned input to the evaluation (prompt, model alias, dataset, report)."""

    type: str
    name: str | None = None
    version: str | None = None
    path: str | None = None
    resolved: str | None = None
    sha256: str | None = None


class ResultsBundle(BaseModel):
    """Bundle format 1.0, see docs/products/p2-release-gate/03-technical-design.md §4."""

    bundle_version: str = "1.0"
    use_case_id: str
    commit: str
    created_at: datetime = Field(default_factory=utcnow)
    data_kind: DataKind
    artefacts: list[Artefact] = []
    labels: dict[str, dict[str, float]] = {}
    metrics: dict[str, dict[str, float]] = {}
    intervals: dict[str, dict[str, tuple[float, float]]] = {}
    baseline: dict[str, Any] = {}
    runs: int
    items_path: str


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_report(
    out_dir: Path,
    *,
    use_case_id: str,
    commit: str,
    split: str,
    result: EvalResult,
    data_kind: DataKind,
    artefacts: list[Artefact] | None = None,
    baseline: EvalResult | None = None,
) -> ResultsBundle:
    """Write ``items.jsonl``, ``report.md`` and ``bundle.json`` to ``out_dir``.

    Only headline (approved-label) metrics enter the bundle's ``metrics``; draft-label numbers
    appear in the Markdown report, clearly marked, and nowhere else.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    items_path = out_dir / "items.jsonl"
    items_path.write_text(
        "".join(r.model_dump_json() + "\n" for r in result.items), encoding="utf-8"
    )

    lines = [f"# Evaluation report: {use_case_id} ({split})", ""]
    if data_kind is DataKind.SAMPLE:
        lines += [f"> **{SAMPLE_NOTICE}**", ""]
    lines += [
        f"Commit `{commit}` · runs: {result.runs} · approved labels: {result.approved_share:.0%}",
        "",
        "## Headline metrics (approved labels only)",
        "",
    ]
    if result.headline:
        lines += ["| Metric | Mean | 95% CI | n | Baseline |", "|---|---|---|---|---|"]
        for name, s in result.headline.items():
            base = baseline.headline.get(name) if baseline else None
            base_txt = f"{base.mean:.3f}" if base else "—"
            ci = f"[{s.ci95[0]:.3f}, {s.ci95[1]:.3f}]"
            lines.append(f"| {name} | {s.mean:.3f} | {ci} | {s.n} | {base_txt} |")
    else:
        lines.append("TBD (not yet measured): no items with approved labels.")
    if result.draft_only:
        lines += ["", "## Draft-label metrics (not a headline, not for claims)", ""]
        for name, s in result.draft_only.items():
            lines.append(f"- {name}: {s.mean:.3f} (n={s.n})")
    errors = [r for r in result.items if r.error]
    lines += ["", f"## Failures kept in the report: {len(errors)}", ""]
    lines += [f"- `{r.item_id}` run {r.run}: {r.error}" for r in errors[:50]]
    report_path = out_dir / "report.md"
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    all_artefacts = [
        *(artefacts or []),
        Artefact(type="evaluation_report", path=str(report_path), sha256=_sha(report_path)),
    ]
    bundle = ResultsBundle(
        use_case_id=use_case_id,
        commit=commit,
        data_kind=data_kind,
        artefacts=all_artefacts,
        labels={"approved_share": {split: result.approved_share}},
        metrics={split: {k: v.mean for k, v in result.headline.items()}},
        intervals={split: {k: v.ci95 for k, v in result.headline.items()}},
        baseline=(
            {"metrics": {split: {k: v.mean for k, v in baseline.headline.items()}}}
            if baseline
            else {}
        ),
        runs=result.runs,
        items_path=str(items_path),
    )
    (out_dir / "bundle.json").write_text(
        json.dumps(bundle.model_dump(mode="json"), indent=2), encoding="utf-8"
    )
    return bundle
