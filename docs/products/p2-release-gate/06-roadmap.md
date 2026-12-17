# P2 Release Gate — 06 Development roadmap

The minimal gate is built in Phase 0–1 (F0-6, P1-21). The full product is Phase 2 (weeks 15–24), with judge and value features finishing by week 24.

| Milestone | Weeks | Goal | Exit criteria (all required) |
|-----------|-------|------|------------------------------|
| **G0 Minimal gate** | 1–14 (inside P1 build) | `aigate check` offline; P1 policy enforced in CI | Degraded-prompt PR blocked in CI (recorded); policy lint in pre-commit; contract tests for evaluator |
| **G1 Server core** | 15–17 | Register, artefacts, results, decisions with server re-evaluation and hash chain | API + tests; chain verification test detects tampering; P1 decisions recorded from CI on staging |
| **G2 Console and overrides** | 18–19 | UI S1–S5, overrides, evidence packs | Journeys J1–J3 pass in Playwright; pack manifest hashes verified by test; override demo recorded |
| **G3 Gateway control** | 20–21 | Keys, spend sync, denials, budget alerts | Keyless, wrong-model and over-budget requests demonstrated and visible as denials; spend matches LiteLLM report within rounding |
| **G4 Judge, value, incidents** | 22–23 | Calibration flow, value view, incidents, retention | Calibration run with ≥ 100 human-rated items (Vipin + one other rater if available); κ reported whatever the result; value view kinds enforced by type tests |
| **G5 Action release** | 24 | `aigate-action@v1` published; used in a separate sample repository | External repo PR shows gate comment; README with quick start; semantic versioning |
| **G6 Hardening** | 36–40 | Security review, performance, case study | Readiness checklist complete |

## Task-level instructions (G1–G5)
| ID | Task | Instructions | Est. (build sessions / review h) |
|----|------|--------------|-------------------------------|
| P2-1 | DB schema + migrations | Tables in 03 §5; grants for append-only tables in migration; seed roles | 1.5 / 0 |
| P2-2 | Use-case register API + lifecycle | State machine with tests for every allowed and forbidden transition | 2 / 0.5 |
| P2-3 | Artefacts + results API | Bundle schema validation; items upload to file store; labels share check | 2 / 0 |
| P2-4 | Decisions API with re-evaluation + hash chain | Shared evaluator; 409 on mismatch; chain verify endpoint; tamper test (direct SQL update in test DB with superuser → verify reports break) | 2 / 0 |
| P2-5 | Overrides | Role + re-auth + expiry; `override: never` respected | 1 / 0 |
| P2-6 | Evidence pack builder | Jinja2 report, manifest, ZIP; reproducibility test (build twice → identical manifest) | 2 / 0.5 |
| P2-7 | Console S1–S5 | Per UX spec; all states; Playwright | 5 / 2 |
| P2-8 | LiteLLM admin client + keys UI | Typed client with recorded HTTP fixtures; key shown once; rotation | 2 / 0.5 |
| P2-9 | Spend + denial sync job | Cursor-based; idempotent upserts; stale indicator | 2 / 0 |
| P2-10 | Budget alerts | 80/100% thresholds; Grafana alert rule + in-app event | 1 / 0 |
| P2-11 | Calibration sets + rating UI | Blind rating; multiple raters; keyboard flow | 3 / 6 (rating) |
| P2-12 | Judge runner + statistics | κ, weighted κ, bootstrap CI, position-bias swap, verbosity Spearman | 2 / 0 |
| P2-13 | Judge gating rule | Calibration validity key; force advisory when stale | 1 / 0 |
| P2-14 | Outcome events + value view | Typed value kinds; P1 emits `p1.mapping_approved` | 2 / 1 |
| P2-15 | Incidents + API for products | Dedupe; `no_open_incidents` gate rule | 1.5 / 0 |
| P2-16 | Retention job | Configurable; deletion audit | 1 / 0 |
| P2-17 | GitHub Action packaging | Composite action, container image, versioned release, example workflow | 1.5 / 0.5 |
| P2-18 | External sample repository | Minimal repo with a toy LLM feature and policy to demonstrate the Action | 1 / 1 |
| P2-19 | Register P1 and P3 use cases with human-written AI Act notes | Vipin writes the notes; fields and guidance prepared in advance | 0.5 / 3 |

## Effort and cost
Build ≈ 35–40 sessions; review 50–70 h (reviews, rating, AI Act notes, external repo test). Running cost increment ≈ €0–10/month (judge calls; shares the VPS).

## Risks
| Risk | Response |
|------|----------|
| Judge κ stays below threshold | Keep judge advisory; report result honestly; this is a valid finding |
| LiteLLM admin API changes | Pin LiteLLM version; contract tests on recorded fixtures; upgrade deliberately |
| Scope creep toward GRC suite | Anything not in PRD goes to "Future"; Vipin approves scope changes |
