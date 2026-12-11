# P1 Onboarding Copilot — 06 Development roadmap

Phase 0 (shared foundation) is planned here because P1 is the first product built on it. Weeks are approximate; the gates are not.

## Overview
| Milestone | Weeks | Goal | Exit criteria (all required) |
|-----------|-------|------|------------------------------|
| **M0 Foundation** | 1–3 | Monorepo, shared packages, CI, local stack, spikes, discovery started | CI green on `main`; `make up` runs full stack locally; F0-S1/S2/S3 decisions logged; auth + audit + llm packages tested ≥ 90%; staging VPS reachable over HTTPS (after Q-001); ≥ 5 practitioner interviews scheduled, ≥ 2 held |
| **M1 Data and baseline** | 4–5 | Synthetic data generator, gold labelling workflow, baseline mapper, evaluation harness | Dataset v1 with ≥ 20 partner layouts (dev 10, test 5, held-out 5); test and held-out gold mappings human-approved; baseline metrics measured and recorded in `METRICS.md` |
| **M2 Ingest → convert → validate** | 6–8 | Upload, profile, manual mapping, deterministic conversion, validators, reconciliation | Manual spec converts all dev samples deterministically; validators agree with reference on public examples; reconciliation unit tests incl. property tests; discovery gate decision logged (A-0002) |
| **M3 AI draft and repair** | 9–11 | Draft agent, repair agent with sandbox verification, confidence | AI draft beats baseline on dev split (measured, 3 runs); repair suggestions verified in sandbox; injection suite passes; cost per onboarding measured |
| **M4 Review, approval, export, minimal gate** | 12–14 | Workbench UI, approval with four-eyes, signed versions, converter CLI/API, `aigate` CLI with P1 policy in CI | End-to-end J1 and J2 pass in Playwright; gate blocks a deliberately degraded prompt in CI (demonstrated); test-split metrics recorded; staging deployed; usability test with ≥ 2 practitioners done |
| **M5 Advanced** (Phase 2–4 slots) | later | Drift, library, onboarding report, Danish UI, version diff | Per item DoD |
| **M6 Hardening and publication** | 36–40 | Security review, performance test, held-out evaluation, case study, demo video | Production-readiness checklist complete; held-out results reported once; external review of method |

## M0 Foundation — task-level instructions
| ID | Task | Instructions for Claude | Est. (Claude h / Vipin h) |
|----|------|-------------------------|---------------------------|
| F0-1 | Monorepo skeleton | Create uv workspace members with `pyproject.toml` each; `web/` with Vite React TS, pnpm, Tailwind, shadcn/ui init; root Makefile targets work (`make setup`, `make lint`, `make test`) | 3 / 0.5 |
| F0-2 | `packages/core` | Settings (pydantic-settings), structlog config, ULID helper, problem+json error handlers, request ID middleware, health router factory. Tests. | 3 / 0 |
| F0-3 | `packages/auth` | Authlib GitHub OIDC login/logout/callback, session cookie, role model (viewer < builder < reviewer < approver < admin) with per-product assignment table, `require_role` dependency, API tokens (create/list/revoke, argon2 hash, scopes), replay-mode middleware that blocks live LLM routes. Negative tests for every role boundary. | 8 / 1 |
| F0-4 | `packages/audit` | `audit_event` table + SQLAlchemy model; `record(session, …)` used inside the same transaction; DB role without UPDATE/DELETE on the table; query API with filters. | 3 / 0 |
| F0-5 | `packages/llm` | Client calling LiteLLM OpenAI-compatible endpoint with per-use-case key; structured output (JSON schema) with validation + one retry; timeout, retry with backoff on 429/5xx; cost and token capture; Langfuse trace ID propagation; `ReplayProvider` reading recorded responses keyed by input hash; `StubProvider` for tests. | 6 / 0.5 |
| F0-6 | `packages/evidence` + `aigate` CLI (minimal) | Evidence record Pydantic model + JSON schema; policy YAML loader and validator; `aigate check` evaluating rules against a results JSON offline; exit code 1 on blocking failure; Markdown summary output; `--comment-pr` posts summary via `gh`. | 6 / 1 |
| F0-7 | `packages/evalkit` | JSONL dataset format with `split`, `labels_status`, `labeller`, `labelled_at`; loaders that exclude drafts from headline metrics; bootstrap CI helper; report writer (Markdown + JSON) with commit, dataset hash, config. | 5 / 0.5 |
| F0-8 | `web/ui` | Tokens, AppShell, DataTable, StatusBadge, ConfidenceMeter, EvidencePanel, DiffViewer, Stepper, ConfirmDialog, Empty/Error/Skeleton, MetricCard; Storybook optional; axe tests. | 10 / 1 |
| F0-9 | Infra | Dockerfiles (multi-stage, non-root), Compose up locally, Caddy local TLS, Prometheus/Grafana/Loki provisioning, Langfuse; GitHub Actions CI. | 6 / 0.5 |
| F0-10 | Staging | After Q-001 answer: provision VPS (Ubuntu LTS, ufw, fail2ban, unattended upgrades, SSH keys only), deploy user, Docker, `/opt/portfolio`, restic repo, DNS. | 3 / 2 |
| F0-S1 | Spike: Peppol validation | Fetch official artefacts (pinned release), compile Schematron to XSLT, run on official examples via saxonche; compare with reference validator output; record agreement and licence terms. | 4 / 0.5 |
| F0-S2 | Spike: gateway | LiteLLM + Langfuse in Compose; virtual key with budget; prove that a call without key is refused and that budget exhaustion returns an error. | 2 / 0.5 |
| F0-S3 | Spike: C-MAPSS | Download dataset from NASA's official repository, check terms and attribution, store under `data/raw/` (git-ignored) with DVC pointer. | 1 / 0.5 |
| F0-D1 | Discovery | Vipin: contact ≥ 5 practitioners (access point staff, integration consultants, finance IT); use the interview guide in `07-backlog.md` appendix; log notes in `docs/products/p1-onboarding-copilot/discovery/`. | 0 / 8 |

## M1–M4 task outline
Detailed items with acceptance criteria are in `07-backlog.md`. Sequence inside each milestone: domain + tests → service → API → UI → evaluation → docs.

## Effort and cost
| Milestone | Claude effort (sessions of ~3 h) | Vipin hours | Running cost |
|-----------|-----------------------------|-------------|--------------|
| M0 | 20–25 | 20–30 | Staging VPS €10–15/month from week 3 |
| M1 | 6–8 | 15–25 (gold labelling is the bulk) | — |
| M2 | 10–12 | 8–10 | — |
| M3 | 10–12 | 10–15 | LLM €10–25/month |
| M4 | 12–15 | 15–20 (usability tests, reviews) | Production VPS €10–15/month (from M4 if approved) |

## Risks specific to the roadmap
| Risk | Signal | Response |
|------|--------|----------|
| Labelling takes longer than planned | M1 slips > 1 week | Reduce partner layouts to 15 (dev 8, test 4, held-out 3); keep held-out untouched |
| Validator spike fails | F0-S1 disagreement | Java sidecar (`validator` container using the official tooling); +2 days |
| AI draft does not beat baseline | M3 dev results | Keep AI for repair and explanation only; report honestly; refine context (library, examples); do not tune on test |
| Discovery contradicts problem | Interviews | Apply fallback domain (critical review P1.7) before M3 |

## Definition of Ready / Done
See `docs/standards/definition-of-ready-and-done.md`.
