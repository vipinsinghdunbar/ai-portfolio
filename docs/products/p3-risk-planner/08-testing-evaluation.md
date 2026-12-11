# P3 Risk Planner — 08 Testing and evaluation strategy

## 1. Software tests
| Level | Focus |
|------|-------|
| Unit | Feature functions; metrics (RMSE, NASA score, coverage, width); CDF evaluation; risk engine; cost coefficients; fleet config schema |
| Property-based | Planner: random instances never violate capacity, windows or lead times; objective of returned plan ≤ objective of a greedy feasible plan; CDF monotonic; risk monotonic in probability and consequence |
| Leakage tests | Scalers and difficulty models fitted per fold only; shuffling target within units destroys performance (sanity); test units never appear in training data (assertion on IDs) |
| Reproducibility | Same config + seed → metrics within 1e-6 (LightGBM deterministic mode) |
| Integration | Daily cycle job; promotion requires decision; drift → incident via fake P2 |
| Architecture | import-linter: no LLM in critical modules |
| E2E | J1–J5 in Playwright on seeded scenario |
| Security | Authz matrix (planner vs approver vs admin); clock/admin endpoints restricted |
| Performance | Prediction 100 assets < 5 s; planning 100 × 14 < 10 s; UI p95 < 300 ms |

## 2. Model evaluation
### 2.1 Protocol
- Model selection: 5-fold grouped CV on FD001 training units; report mean ± std across folds.
- Calibration (conformal): held-back 20% of training units, with fixed cut points per unit.
- Final test: FD001 test set (100 units, last cycle), evaluated **once per release candidate**, never used for tuning. Results go to the gate.
- Drift scenario: FD003 units streamed after day 40 of the demo; measure detection delay and degraded coverage (reported, not gated).

### 2.2 Metrics
| Metric | Definition |
|-------|-----------|
| RMSE | On capped RUL at last cycle |
| NASA score | `Σ exp(−d/13) − 1` for d < 0, `Σ exp(d/10) − 1` for d ≥ 0, d = predicted − true |
| MAE | Reported for interpretability |
| Coverage 80/90 | Share of true RUL inside intervals |
| Mean interval width 80/90 | Cycles |
| PIT histogram / CRPS | Calibration of the full predictive distribution |
| Late critical rate | true RUL < 30 and predicted − true > 15 |
| Reliability of P(fail ≤ h) | Reliability diagram for h ∈ {7, 14, 30} on calibration units (OOF) |

### 2.3 Baselines
Mean-life and ridge regression (same features). Literature results on FD001 are context only and not used as claims; any comparison cites the paper and notes protocol differences.

### 2.4 Reporting
Per-unit error plot; worst 10 units with analysis; coverage by true-RUL band (does coverage hold near end of life?); comparison table vs baselines; model card.

## 3. Planner and policy evaluation (backtest)
| Aspect | Method |
|-------|--------|
| Fairness | Fixed-interval N and threshold k tuned on tuning seeds; evaluation on separate seeds |
| Uncertainty | 20 evaluation seeds; bootstrap CIs on per-seed totals |
| Sensitivity | Failure/planned cost ratio 3×–30×; capacity −50% to +50%; lead times ×0.5–×2 |
| Metrics | Unplanned failures, planned actions, mean wasted life, simulated total cost, utilisation, constraint violations (must be 0) |
| Honesty | Results labelled simulated; assumptions in report header; statement of where risk-based planning does **not** win |

## 4. Human-in-the-loop evaluation
In demo sessions with practitioners (P3-21): tasks J1–J3; record whether they could explain why the top asset ranks first, whether intervals changed their decision, and override reasons. Observations only; no generalised claims.

## 5. Quality gates
CI as standard; `eval-gate.yml` runs `p3-rul` on model-path changes using cached artefacts; promotion requires a recorded pass; drift incident blocks promotion.
