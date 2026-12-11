# AI portfolio: three governed AI products

Monorepo for three products built to production-grade standards:

| Product | Folder | What it does |
|---------|--------|--------------|
| P1 Onboarding Copilot | `apps/onboarding` | Maps a customer's or trading partner's invoice export to Peppol BIS Billing 3.0: AI proposes, official validators decide, a person approves. |
| P2 Release Gate | `apps/gate` | Use-case register, evaluation runner, policy-as-code release gate, LLM gateway control, cost and value tracking, evidence packs. |
| P3 Risk Planner | `apps/planner` | Remaining-useful-life prediction with calibrated intervals, risk scoring and capacity-constrained maintenance planning with engineer approval. |

**Status:** documentation complete; implementation not started. See `project-state/PROGRESS.md`.

**Honesty note:** all data is synthetic or public. Results are reported against baselines with their method; simulated business outcomes are labelled as simulated. Production-grade engineering does not imply production use.

## Start here
- Plan: `docs/portfolio/00-portfolio-roadmap.md`.
- What changed and why: `docs/portfolio/01-critical-review.md`.
- Rules for Claude: `CLAUDE.md`.
- Product documents: `docs/products/`.

## Local development
```
make setup
cp .env.example .env   # fill in values
make up
make test
```
