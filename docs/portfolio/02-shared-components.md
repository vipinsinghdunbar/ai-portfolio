# Shared components and reusable infrastructure

Build these in Phase 0 (and extend as needed). Products must use them rather than re-implementing. Any deviation needs a decision-log entry.

## 1. Repository layout

```
ai-portfolio/
├── CLAUDE.md                      # rules for Claude (read first)
├── README.md
├── .claude/commands/              # /kickoff, /resume, /plan-next, /review-milestone, /release-check, /log-decision
├── docs/
│   ├── portfolio/                 # roadmap, critical review, shared components, professional value
│   ├── standards/                 # engineering, evaluation integrity, DoR/DoD, design system, governance baseline
│   └── products/p1-…, p2-…, p3-…  # 13 documents per product
├── project-state/                 # persistent context: progress, decisions, assumptions, risks, session log
├── packages/                      # shared Python packages (uv workspace members)
│   ├── core/  auth/  audit/  evidence/  llm/  evalkit/
├── apps/
│   ├── onboarding/   (P1)  api/ worker/ web/ CLAUDE.md
│   ├── gate/         (P2)  api/ cli/ action/ web/ CLAUDE.md
│   └── planner/      (P3)  api/ ml/ web/ CLAUDE.md
├── web/ui/                        # shared React design system (pnpm workspace)
├── infra/                         # compose files, Caddyfile, litellm config, backup scripts, grafana dashboards
├── data/                          # versioned datasets (DVC); never real personal data
├── policies/                      # gate policies (YAML), retention, model allow-lists
└── .github/workflows/             # CI, gate, deploy
```

## 2. Technology stack (shared)

| Layer | Choice | Why | Rejected alternative |
|-------|--------|-----|----------------------|
| Language (back end, AI, ML) | Python 3.12 | AI/ML ecosystem; one language for three products | Node back ends (split skills) |
| Package management | uv workspaces | Fast, reproducible lockfile, monorepo support | Poetry (slower, weaker workspaces) |
| API | FastAPI + Pydantic v2 | Typed contracts, OpenAPI generation for the TS client | Django (heavier for API-first) |
| ORM and migrations | SQLAlchemy 2 + Alembic | Mature, explicit | SQLModel (thinner docs for complex cases) |
| Database | PostgreSQL 16 + pgvector | One store for relational data, vectors, audit | Separate vector DB (extra ops) |
| Background jobs | Postgres-backed queue (`procrastinate`) | No extra broker; transactional enqueue | Celery + Redis (extra service) |
| Front end | React 18 + TypeScript + Vite, Tailwind, shadcn/ui, TanStack Query, React Router | Production-grade UI, accessible primitives, typed API client | Streamlit (prototype feel); Next.js (SSR not needed) |
| API client | `openapi-typescript` generated types | Contract-first, no drift | Hand-written fetch code |
| LLM access | LiteLLM proxy (gateway), provider-agnostic | Budgets, keys, routing, logging in one place | Direct provider SDKs (no control point) |
| LLM tracing | Langfuse (self-hosted) | Open source; prompts, traces, costs | Paid SaaS tracing |
| ML | scikit-learn, LightGBM, MAPIE, MLflow | Standard, inspectable, conformal support | Deep learning first (unnecessary) |
| Optimisation | OR-Tools CP-SAT | Free, strong for scheduling | Commercial solvers |
| Drift | Evidently (open source) | Ready-made drift reports | Hand-written statistics only |
| Metrics, logs | Prometheus, Grafana, Loki; structlog JSON logs | Open source, one dashboard per product | Paid APM |
| Errors | Sentry self-hosted is heavy; use GlitchTip (Sentry-compatible, light) | Error tracking at low cost | Sentry SaaS (cost) |
| Reverse proxy, TLS | Caddy | Automatic HTTPS, simple config | Nginx + certbot |
| Containers | Docker + Docker Compose | Simple, enough for this scale | Kubernetes (overkill) |
| CI/CD | GitHub Actions | Free for public repos; hosts the gate action | Other CI |
| Hosting | EU VPS (e.g. Hetzner, Falkenstein or Helsinki) for staging and production | Low cost, EU residency, runs the whole Compose stack | Render (per-service pricing for many services) |
| Backups | `pg_dump` nightly + restic to EU object storage | Cheap, testable restores | None |
| Data versioning | DVC with object-storage remote | Reproducible evaluation | Git LFS (weaker for data workflows) |

Versions are pinned in lockfiles. Check for current stable versions at implementation time and log the chosen versions in `project-state/DECISIONS.md`.

## 3. Shared packages

### `packages/core`
Settings (pydantic-settings, `.env`), structured logging (structlog, JSON), error types (`DomainError`, `NotFound`, `PolicyDenied`), ULID IDs, UTC time helpers, pagination helpers.

### `packages/auth`
- OIDC login with GitHub as the identity provider (Authlib); session cookies (HttpOnly, Secure, SameSite=Lax) for the web; scoped API tokens (hashed with argon2) for CLI and CI.
- Roles: `viewer`, `builder`, `reviewer`, `approver`, `admin`. Permissions defined per product in its TDD.
- Replay-mode middleware: anonymous `viewer` access to seeded demo tenants only; any write or live LLM call returns 403.

### `packages/audit`
Append-only `audit_event` table: `id, ts, actor_id, actor_type (user|service|ci), product, action, entity_type, entity_id, before (jsonb), after (jsonb), reason, request_id`. Database role used by apps has INSERT but not UPDATE/DELETE on this table. Every state-changing endpoint writes one event.

### `packages/evidence`
Client and schema for P2's evidence API. Evidence record: `use_case_id, artefact_type (prompt|model|mapping|policy|dataset|code), artefact_version, dataset_version, metrics (jsonb), thresholds (jsonb), decision (pass|fail|override), approver_id, override_reason, created_at, links`. Products push evidence after every evaluation run and release.

### `packages/llm`
- Only allowed way to call an LLM. Reads `LLM_GATEWAY_URL` and a use-case virtual key; no provider keys in product code (CI check enforces this).
- Structured outputs: Pydantic model → JSON Schema → validated response; up to 2 schema-repair retries.
- Timeouts, exponential backoff, circuit breaker, idempotency key per request.
- Replay mode: reads recorded responses from `data/replays/<product>/` keyed by a hash of prompt version + inputs.
- Emits Langfuse trace IDs and attaches `use_case_id`, `prompt_version` metadata.

### `packages/evalkit`
- Dataset format: JSONL with `id, input, expected, split (dev|test|heldout), labels_status (draft|approved), labeller, labelled_at`.
- Runners: deterministic checks, metric functions, LLM-judge with rubric, repeated runs and confidence intervals (bootstrap).
- Report: Markdown + JSON summary; pushes to P2 evidence API.
- Refuses to compute headline metrics on items whose `labels_status` is not `approved` (see evaluation integrity standard).

### `web/ui`
Design tokens, layout shell (top bar, side navigation, content), data table, form controls, status badges, empty/loading/error states, toasts, confirmation dialogs, evidence panel, diff viewer. See `docs/standards/design-system.md`.

## 4. Shared infrastructure

- `infra/compose.base.yml` (Postgres, Caddy, LiteLLM, Langfuse, Prometheus, Grafana, Loki, GlitchTip), `infra/compose.apps.yml` (product services), overrides for `dev`, `staging`, `prod`.
- `infra/litellm/config.yaml`: model list, virtual keys per use case, budgets.
- `infra/caddy/Caddyfile`: subdomains `onboarding.`, `gate.`, `planner.`, `llm.` (internal only), `grafana.` (auth).
- `infra/backup/`: nightly dump, weekly restore test into a scratch database.
- `.github/workflows/`: `ci.yml` (lint, type check, tests), `eval-gate.yml` (runs `aigate check`), `deploy.yml` (staging on main, production on tag).

## 5. Time and cost savings from reuse

| Reuse | Saving |
|-------|--------|
| Auth, audit, evidence built once | ≈ 60 hours of implementation across three products |
| Shared design system | ≈ 40 hours; consistent look across demos |
| One Compose stack and CI templates | ≈ 30 hours; one set of runbooks |
| `evalkit` shared by all products | ≈ 25 hours; one evaluation story in interviews |
| Gateway shared by P1 and P2 judge | Single cost and policy view |
