# P2 Release Gate — 07 Prioritised backlog

| ID | Item | Pri | Depends | Est | Milestone | Technical acceptance |
|----|------|-----|---------|-----|-----------|----------------------|
| F0-6 | `aigate check` offline + policy schema | M | F0-7 | 2 | G0 | Exit codes 0/1/2; missing metric fails; advisory mode |
| P2-0a | `aigate policy lint` + pre-commit hook | M | F0-6 | 0.5 | G0 | Line-numbered errors |
| P2-0b | Evaluator contract fixtures | M | F0-6 | 0.5 | G0 | Same fixtures run by CLI and server tests |
| P2-1 | DB schema + migrations | M | F0-4 | 1.5 | G1 | Append-only grants tested |
| P2-2 | Register API + lifecycle | M | P2-1 | 2 | G1 | Transition tests; AI Act fields stored, never computed |
| P2-3 | Artefacts + results API | M | P2-1 | 2 | G1 | Bundle schema; labels share check |
| P2-4 | Decisions + re-evaluation + hash chain | M | P2-3, P2-0b | 2 | G1 | 409 on mismatch; tamper detection test |
| P2-5 | Overrides | M | P2-4 | 1 | G2 | Expiry; never-overridable rules |
| P2-6 | Evidence packs | M | P2-4 | 2 | G2 | Reproducible manifest |
| P2-7 | Console S1–S5 | M | F0-8, P2-2..6 | 5 | G2 | Playwright J1–J3; axe clean |
| P2-8 | Gateway keys (admin client + UI) | M | P2-1 | 2 | G3 | Key shown once; audit |
| P2-9 | Spend + denials sync | M | P2-8 | 2 | G3 | Idempotent; stale indicator |
| P2-10 | Budget alerts | S | P2-9 | 1 | G3 | Alerts fire in test |
| P2-11 | Calibration sets + rating UI (S9) | S | P2-7 | 3 | G4 | Blind; keyboard |
| P2-12 | Judge runner + statistics | S | P2-11, F0-5 | 2 | G4 | Statistic unit tests against known values |
| P2-13 | Judge gating rule | S | P2-12 | 1 | G4 | Stale calibration → advisory |
| P2-14 | Outcome events + value view (S8) | S | P2-7 | 2 | G4 | Type-level kind separation |
| P2-15 | Incidents (S10) + product API | S | P2-7 | 1.5 | G4 | Dedupe; gate rule |
| P2-16 | Retention job | S | P2-1 | 1 | G4 | Deletion audit |
| P2-17 | GitHub Action packaging | M | F0-6 | 1.5 | G5 | Works in external repo |
| P2-18 | External sample repository | M | P2-17 | 1 | G5 | PR comment visible |
| P2-19 | Register P1/P3 with AI Act notes | M | P2-2 | 0.5 | G5 | Notes written by Vipin |
| P2-20 | Register CSV/JSON export | S | P2-2 | 0.5 | G2 | Includes AI Act fields |
| P2-21 | Artefact diff view | S | P2-3 | 1 | G2 | Diff between decisions |
| P2-22 | Demo mode seed (blocked release + override) | M | P2-7 | 1 | G2 | Seeded scenarios visible in DEMO |
| P2-H1 | Security review (ASVS L2), ZAP | M | all | 1 | G6 | No high findings |
| P2-H2 | Performance: CLI 10k items < 5 s; pack < 1 min | M | P2-6 | 0.5 | G6 | Measured |
| P2-H3 | Case study + demo video | M | all | 1 | G6 | Honest wording review |
| P2-C1 | OPA/Rego backend option | C | — | — | Future | — |
| P2-C2 | Sigstore signing of packs | C | — | — | Future | — |
| P2-C3 | ISO/IEC 42001 control mapping view | C | — | — | Future | — |
