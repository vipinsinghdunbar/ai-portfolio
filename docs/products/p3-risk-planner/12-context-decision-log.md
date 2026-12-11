# P3 Risk Planner — 12 Persistent context and decision log

## Fixed context
- Data: NASA C-MAPSS FD001 (primary), FD003 (drift); 1 cycle = 1 day in simulation.
- Target: piecewise-linear RUL capped at 125.
- Model: LightGBM + conformal predictive distribution (method chosen in P3-SP1).
- Planner: CP-SAT with crew capacity, windows, part lead times; pins/removals as assumptions.
- No LLM in critical path. Decision support only.
- Simulated fleet: 3 sites, 2 crews/site, classes A/B/C with failure-cost multipliers 20/8/3 (configurable).

## Seed decisions
| ID | Decision | Rationale |
|----|---------|-----------|
| D-P3-01 | No LLM in critical path (ADR 0001) | Safety, testability, judgement signal |
| D-P3-02 | Conformal predictive distribution as uncertainty basis | Needed for P(fail ≤ h) and coverage guarantees |
| D-P3-03 | CP-SAT with assumption-based diagnosis | Explain infeasibility to users |
| D-P3-04 | Out-of-fold backtest, fair baseline tuning | Credible comparison |
| D-P3-05 | DataAdapter interface | Pilot readiness without rewrite |
| D-P3-06 | Ridge regression as gating baseline | Strong simple baseline on same features |

## Seed assumptions
A-0003 (licence), A-0301 (near-nominal coverage), A-0302 (planners value feasibility and explanation).

## Tracker
P3 section of `project-state/PROGRESS.md` with milestones R0–R6.
