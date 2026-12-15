"""Check the Release Gate page's sample release checks against the Python gate.

    uv run python showcase/tools/check_release_parity.py

Runs release_check_bundles.mjs (Node) to train and score each sample candidate exactly as the
page does, then evaluates every bundle with portfolio_evidence.policy.evaluate and the real
policies/p3-rul.yaml. Exits 1 when any decision or rule result differs.
"""

from __future__ import annotations

import json
import shutil
import subprocess  # nosec B404: runs the repository's own Node script
import sys
from pathlib import Path

from portfolio_evalkit.report import ResultsBundle
from portfolio_evidence.policy import evaluate, load_policy

ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    node = shutil.which("node") or "node"
    raw = subprocess.run(  # noqa: S603 - fixed arguments, no user input
        [node, str(ROOT / "showcase/tools/release_check_bundles.mjs")],
        check=True, capture_output=True, text=True,
    ).stdout  # fmt: skip
    policy = load_policy(ROOT / "policies" / "p3-rul.yaml")
    bad = 0
    for case in json.loads(raw):
        py = evaluate(policy, ResultsBundle.model_validate(case["bundle"]), None)
        pyd = json.loads(py.model_dump_json(include={"outcome", "results"}))
        js = case["js"]
        jr, pr = js["results"], pyd["results"]
        same = (
            js["outcome"] == pyd["outcome"]
            and len(jr) == len(pr)
            and all(
                a[k] == b[k]
                for a, b in zip(jr, pr, strict=True)
                for k in ("id", "status", "blocking", "reason")
            )
        )
        print(f"{'ok  ' if same else 'DIFF'} {case['id']}: {js['outcome']}")
        if not same:
            bad += 1
            print("  js:", js["results"], "\n  py:", pyd["results"])
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
