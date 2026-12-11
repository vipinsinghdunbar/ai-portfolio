# Progress

**Phase:** 0 — Foundation (in progress)
**Active product:** shared foundation
**Last updated:** 2026-12-11

**Mode:** plug-and-play first, data later (D-0012, `docs/portfolio/04-plug-and-play.md`).

## Phase 0 plan (kickoff, 2026-12-11)

| Order | Item | Depends | Risk / note |
|-------|------|---------|-------------|
| 1 | F0-1 Monorepo skeleton | — | Done: see below |
| 2 | F0-S3 Spike: C-MAPSS data and licence | F0-1 | Licence is a legal question → result goes to Vipin if unclear (A-0003) |
| 3 | F0-S1 Spike: Peppol BIS 3.0 validation in Python | F0-1 | R-03: Schematron may need a Java sidecar (A-0001) |
| 4 | F0-S2 Spike: LiteLLM + Langfuse on Compose | F0-1 | Needs a provider key for the live part (Q-002); keyless refusal and budgets testable with a stub |
| 5 | F0-2 packages/core | F0-1 | — |
| 6 | F0-4 packages/audit | F0-2 | Needs Postgres in CI (service container exists) |
| 7 | F0-3 packages/auth | F0-2 | GitHub OAuth app needed for live login (Vipin) |
| 8 | F0-7 packages/evalkit | F0-2 | — |
| 9 | F0-5 packages/llm | F0-2, F0-S2 | — |
| 10 | F0-6 packages/evidence + `aigate check` | F0-7 | — |
| 11 | F0-8 web/ui design system | F0-1 | — |
| 12 | F0-9 Infra + CI hardening | F0-2 | Dockerfiles, Trivy, non-root images |
| 13 | F0-10 Staging server | F0-9, Q-001 | Blocked on Q-001 (hosting + domain) |
| — | F0-D1 Discovery interviews (Vipin) | — | Data stage (D-0012); human-only |

## Now
| Item | Status | Evidence |
|------|--------|----------|
| F0-1 Monorepo skeleton | done (pending merge) | `make lint` and `make test` pass locally (9 Python + 1 web test); `pip-audit` clean; pre-commit passes on all files |
| F0-S1 Peppol validation spike | done (Schematron); XSD open | `spikes/f0-s1-peppol-validation/` — 369/369 unit expectations, 10/10 examples; D-0006 |
| F0-S3 C-MAPSS spike | partly done | Licence not stated → Q-003; download blocked in build env, to run locally or in CI |
| F0-2 packages/core | done (pending merge) | 32 tests, 100% coverage; problem+json contract tests (404/409/403/429/422/500) |
| F0-4 packages/audit | done (pending merge) | Postgres integration tests: app role UPDATE/DELETE/TRUNCATE denied, owner blocked by trigger, audit row rolls back with the change |
| F0-7 packages/evalkit | done (pending merge) | Draft labels excluded from headline (test); held-out guarded and logged; bundle 1.0 + report with sample-data notice; LLM-judge runner deferred to after F0-5 |
| F0-9 Infra + CI hardening | done (pending merge, CI is the evidence) | App Dockerfiles (multi-stage uv, uid 10001, read-only root, cap-drop ALL, image health check); CI `images` job builds each app, asserts non-root, waits for healthy, Trivy blocks fixable criticals; CI `infra` job checks every third-party image is tag@digest pinned and Compose renders; Langfuse v3 stack in `infra/compose.base.yml`; all GitHub Actions pinned to commit SHAs; Trivy action moved off tags compromised in GHSA-69fq-xp46-6x23 (D-0014) |
| F0-S2 LiteLLM + Langfuse spike | done | `spikes/f0-s2-gateway/`, CI run 48810315308: keyless 401, allow-list 403, budget 422, traces visible with Langfuse v3 only; D-0007, Q-004 |

## Next
1. F0-5 packages/llm (gateway client, structured output, replay mode).
2. F0-6 packages/evidence + `aigate check`.
3. F0-3 packages/auth.

## Phase exit criteria status
| Criterion | Status | Evidence |
|-----------|--------|----------|
| CI green | in progress | F0-1 branch; first CI run pending |
| Staging reachable over HTTPS | blocked | Q-001 |
| LLM calls only via gateway | in progress | Gateway controls proven in F0-S2; client package F0-5 not started |
| ≥ 5 interviews logged | moved to data stage (D-0012) | F0-D1 (Vipin), needed before public claims |

## Blockers
- F0-10 waits on Q-001 (hosting provider and domain).
- F0-S3 download and the UBL XSD check need hosts the build environment cannot reach (data.nasa.gov, docs.oasis-open.org).

## Debt
- `deploy.yml` is switched off until F0-10 (D-0005).
- `starlette.testclient` warns that `httpx` is deprecated in favour of `httpx2`; switch when FastAPI's TestClient does.
- evalkit LLM-judge runner not built yet (needs F0-5).
- App workers (`--profile workers`) and the web front end (`--profile web`) are off in Compose until each app defines jobs and the first screen exists; `web/Dockerfile` does not exist yet (P1-16).
- The full stack has not been started with `make up` yet (no Docker in the build environment); first full run is part of F0-10 or a CI smoke job.
