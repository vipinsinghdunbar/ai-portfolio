# Shareable demo

`site/` is a static page (no build step, no server, no AI calls) published to GitHub Pages by `.github/workflows/pages.yml`. Open it through any static server, for example `python -m http.server -d demos/site`.

| File | What it is |
|------|------------|
| `site/index.html` | The page: overview plus one view per product (`#onboarding`, `#gate`, `#planner`) |
| `site/data/p1.json` | Output of the real P1 pipeline on synthetic dev-split files |
| `site/data/p2.json` | The repository's policies, example bundles, and the Python gate's decisions |
| `build/p1_snapshot.py` | Regenerates `p1.json`: `VALIDATION_ROOT=<artefacts> uv run python demos/build/p1_snapshot.py demos/site/data/p1.json` |
| `build/p2_snapshot.py` | Regenerates `p2.json`: `uv run python demos/build/p2_snapshot.py demos/site/data/p2.json` |
| `site/p1-baseline.js`, `site/data/p1-baseline.json` | Browser port of the P1 baseline mapper and its data (terms, synonyms, code lists), for visitors' own CSV files |
| `site/samples/*.csv` | Synthetic dev-layout sample exports visitors can load |
| `site/vendor/js-yaml.min.js` | js-yaml 4.1.0 (MIT) for pasted YAML policies |
| `build/p1_baseline_data.py` | Regenerates `p1-baseline.json` and samples: `uv run python demos/build/p1_baseline_data.py demos/site/data/p1-baseline.json --samples demos/site/samples --cases /tmp/c.json` |
| `build/check_p1_parity.mjs` | Checks the JS mapper equals the Python mapper on every dev CSV layout: `node demos/build/check_p1_parity.mjs /tmp/c.json` |
| `build/check_p2_parity.mjs` | Checks the page's JavaScript gate matches the Python gate: `node demos/build/check_p2_parity.mjs` |

Every tool view also has a "Try it with your own file" panel (all processing stays in the visitor's browser) and a Write a review button that opens the GitHub issue form `.github/ISSUE_TEMPLATE/review.yml`.

Rules that apply here: synthetic data only; never the test or held-out split for P1 (the snapshot asserts dev); P2 scenario numbers are illustrative inputs and labelled so; P3 is a prototype with simulated numbers until the product is built. Regenerate the snapshots when the pipeline or policies change.
