# P1 Onboarding Copilot — 07 Prioritised backlog

Order within a milestone is the build order. Priority: M must, S should, C could. Estimates in Claude sessions (~3 h each). Story acceptance criteria are in `02-prd.md`; technical acceptance criteria are listed here.

## M0 Foundation
| ID | Item | Pri | Depends | Est | Technical acceptance |
|----|------|-----|---------|-----|----------------------|
| F0-1 | Monorepo skeleton | M | — | 1 | `make setup`, `make lint`, `make test` succeed on a clean clone |
| F0-S1 | Spike: Peppol validation in Python | M | F0-1 | 1.5 | Agreement report on official examples; decision D-xxxx |
| F0-S2 | Spike: LiteLLM + Langfuse | M | F0-1 | 1 | Keyless call refused; budget exhaustion observed; trace visible |
| F0-S3 | Spike: C-MAPSS data and licence | M | F0-1 | 0.5 | Data stored, attribution text recorded |
| F0-2 | packages/core | M | F0-1 | 1 | Coverage ≥ 90%; problem+json contract test |
| F0-3 | packages/auth | M | F0-2 | 3 | Role-boundary negative tests; token revoke works; replay middleware test |
| F0-4 | packages/audit | M | F0-2 | 1 | UPDATE/DELETE denied for app role (integration test) |
| F0-5 | packages/llm | M | F0-2, F0-S2 | 2 | Schema retry test; replay determinism test; no provider SDK import outside package (pre-commit hook) |
| F0-7 | packages/evalkit | M | F0-2 | 2 | Draft labels excluded from headline metric (test) |
| F0-6 | packages/evidence + `aigate check` | M | F0-7 | 2 | Policy schema validation; blocking rule → exit 1; advisory rule → warning only |
| F0-8 | web/ui design system | M | F0-1 | 3 | axe: zero serious violations on component stories |
| F0-9 | Infra + CI | M | F0-2 | 2 | CI green; images non-root; Trivy no criticals |
| F0-10 | Staging server | M | F0-9, Q-001 | 1 | HTTPS reachable; backups run; restore drill once |
| F0-D1 | Discovery interviews (Vipin) | M | — | — | ≥ 5 interviews logged by end of M2 |

## M1 Data and baseline
| ID | Item | Pri | Depends | Est | Technical acceptance |
|----|------|-----|---------|-----|----------------------|
| P1-D1 | BT catalogue + code lists | M | F0-1 | 1.5 | All Peppol BIS 3.0 BTs with cardinality, level, UBL XPath, critical flag; code lists versioned with source URL and date |
| P1-D2 | Synthetic partner generator | M | P1-D1 | 3 | Generates invoice sets from a canonical model into ≥ 20 layout templates (Danish/English headers, e-conomic-like, Dynamics-like, SAP-like, Navision-like CSV/XLSX, generic XML, JSON); variations: delimiters, encodings, decimal comma, date formats, VAT codes, header/line structures, repeated columns, credit notes, reverse charge; every file marked SYNTHETIC; seedable |
| P1-D3 | Gold mapping format + labelling UI (minimal) | M | P1-D2, F0-7 | 2 | Generator emits *draft* gold mappings from its templates; Vipin reviews each in a simple UI and approves → `labels_status: approved`; audit of who approved |
| P1-D4 | Dataset splits and DVC | M | P1-D3 | 0.5 | Split by layout template (not by file) so test/held-out layouts are unseen; held-out stored outside the default path and access-logged |
| P1-D5 | Public examples set | S | P1-D1 | 0.5 | Official Peppol/EN 16931 example UBL files used for validator tests and as reverse-engineered source layouts |
| P1-B1 | Baseline mapper | M | P1-D1 | 2 | Implements §6.2 of 03; unit tests per scoring component |
| P1-E1 | P1 evaluation runner | M | P1-B1, F0-7 | 2 | Metrics: field-mapping accuracy, critical-field accuracy, unmapped-mandatory recall, (later) first-pass validation rate; per-layout breakdown; bootstrap CI |

## M2 Ingest → convert → validate
| ID | Item | Pri | Depends | Est | Technical acceptance |
|----|------|-----|---------|-----|----------------------|
| P1-1 | Onboarding CRUD (E1) | M | F0-3, F0-4 | 1.5 | PRD E1 AC; authz tests |
| P1-2 | Upload + storage (E2-S1) | M | P1-1 | 1.5 | Limits, types, defused XML, hash dedupe; security tests for XXE, zip bomb, oversize |
| P1-3 | Profiler (E2-S2) | M | P1-2 | 3 | §6.1; structure inference correct on ≥ 90% of dev layouts (measured, reported) |
| P1-4 | MappingSpec model + schema + transforms | M | P1-D1 | 2.5 | Allow-list enforced; property tests (Hypothesis) for parse_decimal/parse_date; regex guard |
| P1-5 | Conversion engine | M | P1-4 | 3 | Determinism test (100 runs identical hash); UBL element order per BIS |
| P1-6 | Validators (XSD + Schematron) | M | F0-S1, P1-5 | 2 | Pinned versions; results match reference on official examples |
| P1-7 | Reconciliation | M | P1-5 | 1.5 | Property tests: generated balanced invoices pass, perturbed ones fail with correct rule |
| P1-8 | Conversion jobs + results API | M | P1-5..7 | 1.5 | Job states; partial failures surfaced |

## M3 AI draft and repair
| ID | Item | Pri | Depends | Est | Technical acceptance |
|----|------|-----|---------|-----|----------------------|
| P1-9 | Context builder + PII filter | M | P1-3 | 1.5 | PII test set: emails/phones/names redacted; token budget respected |
| P1-10 | Draft agent (E3-S1) | M | P1-9, F0-5, P1-B1 | 3 | Schema-valid output or baseline fallback; prompt versioned; recorded responses saved for replay |
| P1-11 | Draft evaluation on dev | M | P1-10, P1-E1 | 1 | 3 runs, mean + CI vs baseline in report; no test/held-out access |
| P1-12 | Confidence calibration | S | P1-11 | 1.5 | Reliability diagram; bands from calibrated scores or labelled "uncalibrated" |
| P1-13 | Repair agent + sandbox (E5-S2) | M | P1-6, P1-7, P1-10 | 3 | Each suggestion verified before display; outcome logging |
| P1-14 | Injection and abuse test suite | M | P1-10, P1-13 | 1.5 | ≥ 30 injection cases in data fields; 100% contained (output schema-valid, no instruction-following signs, no unexpected constants) |
| P1-15 | Library matching (E3-S3) | S | P1-10 | 2 | pgvector header signature; match shown with source version |

## M4 Review, approval, export, minimal gate
| ID | Item | Pri | Depends | Est | Technical acceptance |
|----|------|-----|---------|-----|----------------------|
| P1-16 | UI: list, new, samples (S1–S3) | M | F0-8, P1-1..3 | 3 | States implemented; Playwright tests |
| P1-17 | UI: mapping workbench (S4) | M | P1-16, P1-10 | 4 | Keyboard support; live preview; optimistic locking conflict UI |
| P1-18 | UI: validation + repairs (S5) | M | P1-17, P1-13 | 3 | By rule / by invoice; diff accept/reject |
| P1-19 | Approval + versions + signing (E6, S6) | M | P1-18 | 2 | Four-eyes enforced; signature verified; immutable versions |
| P1-20 | Export + converter CLI/API (E7) | M | P1-19 | 2 | Unsigned spec refused; invalid output → exit 1 / 422 |
| P1-21 | Evidence push + P1 policy in CI | M | F0-6, P1-11 | 1 | eval-gate workflow runs; degraded-prompt PR blocked (demonstration recorded) |
| P1-22 | Replay demo mode + seed | M | P1-19 | 1.5 | No live LLM calls in DEMO; seeded journeys J1–J4 |
| P1-23 | Test-split evaluation and report | M | P1-21 | 1 | Results in `METRICS.md` with links; method reviewed by Vipin |
| P1-24 | Staging deploy + smoke suite | M | F0-10, P1-22 | 1 | Smoke tests green after deploy |

## M5 Advanced (later phases)
| ID | Item | Pri |
|----|------|-----|
| P1-25 | Drift detection (E8) | S |
| P1-26 | Version diff (E6-S2) | S |
| P1-27 | Onboarding report (E7-S3) | S |
| P1-28 | Baseline vs AI side-by-side (E3-S2) | S |
| P1-29 | Danish UI strings | C |
| P1-30 | Library curation (E9-S3) | C |
| P1-31 | Retention job (E11-S4) | S |
| P1-32 | Onboarding analytics (time per stage from audit) | C |

## M6 Hardening
| ID | Item | Pri |
|----|------|-----|
| P1-H1 | Threat model review + OWASP ASVS L2 checklist | M |
| P1-H2 | Load test (k6): 10 concurrent users, 1,000-invoice conversion | M |
| P1-H3 | Held-out evaluation (once) and final report | M |
| P1-H4 | Case study, README, 3-minute demo video | M |
| P1-H5 | External method review | M |

## Appendix A — discovery interview guide (30 minutes)
1. Tell me about the last time you connected a new sender or trading partner. What happened, step by step?
2. How long did it take from first file to first valid invoice? Where did the time go?
3. Which validation errors take longest to resolve? Can you show an example?
4. How do you record mapping decisions today? Who approves?
5. What happens when the partner's ERP changes its export?
6. Where would you not trust software to make a suggestion? Why?
7. If a tool cut the time in half, what would it need to show you to be trusted?
Record: role, organisation type (no names without consent), quotes, time estimates as stated (not measured), and the answer to "would you test a prototype?".
