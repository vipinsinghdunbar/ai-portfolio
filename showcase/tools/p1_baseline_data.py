"""Export what the browser port of the P1 baseline mapper needs, plus parity cases.

    uv run python showcase/tools/p1_baseline_data.py showcase/site/data/p1-baseline.json \
        [--samples showcase/site/samples] [--cases /tmp/p1-cases.json]

The site maps a visitor's own CSV with a JavaScript port of onboarding.ai.baseline.
``--cases`` writes synthetic CSV files of the dev-split layouts (never test or held-out) with
the Python baseline's answer, for showcase/tools/check_p1_parity.mjs.
"""

from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

from onboarding.ai import baseline as b
from onboarding.ai.synonyms import SYNONYMS
from onboarding.domain import load_codelist
from onboarding.ingest.read import read_file
from onboarding.synthetic.model import generate_invoices
from onboarding.synthetic.splits import SPLIT_OF
from onboarding.synthetic.templates import EXTENSION, TEMPLATES, render

SAMPLES = ["en-flat-comma", "sap-like-semicolon"]
PATTERN_LISTS = {
    "ISO4217": "ISO4217",
    "ISO3166": "ISO3166",
    "UNECERec20": "UNECERec20",
    "UNCL5305": "UNCL5305",
    "UNCL1001-inv": "UNCL1001-inv",
}


def export() -> dict[str, object]:
    terms = [
        {
            "id": t.id,
            "name": t.name,
            "data_type": t.data_type,
            "level": b._term_level(t),
            "mandatory": t.mandatory,
            "critical": t.critical,
            "synonyms": list(SYNONYMS.get(t.id, ())),
        }
        for t in b.candidate_terms()
    ]
    return {
        "weights": list(b.WEIGHTS),
        "threshold": b.THRESHOLD,
        "date_formats": list(b.DATE_FORMATS),
        "type_table": b.TYPE_TABLE,
        "terms": terms,
        "codelists": {k: sorted(load_codelist(v).codes) for k, v in PATTERN_LISTS.items()},
    }


def cases() -> list[dict[str, object]]:
    out = []
    for i, t in enumerate(TEMPLATES):
        if SPLIT_OF[t.id].value != "dev" or t.fmt != "csv":
            continue
        data = render(t, generate_invoices(9000 + i, 4))
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / f"case.{EXTENSION[t.fmt]}"
            path.write_bytes(data)
            cols = read_file(path)
        res = b.map_columns(cols)
        out.append(
            {
                "id": t.id,
                "bytes_hex": data.hex(),
                "columns": [{"name": c.name, "kind": c.inferred_kind} for c in cols],
                "mapped": [{"column": m.column, "bt": m.bt, "score": m.score} for m in res.mapped],
            }
        )
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--cases", type=Path)
    ap.add_argument("--samples", type=Path, help="write downloadable sample CSVs here")
    a = ap.parse_args()
    a.out.write_text(json.dumps(export(), ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"wrote {a.out}")
    if a.samples:
        a.samples.mkdir(parents=True, exist_ok=True)
        for i, lid in enumerate(SAMPLES):
            t = next(t for t in TEMPLATES if t.id == lid)
            assert SPLIT_OF[lid].value == "dev", lid
            (a.samples / f"{lid}.csv").write_bytes(render(t, generate_invoices(500 + i, 5)))
        print(f"wrote {len(SAMPLES)} samples to {a.samples}")
    if a.cases:
        a.cases.write_text(json.dumps(cases(), ensure_ascii=False))
        print(f"wrote {a.cases}")


if __name__ == "__main__":
    main()
