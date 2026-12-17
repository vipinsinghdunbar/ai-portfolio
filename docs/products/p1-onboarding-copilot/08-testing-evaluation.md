# P1 Onboarding Copilot — 08 Testing and evaluation strategy

## 1. Test pyramid
| Level | Scope | Tools | Gate |
|------|-------|-------|------|
| Unit | transforms, money, profiler heuristics, baseline scoring, spec validation, reconciliation | pytest, Hypothesis | Every PR; coverage ≥ 80% overall, ≥ 90% for `domain/`, `engine/`, `validation/` |
| Property-based | `parse_decimal`, `parse_date`, reconciliation invariants, converter determinism | Hypothesis | Every PR |
| Integration | API + DB + jobs; validators on official examples; LLM client with StubProvider and ReplayProvider | pytest + Postgres service | Every PR |
| Contract | OpenAPI schema snapshot; MappingSpec JSON schema snapshot; generated TS client compiles | schemathesis (fuzzing, nightly), openapi-typescript | Every PR (snapshot), nightly (fuzz) |
| End-to-end | Journeys J1–J4 in replay mode | Playwright | Every PR touching web or API; after each staging deploy (smoke subset) |
| Security | authz matrix, upload abuse, XXE, injection suite, rate limits, token scopes | pytest `-m security`, ZAP baseline (nightly on staging) | Every PR (pytest), nightly (ZAP) |
| Accessibility | axe on all screens | Playwright + axe | Every PR touching web |
| Performance | 10 concurrent users; 1,000-invoice conversion | k6 | Before each production release |
| AI evaluation | Draft and repair quality | evalkit + `aigate` | PRs touching AI paths (`eval-gate.yml`); full run before release |

## 2. Fixtures
- Synthetic partner datasets from P1-D2 (SYNTHETIC marker).
- Official example UBL files for validator agreement tests.
- Hand-crafted edge-case files (one per row of PRD §4) in `tests/fixtures/edge/`.
- Recorded LLM responses for replay tests, keyed by input hash and prompt version; regenerated only by an explicit `make record-p1` with live keys.

## 3. AI evaluation design
### 3.1 Datasets
| Split | Content | Use | Labels |
|------|---------|-----|--------|
| dev | 10 layouts × 3–5 files | Prompt/context iteration, calibration fitting | Approved preferred; drafts allowed for iteration but excluded from reported metrics |
| test | 5 unseen layouts | Release gating (CI) | Approved only |
| held-out | 5 unseen layouts | Final report, once per major version | Approved only; access logged |
| security | ≥ 30 injection/abuse cases | Gate P1-R6 | Approved expected behaviour |
| practitioner set (later) | Layouts contributed or reviewed by interviewees (anonymised, synthetic values) | Realism check | Approved |

Split by **layout template**, never by file, so evaluation measures generalisation to new partners.

### 3.2 Metrics
| Metric | Definition |
|--------|-----------|
| Field-mapping accuracy | For each BT in gold: predicted source path + transform semantics equal gold (transform equivalence checked by applying both to sample values and comparing outputs) ÷ number of gold BTs |
| Critical-field accuracy | Same restricted to critical BTs (PRD §6) |
| Unmapped-mandatory recall | Share of truly unavailable mandatory BTs correctly reported as unmapped (not invented) |
| Hallucinated mapping rate | Predicted mappings where gold says "not in source" ÷ predicted mappings |
| First-pass validation rate | Share of sample invoices passing all fatal rules using the first draft without human edits |
| Repair resolution rate | Accepted suggestions that resolve the targeted rule ÷ suggestions shown |
| Edits to approval | In timed sessions: number of field-level edits before approval |
| Time to first valid invoice | Timed sessions with practitioners or Vipin, AI-assisted vs baseline-assisted (counterbalanced order, different layouts) |
| Cost per onboarding | Gateway EUR per draft + repairs |
| Latency | p50/p95 draft job duration |

### 3.3 Baselines
1. **Rules + similarity baseline** (P1-B1) — the required comparator for every AI metric.
2. **Empty start** (manual mapping) — for timed-session comparisons only.
3. **Previous approved AI version** — for regression checks (P1-R5).

### 3.4 Protocol
- AI results: 3 runs (temperature 0 but different provider seeds where supported, and both `reasoning-primary` and `reasoning-fallback` reported separately); mean and 95% bootstrap CI over layouts.
- Report per-layout table and the five worst errors with analysis.
- Statistical comparison vs baseline: paired bootstrap over layouts; state the difference and its CI; avoid significance claims with n=5 layouts — report as indicative.
- Timed sessions: minimum 4 sessions per condition; report raw times and medians; note that participants are not blinded.

### 3.5 Acceptance thresholds
Provisional thresholds live in `policies/p1-mapping.yaml`. They become enforcing only after Vipin confirms them following the first baseline measurement (decision log).

### 3.6 Error analysis taxonomy
Wrong column; right column wrong transform; wrong level; code mapping error; invented value; missed mandatory; date/decimal format; structure error (header/line). Each error in reports is tagged; trends tracked across versions.

## 4. Quality gates summary
| Gate | Where | Blocks |
|------|-------|--------|
| Lint/type/unit/integration | CI | Merge |
| Coverage thresholds | CI | Merge |
| Security pytest + gitleaks + pip-audit | CI | Merge |
| AI eval + policy | `eval-gate.yml` | Merge of AI-path changes |
| E2E smoke | After staging deploy | Promotion to production |
| k6 performance | Release check | Production tag |
| Readiness checklist | `docs/products/p1-onboarding-copilot/13-production-readiness-checklist.md` | Production tag |

## 5. Manual testing
Exploratory session per milestone (60 min) with charter "break the mapping workbench"; findings become backlog items. Usability tests (M4): five tasks, think-aloud, SUS questionnaire, recorded as notes (no claims beyond what was observed).

## 6. Test data governance
No real invoices. If a practitioner shares a real layout, it is recreated synthetically (column names and formats only), and the original is not stored.
