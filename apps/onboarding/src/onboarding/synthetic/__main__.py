"""Write a synthetic partner dataset: files per template, draft gold mappings, manifest.

python -m onboarding.synthetic --out data/synthetic/p1 --seed 7 --files 3 --invoices 4
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from onboarding.synthetic.model import generate_invoices
from onboarding.synthetic.templates import EXTENSION, MARKER, TEMPLATES, render


def write_dataset(out: Path, *, seed: int, files: int, invoices: int) -> dict[str, object]:
    """Generate the dataset under ``out`` and return the manifest (also written to disk)."""
    entries = []
    for t_index, template in enumerate(TEMPLATES):
        tdir = out / "files" / template.id
        tdir.mkdir(parents=True, exist_ok=True)
        for k in range(files):
            partner_seed = seed * 100_000 + t_index * 100 + k
            data = render(template, generate_invoices(partner_seed, invoices))
            name = f"SYNTHETIC_{template.id}_{k + 1:02d}.{EXTENSION[template.fmt]}"
            (tdir / name).write_bytes(data)
            entries.append(
                {
                    "file": f"files/{template.id}/{name}",
                    "template_id": template.id,
                    "partner_seed": partner_seed,
                    "sha256": hashlib.sha256(data).hexdigest(),
                    "bytes": len(data),
                }
            )
        gold = out / "gold" / f"{template.id}.json"
        gold.parent.mkdir(parents=True, exist_ok=True)
        gold.write_text(json.dumps(template.gold_mapping(), indent=2, ensure_ascii=False) + "\n")
    manifest: dict[str, object] = {
        "synthetic": True,
        "notice": MARKER,
        "seed": seed,
        "templates": len(TEMPLATES),
        "files": entries,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--files", type=int, default=3, help="files per template")
    ap.add_argument("--invoices", type=int, default=4, help="invoices per file")
    ap.add_argument(
        "--eval-splits",
        action="store_true",
        help="write evalkit dev/test JSONL under --out and held-out under --heldout",
    )
    ap.add_argument("--heldout", type=Path, default=Path("data/heldout/p1"))
    args = ap.parse_args(argv)
    if args.eval_splits:
        from onboarding.synthetic.splits import write_eval_datasets

        counts = write_eval_datasets(
            args.out, args.heldout, seed=args.seed, files=args.files, invoices=args.invoices
        )
        print(f"items per split: {counts} (held-out under {args.heldout})")
        return
    manifest = write_dataset(args.out, seed=args.seed, files=args.files, invoices=args.invoices)
    files = manifest["files"]
    assert isinstance(files, list)
    print(f"{len(files)} files from {manifest['templates']} templates in {args.out}")


if __name__ == "__main__":
    main()
