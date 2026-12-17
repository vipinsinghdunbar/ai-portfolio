# Decision log

Append-only. Each entry: ID, date, product, title, status, context, decision, consequences.

## D-0001 · 2026-12-11 · Portfolio · Three products, one monorepo
Status: accepted
Context: Three portfolio products share auth, audit, evidence, LLM access and evaluation tooling.
Options: A) three repositories; B) one monorepo with shared packages.
Decision: B.
Rationale: Shared components are built once; consistent standards; one CI; P1 can use P2's gate early.
Consequences: CI must be path-filtered; releases are tagged per product.
Reversibility: moderate.
Escalated: no (agreed in planning).

## D-0002 · 2026-12-11 · P1 · LLM proposes, deterministic engine decides
Status: accepted
Context: Invoice mapping errors have financial and legal effect.
Decision: The LLM proposes a declarative mapping specification; a deterministic engine executes it; official validators and reconciliation checks decide validity; a person approves.
Rationale: Accuracy and auditability over autonomy.
Reversibility: hard.
Escalated: no (agreed in planning).

## D-0003 · 2026-12-11 · P3 · No LLM in the risk or planning path
Status: accepted
Context: Maintenance decisions are safety-relevant.
Decision: Prediction, risk and optimisation are classical ML and operations research. An optional LLM summary is off by default and cannot change the plan.
Reversibility: easy (feature flag), but changing it requires a new governance assessment.
Escalated: no (agreed in planning).

## D-0004 · 2026-12-11 · Portfolio · Workspace package names and toolchain pins
Status: accepted
Context: F0-1 needed concrete Python distribution/import names and a working web toolchain.
Options: A) bare import names (`core`, `auth`, …); B) prefixed names (`portfolio_core`, …).
Decision: B for shared packages (`portfolio-core` → `portfolio_core`, likewise auth, audit, evidence, llm, evalkit); apps keep `onboarding`, `gate`, `planner` as the docs use. Python pinned to 3.12 via `.python-version`. TypeScript pinned to 6.x because typescript-eslint 8.75 does not support TypeScript 7.
Rationale: bare names like `core` and `auth` collide with PyPI packages and are ambiguous in tracebacks.
Consequences: docs that say `packages/core.settings` mean `portfolio_core.settings`. Revisit the TS pin when typescript-eslint supports TS 7.
Reversibility: easy.
Escalated: no.

## D-0005 · 2026-12-11 · Portfolio · Deploy workflow off until staging exists
Status: accepted
Context: `deploy.yml` builds app images on every push to `main`, but no Dockerfiles or servers exist yet, so every push would fail.
Decision: the build job runs only when the repository variable `DEPLOY_ENABLED` is `true`. Turn it on in F0-10.
Reversibility: easy.
Escalated: no.

## D-0006 · 2026-12-11 · P1 · Peppol validation engine: saxonche + SchXslt, no Java sidecar
Status: accepted
Context: F0-S1 had to show whether the official Schematron rules run from Python (R-03).
Options: A) pyschematron (pure Python); B) saxonche + SchXslt-compiled XSLT; C) Java sidecar (phive or the Peppol testbed).
Decision: B. Compile the pinned `.sch` files to XSLT with SchXslt 1.10.1 at build time and run them with saxonche in-process.
Rationale: B matched 369/369 official Peppol unit-test expectations and agreed exactly with the official CEN XSLT; A cannot load the Peppol rules (XSLT functions inside the schema); C adds a container and a JVM.
Consequences: saxonche (Saxon-HE, MPL-2.0) becomes a P1 dependency; artefact versions are pinned and upgraded deliberately (P1-6). UBL XSD validation via lxml still to be confirmed.
Reversibility: moderate (validator sits behind `onboarding.validation`).
Escalated: no.

## D-0007 · 2026-12-11 · Portfolio · LiteLLM gateway confirmed; Langfuse must be v3
Status: accepted (hosting consequence escalated as Q-004)
Context: F0-S2 checked keyless refusal, model allow-lists, budgets and tracing in CI.
Decision: keep LiteLLM as the gateway (all four controls work). Replace `langfuse/langfuse:2` with Langfuse v3 (web, worker, ClickHouse, Redis, S3-compatible storage) wherever tracing is used; pin image digests rather than moving tags.
Rationale: current LiteLLM exports traces over OTLP, which Langfuse v2 does not serve (HTTP 404).
Consequences: about 3.2 GiB RAM for gateway + tracing before product services; `infra/compose.base.yml` must be updated in F0-9.
Reversibility: easy.
Escalated: yes, hosting size and tracing choice (QUESTIONS.md Q-004).

## D-0008 · 2026-12-11 · All · Hosting: Hetzner Cloud, EU region
Status: accepted
Context: Q-001. Vipin delegated the decision on 2026-12-11.
Decision: Hetzner Cloud in an EU region for staging and production, Docker Compose + Caddy as planned. Server sizes chosen at F0-10 to fit the Q-004 stack (≈ 3.2 GiB for gateway + tracing before apps), with current prices checked then.
Consequences: Vipin creates the Hetzner account, pays, and registers the domain; no account is created and nothing is spent without him.
Reversibility: moderate.
Escalated: yes (Q-001, delegated by Vipin).

## D-0009 · 2026-12-11 · All · LLM access: two providers, €40/month ceiling
Status: accepted
Context: Q-002. Vipin delegated the decision.
Decision: two hosted providers behind the LiteLLM gateway (primary + fallback), monthly ceiling €40 enforced as gateway budgets; replay mode for public demos. The specific providers are picked in F0-5, preferring EU data processing, and logged then.
Consequences: Vipin creates the provider accounts and keys; keys live only in `.env` and the gateway.
Reversibility: easy.
Escalated: yes (Q-002, delegated by Vipin).

## D-0010 · 2026-12-11 · P3 · Use C-MAPSS now; confirm with NASA before publishing
Status: accepted
Context: Q-003. Dataset is public on data.gov but states no licence. Vipin delegated the decision.
Decision: use C-MAPSS for development with the citation and attribution text in `spikes/f0-s3-cmapss/README.md`; before P3 is published (Phase 4), Vipin emails the NASA contact for written confirmation, recorded here.
Reversibility: easy (DataAdapter allows another dataset).
Escalated: yes (Q-003, delegated by Vipin).

## D-0011 · 2026-12-11 · All · Self-host Langfuse v3 in staging and production
Status: accepted
Context: Q-004 and D-0007. Vipin delegated the decision.
Decision: Langfuse v3 self-hosted in both environments, so tracing is tested before release and data stays on our EU servers.
Consequences: larger servers (D-0008); `infra/compose.base.yml` moves to Langfuse v3 with pinned digests in F0-9.
Reversibility: easy.
Escalated: yes (Q-004, delegated by Vipin).

## D-0012 · 2026-12-11 · Portfolio · Plug-and-play first, real data later
Status: accepted
Context: Vipin (2026-12-11): "make it ready to use and then upload the data later … as of now we just work on making it plug and play".
Decision: build every product ready to use with documented import paths, adapters and config, running on labelled synthetic sample data. Exit criteria that need real or human-labelled data (interviews, gold labels, measured metrics, judge calibration, backtests on real data) move to a per-product data stage. Details: `docs/portfolio/04-plug-and-play.md`.
Rationale: the build is not held up by data collection and labelling, which depend on Vipin's time and outside parties.
Consequences: until the data stage runs, the products can be shown working but make no performance claims; phase exits are judged on engineering criteria only. The P1 problem (A-0002) stays unvalidated until interviews happen.
Reversibility: easy.
Escalated: yes (changes success criteria; decided by Vipin).

## D-0013 · 2026-12-11 · All · Darken the warning token to meet WCAG AA
Status: accepted
Context: F0-8 contrast tests showed the standard's `--color-warning` #B26A00 reaches only 4.24:1 on white and 3.95:1 on `surface-alt`, below the 4.5:1 text minimum the same standard requires. The browser axe check also found white text on the dark-mode danger colour at 2.38:1.
Decision: `--color-warning` becomes #9A5B00 (5.43:1 on white, 5.06:1 on surface-alt). Text on filled status colours (danger button, environment badges) uses the surface colour, so it stays readable in both themes. Dark-mode values are defined in `web/ui/src/styles.css` and tested.
Rationale: the accessibility rule is binding; the colour value was not chosen for contrast.
Reversibility: easy.
Escalated: no (keeps a binding standard; visual only).

## D-0014 · 2026-12-11 · All · Pin CI actions to commit SHAs and container images to digests
Status: accepted
Context: F0-9. In March 2026 most `aquasecurity/trivy-action` tags (0.0.1 to 0.34.2) were force-pushed to malicious commits (GHSA-69fq-xp46-6x23); `deploy.yml` referenced the affected tag `0.28.0`. Moving tags on actions and images can change what runs without a commit.
Decision: every GitHub Action is referenced by full commit SHA with the tag in a comment; Trivy action v0.36.0 (commit ed142fd) with the Trivy binary pinned to v0.77.0. Every third-party container image is `tag@sha256` pinned; `infra/scripts/pin_images.py --check` enforces it in CI and `--write` updates pins.
Consequences: updates are explicit commits (Dependabot or the script). Pinned SHAs were taken from the upstream tags on 2026-12-11.
Reversibility: easy.
Escalated: no (security hardening within the standards).

## D-0015 · 2026-12-14 · Portfolio · Shareable static demo, public repository
Status: accepted
Context: Vipin wants to share the products with recruiters and hiring managers by link, without setup or cost for the viewer.
Decision: One static demo page (`demos/site`) with a view per product, published to GitHub Pages and as a private shareable page. P1 shows real pipeline output precomputed on synthetic dev files; P2 runs the real policy with a JavaScript port of the gate checked for parity against Python; P3 is a clearly labelled prototype with simulated numbers. No AI calls and no paid services in the public demo. Vipin approved making the repository public after a secrets scan (decision card, 2026-12-14).
Consequences: Snapshots must be regenerated when the pipeline or policies change. Every number on the page is either produced by repository code, labelled illustrative, or labelled simulated (`docs/standards/evaluation-integrity.md`).
Reversibility: the page is easy to change; making the repository public is hard to undo (clones and caches).
Escalated: yes, Vipin chose it.

## D-0016 · 2026-12-15 · Portfolio · Release Gate and Risk Planner run for real on sample data in the browser
Status: accepted
Context: Vipin wants each tool on the public site to run on sample data with one click and show how it works step by step, with no AI key or server. P2 only had illustrative metric values and P3 was a simulation.
Decision: `showcase/site/p3-model.js` generates synthetic run-to-failure engines from a seed and, in the browser, trains the ridge-regression baseline and a gradient-boosted tree model, calibrates split-conformal intervals on held-back engines, scores both on test engines with known remaining life, measures sensor drift (PSI) and checks every plan against its constraints. The Risk Planner page plans the fleet from those predictions. The Release Gate page scores three sample release candidates this way and runs the real `p3-rul` policy on the resulting bundle; `check_release_parity.py` (in CI) proves the page and the Python gate agree. P1-mapping scenarios stay as labelled what-if inputs. The planner is still greedy, not CP-SAT, and says so.
Consequences: numbers on these pages are measured on synthetic data in the visitor's browser and labelled "Synthetic"; none is a claim about real engines or about the product's future C-MAPSS results. Drift is measured on healthy-state sensor readings (first 30 cycles) so wear does not count as drift (A-0112).
Reversibility: easy.
Escalated: no (within D-0015 and Vipin's 2026-12-15 request).
