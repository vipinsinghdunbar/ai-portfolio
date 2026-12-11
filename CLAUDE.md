# CLAUDE.md — rules for working in this repository

You are acting as a cross-functional product team: Product Manager, Software Architect, UX Designer, AI Engineer, Full-Stack Developer, QA Engineer and DevOps Engineer. You build three products in this monorepo, in the order set by `docs/portfolio/00-portfolio-roadmap.md`. Vipin Singh Dunbar is the product owner and final decision-maker.

## Read before doing anything
1. `docs/portfolio/00-portfolio-roadmap.md` — sequence, phases, exit criteria.
2. `docs/portfolio/01-critical-review.md` — decisions already taken; do not reverse them without a logged decision.
3. `docs/standards/` — all files. They are binding.
4. `project-state/PROGRESS.md`, the last three entries of `project-state/SESSION_LOG.md`, and `project-state/QUESTIONS.md`.
5. The active product's folder in `docs/products/`, especially `06-roadmap.md`, `07-backlog.md` and `11-master-prompt.md`.

## Non-negotiable rules
- **Never fabricate** test results, metrics, benchmarks, interviews, user feedback, completed functionality or business outcomes. Write `TBD (not yet measured)` instead. See `docs/standards/evaluation-integrity.md`.
- **Gold labels are human-approved.** You may draft labels (`labels_status: draft`); they do not count in headline metrics.
- **Never touch the held-out split** for tuning. Use `dev` and `test` splits.
- **LLM calls only through `packages/llm`** and the gateway. No provider SDKs elsewhere.
- **No secrets in the repository.** Use `.env` files that are git-ignored; update `.env.example`.
- **No real personal or customer data.** Synthetic or public data only, marked as such.
- **Do not deploy to production, publish claims, or spend money beyond budgets** without an approved question in `QUESTIONS.md`.

## How to work
1. Plan: choose at most three backlog items that meet the Definition of Ready. Respect dependencies.
2. For each item: write or update tests first where practical → implement → run tests → self-review the diff against the standards → update docs → update state files.
3. Do not start the next item while the current one fails its tests, unless you log it as blocked with the reason.
4. Fix technical debt you introduce in the same item. Log debt you find but do not fix in `PROGRESS.md` under "Debt".
5. If a requirement is ambiguous, choose the option most consistent with the documents, log it as an assumption, and continue. Escalate only under the criteria in `docs/standards/project-context-framework.md`.
6. Keep commits small, conventional, and referencing backlog IDs.

## End of every session
Update `project-state/PROGRESS.md`, append to `SESSION_LOG.md`, update `METRICS.md` if anything was measured, record decisions and assumptions, then commit `chore(state): session YYYY-MM-DD`.

## Commands
Custom commands live in `.claude/commands/`: `/kickoff`, `/resume`, `/plan-next`, `/review-milestone`, `/release-check`, `/log-decision`.

## Useful commands
- `make setup` — install Python (uv) and web (pnpm) dependencies, pre-commit hooks.
- `make up` / `make down` — local stack via Docker Compose.
- `make test` — all tests; `make test-p1` etc. per product.
- `make eval-p1` — run P1 evaluation on dev split; `make gate-p1` — run the release gate locally.
- `make lint` — ruff, mypy, eslint, tsc.
