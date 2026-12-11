# P3 Risk Planner — 06 Development roadmap

Phase 3, weeks 25–35, after P2's gate and incident API exist.

| Milestone | Weeks | Goal | Exit criteria (all required) |
|-----------|-------|------|------------------------------|
| **R0 Data, fleet and baselines** | 25–26 | DataAdapter, C-MAPSS adapter, features `fv1`, grouped CV, baselines, fleet config, clock | Data card; feature pipeline tests (no leakage: scalers fitted per fold); ridge and mean-life baselines measured on CV and recorded; MLflow running |
| **R1 Model and uncertainty** | 27–28 | LightGBM, conformal spike P3-SP1, explanations, evaluation bundle | OOF metrics vs baselines (CV); P3-SP1 decision logged with coverage/width/PIT evidence; FD001 test evaluated once for the release candidate; bundle passes `aigate` locally |
| **R2 Risk and planner** | 29–31 | Risk engine, CP-SAT planner, diagnosis, re-optimise with pins, scenarios API | Planner property tests (no capacity violations across 1,000 random instances); infeasibility diagnosis test; 100 assets × 14 days solves < 10 s |
| **R3 Backtest** | 32 | Simulator, policies, report, sensitivity | 20-seed report with CIs; baseline policies tuned fairly on separate seeds; sensitivity heatmap; all outputs labelled simulated; method reviewed by Vipin |
| **R4 Product UI, approval, monitoring, gate** | 33–35 | Screens S1–S7, approval and overrides, drift job, P2 incident and gate integration, demo scenario | J1–J5 pass in Playwright; drift scenario (FD003) opens P2 incident and blocks promotion (demonstrated); model promotion requires pass; staging deployed |
| **R5 Advanced** | later | Grouping, LLM summary (flag), feedback metrics UI, 1D-CNN comparison | Per item DoD |
| **R6 Hardening** | 36–40 | Security, performance, case study, external review | Readiness checklist complete |

## Task-level instructions
| ID | Task | Instructions | Est. (Claude sessions / Vipin h) |
|----|------|--------------|-------------------------------|
| P3-1 | DataAdapter + C-MAPSS adapter | Protocol class; readers for FD001/FD003; schema validation; data card generator | 1.5 / 0.5 |
| P3-2 | Fleet config + clock | YAML schema; mapping units → assets; seedable clock; DB ingestion | 2 / 1 |
| P3-3 | Feature pipeline `fv1` | Definitions in YAML; fold-safe fitting; unit tests per feature; leakage test (shuffle check) | 2 / 0 |
| P3-4 | Baselines + evaluation module | Mean-life, ridge; metrics RMSE, NASA score, coverage, width, late-critical; bundle writer | 1.5 / 0 |
| P3-5 | LightGBM training + Optuna (dev folds) | Grouped CV; MLflow logging; reproducibility test | 2 / 0 |
| P3-SP1 | Conformal spike | Implement options A and B; compare on calibration units; PIT histograms; log decision | 2 / 1 |
| P3-6 | Explanations | TreeSHAP; sensor name map with source; additivity test | 1 / 0.5 |
| P3-7 | Risk engine | CDF → P(fail ≤ h); consequence; safety flag; tests | 1 / 0.5 |
| P3-8 | CP-SAT planner | §6.4; integer scaling; time limit; status/gap; property tests | 3 / 0.5 |
| P3-9 | Infeasibility diagnosis + pins/removals | Assumption literals; map to user actions; tests | 1.5 / 0 |
| P3-10 | Scenarios API | Copy inputs; parameter overrides; compare | 1 / 0 |
| P3-11 | Backtest simulator + policies | §7; fair tuning; seeds separation | 3 / 1 |
| P3-12 | Backtest report + sensitivity | Bootstrap CIs; heatmap data; assumptions section | 1.5 / 2 |
| P3-13 | API endpoints | Per 03 §9; authz tests | 2 / 0 |
| P3-14 | UI S1–S2 | Ranking with interval bars; asset detail charts | 3 / 1 |
| P3-15 | UI S3 plan + approval | Calendar grid, keyboard alternative, diagnosis panel, safety acknowledgements | 4 / 1.5 |
| P3-16 | UI S4–S7 | Scenarios, monitoring, models, backtest | 4 / 1 |
| P3-17 | Drift job + P2 incidents | PSI, Evidently, dedupe; FD003 scenario | 1.5 / 0.5 |
| P3-18 | Registry + promotion via P2 | MLflow aliases; promotion endpoint checks decision | 1 / 0 |
| P3-19 | Import-linter contract | No LLM in critical modules | 0.5 / 0 |
| P3-20 | Demo seed and scenario script | Days 1–40 normal, day 41 drift injection; replay-only | 1 / 0.5 |
| P3-21 | Practitioner conversations (Vipin) | 3 conversations with maintenance/reliability practitioners using the demo; notes logged | 0 / 4 |

## Effort and cost
Claude ≈ 45–50 sessions; Vipin 50–70 h. Running cost: no LLM by default; MLflow shares the VPS; ≈ €0–5/month incremental.

## Risks
| Risk | Response |
|------|----------|
| Coverage below target | Report honestly; try normalised CPS; widen nominal level; document limitation |
| Backtest favours risk-based policy only under narrow assumptions | Show sensitivity openly; this is a valuable finding, not a failure |
| Planner too slow | Reduce horizon granularity; warm start from previous plan; aggregate low-risk assets |
| UI calendar complexity | Ship list view first, grid second |
