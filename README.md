# AI portfolio: three governed AI products

Three AI products built to production-grade engineering standards, where **the AI proposes, rules check, and a person approves**.

**Try the tools, no sign-up:** https://vipinsinghdunbar.github.io/ (sample data or your own file; everything runs in your browser)

![Portfolio overview](docs/images/overview.png)

| Product | What it does | Status |
|---------|--------------|--------|
| **P1 Onboarding Copilot** (`apps/onboarding`) | Maps a trading partner's invoice export (CSV, Excel, XML, JSON) to Peppol BIS Billing 3.0 e-invoices. AI drafts the field mapping, official validators decide, a person approves. | Core pipeline built: reader and profiler, baseline mapper, AI draft agent, conversion engine, XSD + EN 16931 + Peppol Schematron validation, amount reconciliation, jobs API, first UI screens |
| **P2 Release Gate** (`packages/evidence`, `apps/gate`) | Policy as code for AI releases: evaluation results are checked against thresholds, required evidence and human-approved labels, and get a recorded pass or fail in CI. | `aigate` CLI and policy engine built; console planned |
| **P3 Risk Planner** (`apps/planner`) | Turns remaining-useful-life predictions with calibrated uncertainty into a risk-ranked maintenance plan that respects crews, parts and windows, with engineer approval. | Designed (PRD, technical design, UX spec); interactive preview on the site; build not started |

## Try it

### Onboarding Copilot
Pick a sample partner file and follow it through the real pipeline: profile, suggested mapping, UBL invoice, and the verdict of each validation layer. Tamper with a total and watch two independent checks catch it. Or upload your own CSV export: the baseline mapper runs in your browser (a port checked to give the Python mapper's exact answers on every synthetic dev layout).

![Onboarding Copilot: mapping suggestions](docs/images/onboarding.png)
![Onboarding Copilot: validation layers](docs/images/onboarding-validation.png)

The data on this page was produced by the repository's own code (`showcase/tools/p1_snapshot.py`) on synthetic dev-split files. The Peppol layer fails on purpose: the sample exports carry no buyer electronic address, and the converter does not invent one.

### Release Gate
Pick a release scenario (regression, prompt injection, missing evidence, cost over target), change any input, and see the gate's decision rule by rule against the project's real policy file. Or paste your own results bundle and policy.

![Release Gate decision](docs/images/release-gate.png)

The page's JavaScript gate is checked against the Python gate for every preset (`node showcase/tools/check_p2_parity.mjs`). Scenario metric values are illustrative inputs, not measurements.

### Risk Planner (preview)
Change the horizon, crew capacity and failure cost, and see how the plan, expected failures and unplanned risk move. Approving requires acknowledging each safety-flagged asset. Or upload your own fleet as a CSV of predicted remaining life (p10, p50, p90).

![Risk Planner preview](docs/images/risk-planner.png)

Fleet, predictions and costs are simulated in the browser and the plan comes from a greedy heuristic. The product will use a model with conformal intervals trained on NASA C-MAPSS and the OR-Tools CP-SAT solver.

## Reviews
Tried a tool? [Write a review](https://github.com/vipinsinghdunbar/vipinsinghdunbar.github.io/issues/new?template=review.yml): a short public form with a rating and what you would change.

## How it is built
- **Backend:** Python 3.12 (uv workspace), FastAPI, SQLAlchemy + Alembic, Postgres 16 with pgvector, procrastinate job queue.
- **AI:** all model calls through one LiteLLM gateway (per-use-case keys, allow-lists, budgets) with Langfuse tracing; PII redaction before any prompt; versioned prompts; replay mode for deterministic tests.
- **Frontend:** React 19, TypeScript, Vite, Tailwind v4, a shared design system with axe accessibility checks.
- **Quality:** 643 automated tests, Playwright end-to-end runs, evaluation harness that refuses held-out data and keeps draft labels out of headline metrics.
- **Supply chain:** GitHub Actions pinned to commit SHAs, images pinned by digest, Trivy scans, non-root read-only containers.

## How it is delivered
I run this as product owner with an AI-assisted engineering workflow, and the process is part of the work on show:
- **Specs first:** strategy, PRD, technical design, UX spec, risk register and a decision log per product (`docs/`).
- **Standing rules for the AI agents:** `CLAUDE.md` and `.claude/commands/` hold the engineering standards, evaluation-integrity rules and the definition of done that every change must meet.
- **Small, reviewed increments:** each backlog item lands as a pull request with tests and CI; progress, assumptions and decisions are logged in `project-state/`.
- **Humans decide:** model output never counts as evidence until a person approves the labels, and production, cost and publishing decisions are mine.

## Honesty note
All data is synthetic or public. No model accuracy is reported yet: gold labels need human approval first (`docs/standards/evaluation-integrity.md`). Results will be reported against baselines with their method; simulated business outcomes are labelled as simulated. Production-grade engineering does not imply production use.

## Start here
- Plan: `docs/portfolio/00-portfolio-roadmap.md`
- What changed and why: `docs/portfolio/01-critical-review.md`
- Progress: `project-state/PROGRESS.md`
- Product documents: `docs/products/`
- Interactive site: `showcase/`

## Local development
```
make setup
cp .env.example .env   # fill in values
make up
make test
```
