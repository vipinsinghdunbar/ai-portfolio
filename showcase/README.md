# Interactive site

`site/` is a static page (no build step, no server, no AI calls) published to GitHub Pages by `.github/workflows/pages.yml`. Open it through any static server, for example `python -m http.server -d showcase/site`.

| File | What it is |
|------|------------|
| `site/index.html` | The page: overview plus one view per product (`#onboarding`, `#gate`, `#planner`, `#network`) |
| `site/network-desk/index.html` | Network Desk, a self-contained LinkedIn network strategy tool, embedded in `#network`. Fictional sample network generated in the page; a visitor's own Connections.csv is read in the browser only |
| `site/data/p1.json` | Output of the real P1 pipeline on synthetic dev-split files |
| `site/data/p2.json` | The repository's policies, example bundles, and the Python gate's decisions |
| `tools/p1_snapshot.py` | Regenerates `p1.json`: `VALIDATION_ROOT=<artefacts> uv run python showcase/tools/p1_snapshot.py showcase/site/data/p1.json` |
| `tools/p2_snapshot.py` | Regenerates `p2.json`: `uv run python showcase/tools/p2_snapshot.py showcase/site/data/p2.json` |
| `site/p1-baseline.js`, `site/data/p1-baseline.json` | Browser port of the P1 baseline mapper and its data (terms, synonyms, code lists), for visitors' own CSV files |
| `site/p3-model.js` | Risk Planner model for the page: synthetic run-to-failure engines, ridge baseline, gradient-boosted trees, split-conformal intervals, PSI drift, greedy plan and an independent constraint check. Used by `#planner` and by the sample release checks in `#gate` |
| `tools/release_check_bundles.mjs`, `tools/check_release_parity.py` | Builds the `#gate` sample release bundles exactly as the page does and checks the Python gate decides the same: `uv run python showcase/tools/check_release_parity.py` (runs in CI) |
| `site/blog/posts.js` | Blog posts (`#blog`, `#blog/<slug>`): title, date, product, summary and an HTML body. Facts come from the decision logs and PROGRESS; numbers describe synthetic data |
| `site/samples/*.csv` | Synthetic dev-layout sample exports visitors can load |
| `site/vendor/js-yaml.min.js` | js-yaml 4.1.0 (MIT) for pasted YAML policies |
| `site/fonts/` | Self-hosted Inter (variable), Space Grotesk (variable) and JetBrains Mono, latin subset, SIL Open Font License 1.1 (from Fontsource 5.3) |
| `site/img/card-*.webp` | Product-card screenshots of each tool's own output, light and dark. Retake them after visual changes (Playwright, 1100 px viewport, 2x, left-top 560 x 350 px of the result panel, resized to 760 x 475) |
| `site/img/og.png` | 1200 x 630 social preview image |
| `tools/p1_baseline_data.py` | Regenerates `p1-baseline.json` and samples: `uv run python showcase/tools/p1_baseline_data.py showcase/site/data/p1-baseline.json --samples showcase/site/samples --cases /tmp/c.json` |
| `tools/check_p1_parity.mjs` | Checks the JS mapper equals the Python mapper on every dev CSV layout: `node showcase/tools/check_p1_parity.mjs /tmp/c.json` |
| `tools/check_p2_parity.mjs` | Checks the page's JavaScript gate matches the Python gate: `node showcase/tools/check_p2_parity.mjs` |

Every tool view has a guided tour (`data-tour`, steps in `TOURS`), a "Try it with your own data" panel (all processing stays in the visitor's browser), a collapsed case study, and a review ask after a run and at the end of the page that opens the GitHub issue form `.github/ISSUE_TEMPLATE/review.yml`. The home page (v4) is a personal portfolio: a one-line hero over an animated Release Gate run that flattens as you scroll, a sideways marquee, four products as "the problem, then what you get" rows with framed product shots, a "Try it here" panel (the real baseline mapper on one column, and the real `p1-mapping` gate policy with illustrative values), an animated flow diagram (moving dashes and dots, a fail loop back to draft), policy-as-code samples, the latest blog posts, About and Contact. Upcoming products and Previous work are in the markup with `hidden` and `data-fill` slots until the owner sends the content. The LinkedIn button (`#li-link`) is in Contact with `hidden` until the profile URL is set; email and CV buttons are added later. Each product page opens with a sticky product bar (the four products, the current one in its own colour), a two-column hero (promise, three outcomes, Try it now, View the code, tour, and the product's output on the right), then an animated "How it works" flowchart (`PFLOWS`, drawn by `flowSVG`: moving dots, no arrowheads). Try-it sections start with a numbered stepper that jumps to each step and lights up as you scroll. Numbers count up (`countUp`, a short scramble that settles on the real value), bars, sparklines, the plan calendar and the Risk Planner's predicted-vs-true chart animate in. The home "Try our products" panel has a tab per product: the real baseline mapper, the real `p1-mapping` gate with illustrative values, and illustrative sample engines (Risk Planner) and a fictional sample network (Network Desk, also on its own page). The header nav highlights the home section in view with a sliding indicator. Sections fade in on scroll; with reduced motion set, every animation stops, numbers show their final value, the flow diagrams' SVG animations are paused and the marquee becomes a static wrapped list.

## Quality checks

Measured 2026-12-14 on a local static server (not the live site), Lighthouse 12.8.2 mobile profile, overview route: performance 99, accessibility 100, best practices 100, SEO 100. With Network Desk added (same date): overview 97/100/100/100; `network-desk/` 98/100/100/100. axe-core 4 (WCAG 2 A and AA rules) on all four routes in light and dark, with every collapsible section open: 0 violations; also 0 on Network Desk's setup, built desk and its This week, Companies and People tabs. Re-measure after visual changes. 2026-12-17 (v5): axe-core 4 on all four routes plus every home tab, light and dark, reduced motion, every collapsible open: 0 violations. Lighthouse not re-run.

Rules that apply here: synthetic data only; never the test or held-out split for P1 (the snapshot asserts dev); P2 what-if scenario numbers are illustrative inputs and labelled so; the P2 sample release checks and the P3 page train and score a model on synthetic engines in the visitor's browser, labelled "Synthetic" (D-0016). Regenerate the snapshots when the pipeline or policies change.
