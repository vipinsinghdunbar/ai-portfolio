# Portfolio roadmap

**Owner:** Vipin Singh Dunbar · **Version:** 1.0 · **Date:** 2026-12-11 · **Status:** Approved for build

This is the top-level plan for building three AI products in one monorepo. Read it before any product document.

## 1. The three products

| ID | Product | One-line purpose | Primary proof |
|----|---------|------------------|---------------|
| P1 | **Onboarding Copilot** (Agentic Integration Onboarding Copilot) | Turns a customer's or trading partner's ERP invoice export into a validated Peppol BIS Billing 3.0 mapping, with AI proposing and deterministic validators deciding. | Field-mapping accuracy and first-pass validation rate on held-out formats, against a rule-based baseline. |
| P2 | **Release Gate** (AI Governance & Release Gate) | A governance and control layer: use-case register, evaluation runner, policy-as-code release gate, LLM gateway, cost and value tracking, evidence packs. | A blocked release, denied out-of-policy requests, judge-to-human agreement, cost per successful outcome. |
| P3 | **Risk Planner** (Predictive-Maintenance Risk Planner) | Converts remaining-useful-life predictions with calibrated uncertainty into a risk-ranked, capacity-constrained maintenance plan that an engineer approves. | Backtest of risk-based vs fixed-interval vs run-to-failure maintenance; interval coverage; missed critical failures. |

The narrative they build together: **a platform and integration Product Owner who takes AI from idea to a governed, measured system in production-grade form, for generative AI and for classical machine learning.**

## 2. What "production-ready" means here

The brief asks for production-ready products, not prototypes. That is the right engineering standard, but one honest limit applies: an independent build with public and synthetic data cannot prove production *use*. This portfolio therefore targets **production-grade** software and keeps **production use** as a separate, later milestone.

| Level | Meaning | Achievable independently? |
|-------|---------|---------------------------|
| Prototype | Works on the happy path, demo only | Yes, but not the goal |
| **Production-grade** (target) | Authenticated, tested (unit, integration, end-to-end, security, AI evaluation), CI/CD, deployed to staging and production environments, monitored, backed up, documented, with rollback | **Yes** |
| Production use | Real users, real data, an owner, support and measured business outcomes over time | Only with a pilot partner (Phase 5) |

Every document uses this distinction. No document, README, CV line or demo may claim production use until a pilot exists.

## 3. Build sequence

| Phase | Weeks (approx.) | Scope | Exit criteria |
|-------|-----------------|-------|---------------|
| 0. Foundation | 1–3 | Monorepo, shared packages (auth, audit, evidence, LLM client), CI, Docker Compose, staging server, P2 gateway config (minimal), practitioner interviews for P1 | CI green; staging reachable over HTTPS; LLM calls only via gateway; ≥5 interviews logged |
| 1. P1 MVP + minimal P2 gate | 4–14 | P1 end to end; P2 evaluation runner and release gate in minimal form | P1 exit criteria in `docs/products/p1-onboarding-copilot/06-roadmap.md` |
| 2. P2 full | 15–24 | Register, gateway policies, value view, evidence packs, observability | P2 exit criteria |
| 3. P3 MVP | 25–35 | Data pipeline, models, risk engine, planner, UI; release through P2 | P3 exit criteria |
| 4. Hardening and publication | 36–40 | Security review, performance tests, case studies, demo videos, external reviews | Readiness checklists complete for all three |
| 5. Pilot (optional) | After 40 | One real user organisation for one product | Signed scope, real baseline, measured outcome |

Calendar time assumes Claude implements and Vipin specifies, reviews, labels evaluation data and runs interviews, at roughly 8–10 hours a week of Vipin's time. Claude's implementation time is not the constraint; human review, labelling and interviews are.

**Plug-and-play first (D-0012):** products are built ready to use with sample data; criteria that need real or human-labelled data move to a per-product data stage. See `04-plug-and-play.md`.

**Rule:** do not start a phase while the previous phase's exit criteria are unmet. If a gate fails, narrow scope; do not move on to escape it.

## 4. Dependencies

```mermaid
flowchart LR
  F[Phase 0: shared foundation] --> G[P2 minimal: gateway + eval runner + gate]
  G --> P1[P1 Onboarding Copilot]
  P1 --> P2[P2 full: register, policy, value, evidence]
  G --> P2
  P2 --> P3[P3 Risk Planner]
  F --> P3
```

- P1 cannot release without the minimal P2 gate (evaluation runner + threshold check in CI).
- P1 LLM traffic must go through the P2 gateway from day one.
- P3 does not use the LLM gateway for model inference; it registers models and releases through P2's evidence API.

## 5. Shared components (build once)

See `02-shared-components.md` for specifications. Summary:

| Component | Used by | Saves |
|-----------|---------|-------|
| `packages/core` (config, logging, errors, IDs) | All | Consistency |
| `packages/auth` (OIDC login, roles, API tokens) | All | ~15 h per product |
| `packages/audit` (append-only audit events) | All | ~8 h per product |
| `packages/evidence` (evidence record schema and client) | All | Enables P2 governance |
| `packages/llm` (gateway-only LLM client, structured output, retries) | P1, P2 judge | ~10 h; enforces governance |
| `packages/evalkit` (dataset format, runners, metrics, reports) | P1, P2, P3 | ~20 h; one evaluation language |
| `web/ui` (design system, layout, tables, states) | All frontends | ~20 h per product |
| Infrastructure (Compose, Caddy, backups, CI templates) | All | ~15 h per product |

## 6. Cost envelope

| Item | Approach | Indicative monthly cost (verify current prices) |
|------|----------|----------------------------------|
| Hosting (staging + production) | One EU VPS for staging, one for production, Docker Compose, Caddy | €10–30 |
| Database | PostgreSQL 16 in Compose, nightly backups to EU object storage | €0–5 |
| LLM usage | Budgets enforced by the gateway; a replay mode for public demos so visitors never trigger paid calls | €20–50 cap |
| Observability | Self-hosted Langfuse, Prometheus, Grafana, Loki in Compose | €0 (uses VPS) |
| Domain and email | One domain, subdomains per product | €1–2 |
| **Total** | | **≈ €35–90 a month**, capped by budgets |

## 7. Effort envelope (Vipin's time)

| Phase | Vipin hours (specify, review, label, interview, test) |
|-------|------------------------------------------------------|
| 0 | 20–30 |
| 1 | 70–100 |
| 2 | 50–70 |
| 3 | 50–70 |
| 4 | 25–35 |
| **Total** | **215–305** |

Labelling ground truth is the largest human task and cannot be delegated to Claude (see `docs/standards/evaluation-integrity.md`).

## 8. How to start

1. Read `docs/portfolio/01-critical-review.md` to understand what was changed and why.
2. Open the repository in Claude Code and run the `/kickoff` command (`.claude/commands/kickoff.md`).
3. After each session, Claude updates `project-state/`. Start the next session with `/resume`.
