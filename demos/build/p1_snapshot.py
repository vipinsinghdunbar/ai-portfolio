"""Run the real P1 pipeline on synthetic dev layouts and write a JSON snapshot for the demo page.

    VALIDATION_ROOT=<artefacts> uv run python demos/build/p1_snapshot.py demos/site/data/p1.json

Every value in the output is produced by the code in apps/onboarding: synthetic file generator,
reader/profiler, baseline mapper, conversion engine, XSD + Schematron validators and
reconciliation. Only dev-split layouts are used (never test or held-out). No LLM is called.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from onboarding.ai.baseline import map_columns, suggest_transform
from onboarding.domain import load_catalogue
from onboarding.engine.convert import convert_file
from onboarding.ingest.read import read_file
from onboarding.synthetic.gold_spec import spec_from_gold
from onboarding.synthetic.model import generate_invoices
from onboarding.synthetic.splits import SPLIT_OF
from onboarding.synthetic.templates import EXTENSION, MARKER, TEMPLATES, render
from onboarding.validation import Validator

LAYOUTS = ["da-flat-semicolon", "sap-like-semicolon", "en-wide", "generic-json-en"]
SEED = 2026


def _preview(data: bytes, fmt: str) -> str:
    text = data.decode("utf-8", errors="replace") if fmt != "xlsx" else "(binary XLSX)"
    lines = text.splitlines()
    return "\n".join(lines[:14]) + ("\n…" if len(lines) > 14 else "")


def _findings(result: object) -> list[dict[str, str | None]]:
    return [
        {
            "layer": f.layer,
            "rule": f.rule_id,
            "severity": f.severity,
            "message": f.message,
            "location": f.location,
        }
        for f in result.findings  # type: ignore[attr-defined]
    ]


def build(validator: Validator) -> dict[str, object]:
    cat = load_catalogue()
    out = []
    for i, lid in enumerate(LAYOUTS):
        assert SPLIT_OF[lid].value == "dev", lid
        t = next(t for t in TEMPLATES if t.id == lid)
        invoices = generate_invoices(SEED + i, 3)
        data = render(t, invoices)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / f"SYNTHETIC_{lid}.{EXTENSION[t.fmt]}"
            path.write_bytes(data)
            columns = read_file(path)
        base = map_columns(columns)
        gold = {c["column"]: c["bt"] for c in t.gold_mapping()["columns"]}
        by_name = {c.name: c for c in columns}
        suggestions = {}
        for cand in base.mapped:
            suggestions[cand.column] = {
                "bt": cand.bt,
                "score": round(cand.score, 3),
                "name": round(cand.name, 3),
                "type": round(cand.type, 3),
                "pattern": round(cand.pattern, 3),
                "transform": suggest_transform(cat.get(cand.bt), by_name[cand.column]),
                "alternatives": [
                    {"column": a.column, "score": round(a.score, 3)}
                    for a in base.candidates.get(cand.bt, [])
                ],
            }
        cols = []
        for c in columns:
            s = suggestions.get(c.name)
            g = gold.get(c.name)
            cols.append(
                {
                    "name": c.name,
                    "level": c.level,
                    "kind": c.inferred_kind,
                    "examples": list(c.examples[:3]),
                    "suggested": s,
                    "gold_bt": g,
                    "agrees_with_draft_gold": bool(s and g and s["bt"] == g),
                }
            )
        docs = convert_file(spec_from_gold(t, invoices[0]), data)
        conv = []
        for doc in docs:
            res = validator.validate(doc.xml)
            conv.append(
                {
                    "invoice_id": doc.invoice_id,
                    "type_code": doc.type_code,
                    "sha256": doc.sha256,
                    "xml": doc.xml.decode("utf-8"),
                    "engine_issues": [
                        {"severity": x.severity, "message": x.message} for x in doc.issues
                    ],
                    "passed": res.passed,
                    "findings": _findings(res),
                }
            )
        # deliberately tampered copy of the first invoice: shows what the checks catch
        first = docs[0].xml.decode("utf-8")
        marker = "<cbc:PayableAmount"
        start = first.index(marker)
        gt = first.index(">", start) + 1
        lt = first.index("<", gt)
        tampered = first[:gt] + "1.00" + first[lt:]
        tres = validator.validate(tampered.encode("utf-8"))
        terms = {bt for c in cols for bt in [c["gold_bt"], (c["suggested"] or {}).get("bt")] if bt}
        out.append(
            {
                "id": lid,
                "format": t.fmt,
                "file_name": path.name,
                "preview": _preview(data, t.fmt),
                "columns": cols,
                "unmapped_mandatory": base.unmapped_mandatory,
                "terms": {
                    bt: {
                        "name": cat.get(bt).name,
                        "critical": cat.get(bt).critical,
                        "mandatory": cat.get(bt).mandatory,
                    }
                    for bt in sorted(terms)
                },
                "invoices": conv,
                "tampered": {
                    "what": "PayableAmount of the first invoice overwritten with 1.00 "
                    "after conversion",
                    "passed": tres.passed,
                    "findings": _findings(tres),
                },
            }
        )
    return {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "notice": MARKER,
        "seed": SEED,
        "split": "dev",
        "validator_versions": validator.versions,
        "layouts": out,
    }


def main() -> None:
    target = Path(sys.argv[1])
    validator = Validator(Path(os.environ["VALIDATION_ROOT"]))
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(build(validator), ensure_ascii=False, indent=1) + "\n")
    print(f"wrote {target}")


if __name__ == "__main__":
    main()
