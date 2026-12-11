# P3 Risk Planner — 07 Prioritised backlog

| ID | Item | Pri | Depends | Est | Milestone | Technical acceptance |
|----|------|-----|---------|-----|-----------|----------------------|
| F0-S3 | C-MAPSS data and licence spike | M | — | 0.5 | Phase 0 | Attribution recorded |
| P3-1 | DataAdapter + C-MAPSS adapter | M | F0-S3 | 1.5 | R0 | Schema tests; data card |
| P3-2 | Fleet config + clock | M | P3-1 | 2 | R0 | Deterministic with seed |
| P3-3 | Feature pipeline fv1 | M | P3-1 | 2 | R0 | Fold-safe; leakage test |
| P3-4 | Baselines + evaluation module | M | P3-3, F0-7 | 1.5 | R0 | Metrics unit-tested against hand-computed values; NASA score formula test |
| P3-M | MLflow service in Compose | M | F0-9 | 0.5 | R0 | Runs logged with Postgres backend |
| P3-5 | LightGBM + Optuna on dev folds | M | P3-4 | 2 | R1 | Reproducible within tolerance |
| P3-SP1 | Conformal spike (CPS vs CQR) | M | P3-5 | 2 | R1 | Decision with evidence |
| P3-6 | TreeSHAP explanations | M | P3-5 | 1 | R1 | Additivity test |
| P3-7 | Risk engine | M | P3-SP1 | 1 | R2 | Monotonic CDF; safety flag tests |
| P3-8 | CP-SAT planner | M | P3-7 | 3 | R2 | 0 violations over 1,000 random instances; time limit honoured |
| P3-9 | Diagnosis + pins/removals | M | P3-8 | 1.5 | R2 | Conflict set maps to user actions |
| P3-10 | Scenarios API | S | P3-8 | 1 | R2 | Compare up to 3 |
| P3-11 | Backtest simulator + policies | M | P3-8 | 3 | R3 | OOF only; seed separation test |
| P3-12 | Backtest report + sensitivity | M | P3-11 | 1.5 | R3 | Labels "simulated" in every output |
| P3-13 | API endpoints | M | P3-7..10 | 2 | R4 | Authz matrix |
| P3-14 | UI S1–S2 | M | F0-8, P3-13 | 3 | R4 | Accessible interval bars |
| P3-15 | UI S3 plan + approval | M | P3-14 | 4 | R4 | Keyboard alternative to drag; safety acknowledgements |
| P3-16 | UI S4–S7 | S | P3-15 | 4 | R4 | States; table toggles |
| P3-17 | Drift job + P2 incident | M | P2-15 | 1.5 | R4 | FD003 scenario opens incident |
| P3-18 | Registry + promotion via P2 | M | P2-4 | 1 | R4 | Promotion refused without pass |
| P3-19 | Import-linter no-LLM contract | M | P3-5 | 0.5 | R1 | CI fails on violation |
| P3-20 | Demo seed + scenario script | M | P3-17 | 1 | R4 | Replay-only demo |
| P3-21 | Practitioner conversations | S | P3-20 | — | R4 | 3 notes logged |
| P3-22 | Opportunistic grouping | C | P3-8 | 1.5 | R5 | Reward term; tests |
| P3-23 | LLM plan summary (flag) | C | P3-15, F0-5 | 1 | R5 | Number check; off by default |
| P3-24 | Outcome feedback metrics UI | S | P3-16 | 1 | R5 | Hidden below n = 20 |
| P3-25 | 1D-CNN comparison | C | P3-5 | 2 | R5 | Reported in model comparison |
| P3-H1 | Security review, ZAP | M | all | 1 | R6 | No high findings |
| P3-H2 | Performance tests | M | P3-8 | 0.5 | R6 | NFRs met |
| P3-H3 | Case study + demo video + external review | M | all | 1 | R6 | Honest framing review |
