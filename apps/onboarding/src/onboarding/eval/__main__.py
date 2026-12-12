"""P1 evaluation CLI.

    python -m onboarding.eval --data data/eval/p1 --split dev --out reports/p1

Writes ``evaluation.json`` and ``per_layout.md``. Results on synthetic data are functional
checks of the software, never product performance claims (D-0012).
"""

from __future__ import annotations

import argparse
from pathlib import Path

from portfolio_evalkit import Split

from onboarding.eval.runner import run

NOTICE = "SAMPLE DATA: synthetic layouts with draft labels; not a performance claim (D-0012)."


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", type=Path, default=Path("data/eval/p1"))
    ap.add_argument("--split", choices=["dev", "test"], default="dev")
    ap.add_argument("--out", type=Path, default=Path("reports/p1"))
    args = ap.parse_args(argv)
    ev = run(args.data, Split(args.split))
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "evaluation.json").write_text(ev.model_dump_json(indent=2))
    metrics = list(ev.over_layouts)
    lines = [
        f"# P1 baseline evaluation ({ev.split})",
        "",
        NOTICE,
        "",
        "| layout | n | " + " | ".join(metrics) + " |",
        "|---|---|" + "---|" * len(metrics),
    ]
    for row in ev.per_layout:
        lines.append(
            f"| {row.template_id} | {row.n} | "
            + " | ".join(f"{row.metrics[m]:.3f}" for m in metrics)
            + " |"
        )
    lines.append("")
    for m, s in ev.over_layouts.items():
        lo, hi = s["ci95"]  # type: ignore[misc]
        lines.append(
            f"- {m}: mean {s['mean']:.3f} (95% bootstrap CI over layouts {lo:.3f}-{hi:.3f})"
        )
    (args.out / "per_layout.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
