# Engineering standards

Applies to all products. Deviations require an entry in `project-state/DECISIONS.md`.

## Code
- Python: ruff (lint + format), mypy `--strict` on packages and API layers, pytest with coverage. Line length 100.
- TypeScript: strict mode, ESLint, Prettier, Vitest, Playwright for end-to-end.
- No secrets in code or history. `gitleaks` runs in pre-commit and CI.
- No direct LLM provider SDK imports outside `packages/llm`. CI greps for `openai`, `anthropic`, `google.generativeai` imports elsewhere and fails.
- Every public function in packages has a docstring; every API endpoint has OpenAPI summary, request/response models and error responses.

## Architecture rules
- Layering: `api` (HTTP) → `service` (business logic) → `repository` (DB). No SQL in routes, no HTTP in services.
- Domain logic is pure where possible and unit-tested without a database.
- All state-changing operations write an audit event in the same transaction.
- All IDs are ULIDs; all timestamps are UTC, ISO 8601.
- Configuration only through environment variables via `packages/core.settings`.
- Feature flags in `policies/flags.yaml` for risky features (live LLM, auto-repair, judge gating).

## Git and CI
- Trunk-based: short-lived branches `feat/…`, `fix/…`, `chore/…`, `docs/…`; squash merge to `main`.
- Conventional commits (`feat(onboarding): …`). Each commit references a backlog ID (`P1-E2-S3`).
- CI must be green to merge: lint, types, unit, integration, security scans (pip-audit, npm audit, gitleaks, Trivy image scan), and for AI changes the evaluation gate.
- `main` deploys to staging automatically; a version tag (`p1-v0.3.0`) deploys that product to production after the release checklist.

## Testing minimums
- Unit coverage ≥ 80% on `service` and `domain` modules; critical modules (validators, policy engine, risk engine, optimiser) ≥ 90%.
- Every bug fix adds a regression test.
- Integration tests run against a real Postgres in CI (service container).
- End-to-end smoke suite runs against staging after each deploy.

## Documentation
- Architecture Decision Records in `docs/products/<product>/adr/NNNN-title.md` (context, decision, consequences, alternatives).
- README per app: purpose, run locally, test, deploy, links to docs.
- API docs from OpenAPI, published at `/docs` (authenticated in production).

## Performance and reliability defaults
- API p95 < 300 ms for non-AI endpoints at 10 concurrent users on staging hardware.
- AI endpoints are asynchronous jobs with progress state; no request waits on an LLM for more than 30 seconds.
- Health endpoints: `/healthz` (process), `/readyz` (dependencies).
- Graceful degradation: if the gateway or a provider fails, jobs move to `waiting_retry`, never to silent failure.
