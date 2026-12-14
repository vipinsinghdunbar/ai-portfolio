# Shareable demo

`site/` is a static page (no build step, no server, no AI calls) published to GitHub Pages by `.github/workflows/pages.yml`. Open it through any static server, for example `python -m http.server -d demos/site`.

| File | What it is |
|------|------------|
| `site/index.html` | The page: overview plus one view per product (`#onboarding`, `#gate`, `#planner`) |
| `site/data/p1.json` | Output of the real P1 pipeline on synthetic dev-split files |
| `site/data/p2.json` | The repository's policies, example bundles, and the Python gate's decisions |
| `build/p1_snapshot.py` | Regenerates `p1.json`: `VALIDATION_ROOT=<artefacts> uv run python demos/build/p1_snapshot.py demos/site/data/p1.json` |
| `build/p2_snapshot.py` | Regenerates `p2.json`: `uv run python demos/build/p2_snapshot.py demos/site/data/p2.json` |
| `build/check_p2_parity.mjs` | Checks the page's JavaScript gate matches the Python gate: `node demos/build/check_p2_parity.mjs` |

Rules that apply here: synthetic data only; never the test or held-out split for P1 (the snapshot asserts dev); P2 scenario numbers are illustrative inputs and labelled so; P3 is a prototype with simulated numbers until the product is built. Regenerate the snapshots when the pipeline or policies change.
