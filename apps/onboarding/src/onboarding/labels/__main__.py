"""``python -m onboarding.labels``: list review state or apply decisions to the datasets.

python -m onboarding.labels status
python -m onboarding.labels apply [--eval-root data/eval/p1] [--heldout-root ...]
"""

from __future__ import annotations

import argparse
from pathlib import Path

from portfolio_evalkit.dataset import Split

from onboarding.labels.service import apply_decisions, list_labels
from onboarding.repository.db import make_engine
from onboarding.settings import OnboardingSettings


def main(argv: list[str] | None = None) -> int:
    settings = OnboardingSettings()
    ap = argparse.ArgumentParser(prog="python -m onboarding.labels", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status", help="print the review state of every template")
    apply = sub.add_parser("apply", help="mark dataset items approved where decisions allow")
    apply.add_argument("--eval-root", type=Path, default=settings.eval_root)
    apply.add_argument("--heldout-root", type=Path, default=settings.heldout_root)
    args = ap.parse_args(argv)
    engine = make_engine(settings.database_url)
    with engine.begin() as conn:
        if args.cmd == "status":
            for row in list_labels(conn):
                by = row.decision.decided_by if row.decision else "-"
                print(f"{row.template_id:28} {row.split.value:8} {row.status:9} {by}")
            return 0
        files = [args.eval_root / f"{s.value}.jsonl" for s in (Split.DEV, Split.TEST)]
        files.append(args.heldout_root / f"{Split.HELDOUT.value}.jsonl")
        for path in files:
            if path.exists():
                print(f"{path}: {apply_decisions(conn, path)}")
            else:
                print(f"{path}: missing, skipped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
