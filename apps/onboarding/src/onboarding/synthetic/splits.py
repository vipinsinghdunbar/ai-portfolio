"""Dataset splits by layout template, never by file (P1-D4, testing plan §"Split by layout").

Test and held-out layouts are never seen during development, so scores measure how well a
mapper handles a *new* partner. Held-out files are written outside the default data path
(``data/heldout/``, git-ignored) and can only be read through evalkit with an explicit
purpose, which is logged.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from portfolio_evalkit import Split

from onboarding.synthetic.model import generate_invoices
from onboarding.synthetic.templates import EXTENSION, TEMPLATES, render

# Chosen by hand so test and held-out each contain unseen families, formats and structures.
# Changing an assignment invalidates earlier test/held-out results: log a decision first.
SPLIT_OF: dict[str, Split] = {
    "da-flat-semicolon": Split.DEV,
    "da-flat-cp1252": Split.DEV,
    "da-records": Split.DEV,
    "en-flat-comma": Split.DEV,
    "en-wide": Split.DEV,
    "economic-like-csv": Split.DEV,
    "economic-like-xlsx": Split.DEV,
    "dynamics-like-csv": Split.DEV,
    "sap-like-semicolon": Split.DEV,
    "navision-like-csv": Split.DEV,
    "generic-xml-en": Split.DEV,
    "generic-json-en": Split.DEV,
    "dynamics-like-json": Split.DEV,
    "en-flat-tab-us-dates": Split.TEST,
    "economic-like-wide": Split.TEST,
    "sap-like-records": Split.TEST,
    "navision-like-xlsx": Split.TEST,
    "generic-xml-da": Split.TEST,
    "en-pipe-bom": Split.HELDOUT,
    "dynamics-like-xlsx": Split.HELDOUT,
    "generic-json-da": Split.HELDOUT,
    "sap-like-xml": Split.HELDOUT,
}


def write_eval_datasets(
    eval_root: Path, heldout_root: Path, *, seed: int, files: int, invoices: int
) -> dict[str, int]:
    """Write ``dev.jsonl``/``test.jsonl`` (+ files) under ``eval_root`` and ``heldout.jsonl``
    (+ files) under ``heldout_root``. Labels are drafts until a person approves them."""
    lines: dict[Split, list[str]] = {s: [] for s in Split}
    for t_index, template in enumerate(TEMPLATES):
        split = SPLIT_OF[template.id]
        root = heldout_root if split is Split.HELDOUT else eval_root
        gold = template.gold_mapping()
        for k in range(files):
            partner_seed = seed * 100_000 + t_index * 100 + k
            name = f"SYNTHETIC_{template.id}_{k + 1:02d}.{EXTENSION[template.fmt]}"
            rel = Path("files") / template.id / name
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_bytes(render(template, generate_invoices(partner_seed, invoices)))
            item: dict[str, Any] = {
                "id": f"{template.id}-{k + 1:02d}",
                "split": split.value,
                "input": {"file": rel.as_posix(), "template_id": template.id},
                "expected": gold,
                "labels_status": "draft",
                "synthetic": True,
            }
            lines[split].append(json.dumps(item, ensure_ascii=False, sort_keys=True))
    for split, rows in lines.items():
        root = heldout_root if split is Split.HELDOUT else eval_root
        root.mkdir(parents=True, exist_ok=True)
        (root / f"{split.value}.jsonl").write_text("\n".join(rows) + "\n", encoding="utf-8")
    return {s.value: len(rows) for s, rows in lines.items()}
