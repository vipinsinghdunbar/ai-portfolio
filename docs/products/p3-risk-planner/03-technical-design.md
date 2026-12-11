# P3 Risk Planner — 03 Technical design document

## 1. Stack
| Concern | Choice | Why | Rejected |
|--------|--------|-----|----------|
| Data pipeline | polars, DVC | Fast, reproducible data versions | pandas-only (slower), ad-hoc files |
| Model | LightGBM regressor | Strong on tabular windows; fast; TreeSHAP | Deep sequence models (LSTM/CNN) as optional comparison only: heavier, harder to explain, marginal gain on FD001 |
| Uncertainty | Split-conformal predictive system (`crepes`) and conformalised quantile regression (MAPIE + LightGBM quantile) — chosen by spike P3-SP1 | Distribution-free coverage; full predictive CDF needed for P(RUL ≤ h) | Gaussian assumption on residuals; MC dropout |
| Explanations | TreeSHAP (`shap`) | Exact for trees | LIME (unstable) |
| Optimiser | OR-Tools CP-SAT | Exact for this scale, assumptions for infeasibility diagnosis, free | MILP with CBC (fine but weaker diagnosis), heuristics only |
| Experiment tracking & registry | MLflow (self-hosted, Postgres backend, file artefacts) | Standard; aliases for promotion | W&B (SaaS) |
| Drift | Evidently (reports) + own PSI | Standard reports; PSI for policy metric | — |
| API/UI | Shared stack; charts with Recharts | | |

## 2. Module structure
```
apps/planner/
  src/planner/
    main.py, settings.py, jobs.py, seed.py
    api/            # assets, predictions, ranking, plans, scenarios, backtests, models, drift, clock, fleet
    service/ repository/
    data/
      adapter.py        # DataAdapter protocol
      cmapss.py         # C-MAPSS adapter (FD001..FD004 readers, schema checks)
      fleet.py          # fleet config schema, simulated fleet mapping, clock
    features/
      pipeline.py       # versioned feature definitions
      definitions.yaml
    model/
      train.py          # grouped CV, hyperparameter search (dev only), MLflow logging
      conformal.py      # CPS / CQR wrappers, CDF evaluation
      baseline.py       # ridge regression, mean-life
      evaluate.py       # RMSE, NASA score, coverage, width, late-critical rate → results bundle
      explain.py        # TreeSHAP + sensor name map
      registry.py       # MLflow aliases, promotion via P2 decision
    risk/
      engine.py         # P(fail ≤ h), consequence, safety flag, risk score
    planning/
      model.py          # CP-SAT formulation
      costs.py          # cost tables c[a,t]
      diagnose.py       # infeasibility via assumptions
      scenarios.py
    backtest/
      simulator.py      # fleet simulation over trajectories
      policies.py       # run-to-failure, fixed-interval, point-threshold, risk-based
      report.py         # tables, bootstrap, sensitivity
    monitoring/
      drift.py          # PSI, Evidently report, data quality
      incidents.py      # P2 incident client
    summary/
      llm_summary.py    # optional, flag-gated, number check
  tests/
```

## 3. Data
- **Source:** NASA Prognostics Center of Excellence, C-MAPSS turbofan degradation simulation. Files `train_FD00x.txt`, `test_FD00x.txt`, `RUL_FD00x.txt`. Columns: unit, cycle, 3 operational settings, 21 sensors.
- **FD001:** one operating condition, one fault mode; 100 training units (run to failure), 100 test units (truncated) with true RUL.
- **FD003:** one condition, two fault modes — used as the drift scenario (fault-mode shift).
- **Splits:** training units → 5-fold **grouped** CV by unit for model selection and out-of-fold (OOF) predictions; conformal calibration on a held-back 20% of training units; FD001 test set used only for final reporting and the gate. Hyperparameter search never sees test units.
- **Licence/attribution:** recorded in F0-S3; footer attribution text from the source.

## 4. Features (version `fv1`)
- Drop sensors with near-zero variance in FD001 (determined in code from training data, list logged; expected: s1, s5, s6, s10, s16, s18, s19) and operational settings for FD001.
- Per remaining sensor: last value, rolling mean and std over windows 5/10/20, slope over 20 (OLS), EWMA (α = 0.1); cycle number.
- Standardisation fitted on training folds only.
- Target: piecewise-linear RUL capped at 125 cycles (documented convention; sensitivity to cap 115/130 reported).

## 5. Models
- **Baselines:** (1) mean-life: `max(0, mean_failure_cycle − cycle)`; (2) ridge regression on `fv1`. Policy compares against ridge.
- **Primary:** LightGBM (objective L2; tuned: num_leaves, learning_rate, n_estimators, min_child_samples, feature_fraction) with early stopping on grouped folds; 30-trial Optuna search on dev folds only.
- **Optional comparison:** 1D-CNN on raw windows (if time allows; reported, not shipped unless it wins clearly and stays explainable enough).
- **Uncertainty (spike P3-SP1):**.
  - Option A — `crepes` ConformalPredictiveSystem with normalisation by a difficulty model (k-NN or LightGBM on |residual|): yields a calibrated predictive CDF per prediction; intervals from CDF quantiles.
  - Option B — MAPIE CQR with LightGBM quantile models at 0.05/0.1/0.9/0.95 plus additional quantiles to interpolate a CDF.
  - Choose by validation coverage at 80/90%, mean width, and CDF calibration (PIT histogram) on OOF calibration units. Log decision.
  - Exchangeability caveat: windows from the same unit are dependent; calibration uses a fixed number of random cut points per calibration unit (e.g. 5) to limit dependence. Documented in the model card.
- **Unit conversion:** in the simulation, 1 cycle = 1 day (stated in UI and docs).

## 6. Risk and planning
### 6.1 Failure probability
For asset *a* with predictive CDF `F_a(r) = P(RUL ≤ r)`, the probability of failure by planning day *d* is `F_a(d)`. Monotonic by construction; clipped to [0, 1].

### 6.2 Consequence
Class costs from fleet config: `C_plan` (planned maintenance), `C_fail = k_class × C_plan` (k: A 20, B 8, C 3 by default), `C_down` (downtime per day after failure until repaired, included in `C_fail` for simplicity in MVP). Safety flag: class A with `F_a(7) ≥ 0.2` → must be reviewed explicitly in plan approval.

### 6.3 Risk score (ranking)
`risk_a = F_a(H) × C_fail,a` where H is the horizon. Shown with its components.

### 6.4 Planning model (CP-SAT)
Sets: assets A, days T = {0..H−1}, sites S.
Allowed days for asset a: `T_a = {t ∈ T : t ≥ lead_a, window_a(t) = open}`.
Variables: `x[a,t] ∈ {0,1}` for t ∈ T_a; `y[a] ∈ {0,1}` (not scheduled in horizon).
Constraints:
1. `Σ_t x[a,t] + y[a] = 1` for each a.
2. `Σ_{a ∈ site s} x[a,t] ≤ cap[s,t]` for each s, t.
3. Pins: `x[a,t*] = 1` (as assumption literals for diagnosis).
4. Removed by planner: `y[a] = 1` (assumption literal).
Cost coefficients (integers after scaling by 100):
- `c[a,t] = F_a(t−1) × C_fail,a + (1 − F_a(t−1)) × (C_plan,a + w × E[RUL_a − t | RUL_a > t])` where the last term values wasted life (w = cost per wasted day, default `C_plan / 125`).
- `c_none[a] = F_a(H) × C_fail,a + λ × (F_a(H + 14) − F_a(H)) × C_fail,a` (terminal penalty for deferring risk beyond the horizon; λ default 1.0).
Objective: minimise `Σ c[a,t] x[a,t] + Σ c_none[a] y[a]` (+ grouping reward in advanced scope: `−g × Σ z[s,t]` with `z[s,t]` ≤ indicators of ≥ 2 tasks at site s on day t).
Solver: time limit 10 s, 2 workers, fixed random seed; report status, objective, bound, gap.
**Infeasibility diagnosis:** pins and removals are added as assumptions; on INFEASIBLE, `SufficientAssumptionsForInfeasibility()` gives the conflicting set, mapped back to user actions.
**Robustness view:** evaluate the chosen plan's expected cost under the 10th and 90th percentile CDF shifts (stress), shown as a range.

## 7. Backtest simulator
1. Build a fleet of N assets (default 60) from OOF units (predictions for each unit come from the fold model that did not see it), each starting at a random offset in its trajectory (seeded).
2. Daily loop for 365 days: release one cycle per asset; on planning days (every 7 days) produce predictions and a plan per policy; execute tasks for the day; if the true failure cycle is reached before maintenance → failure event (cost `C_fail`), asset replaced by a new trajectory; maintenance → `C_plan` + wasted life (true RUL at maintenance), asset replaced.
3. Policies: run-to-failure; fixed-interval N (chosen as the best fixed N on dev seeds — fair tuning); point-threshold k (best k on dev seeds); risk-based planner. All face the same capacity constraints (non-optimising policies schedule greedily by their rule, earliest first).
4. 20 seeds for report (separate from tuning seeds); bootstrap CIs; sensitivity grid over `k_class` multipliers (3×–30×) and capacity (±50%).
5. All outputs labelled `simulated`.

## 8. Data model (database `planner`)
| Table | Key columns |
|------|-------------|
| `fleet_config_version` | `version`, `content` JSONB, `sha256`, `created_by` |
| `site`, `asset` | asset: `external_ref` (dataset unit), `site_id`, `class`, `part_type`, `status` |
| `clock_state` | `scenario`, `day`, `seed` |
| `cycle_observation` | `asset_id`, `cycle`, `setting_1..3`, `s1..s21` (real columns), `ingested_at` (index asset, cycle) |
| `model_version` | `mlflow_run_id`, `version`, `alias` (staging/production/archived), `feature_version`, `gate_decision_id`, `metrics` JSONB |
| `prediction` | `asset_id`, `as_of_cycle`, `rul_point`, `lo80`, `hi80`, `lo90`, `hi90`, `cdf` JSONB (days 0..H+14), `shap_top` JSONB, `model_version_id`, `quality_flags` text[] |
| `risk` | `prediction_id`, `p_horizon`, `c_fail`, `risk_score`, `safety_flag` |
| `plan` | `horizon_start_day`, `days`, `status` (draft, approved, superseded), `inputs` JSONB, `solver_status`, `objective`, `bound`, `gap`, `approved_by`, `approved_at`, `scenario_name` |
| `plan_task` | `plan_id`, `asset_id`, `day`, `origin` (optimiser, pinned, moved), `expected_cost` |
| `plan_override` | `plan_id`, `asset_id`, `kind` (pin, move, remove), `from_day`, `to_day`, `reason_code`, `reason_text`, `user_id` |
| `drift_report` | `day`, `psi` JSONB, `max_psi`, `dataset_drift` bool, `evidently_report_key`, `incident_id` |
| `backtest_run` | `config` JSONB, `seeds`, `results` JSONB, `report_key`, `status` |
| `outcome` | `asset_id`, `day`, `kind` (failure, maintenance), `true_rul_at_event` |

## 9. API (`/api/v1`)
| Method & path | Role | Purpose |
|---------------|------|---------|
| `GET /fleet/ranking?site=&class=` | viewer | ranked assets with intervals and risk |
| `GET /assets/{id}` · `/assets/{id}/series?sensors=` · `/assets/{id}/predictions` | viewer | detail, trends, history |
| `POST /plans` (horizon, scenario params) → 202 | planner | generate |
| `GET /plans/{id}` · `PATCH /plans/{id}/tasks` (pin/move/remove + reason) · `POST /plans/{id}:reoptimise` · `POST /plans/{id}:approve` · `GET /plans/{id}/export?format=csv|ics` | viewer / planner / approver | plan lifecycle |
| `POST /scenarios/compare` | planner | what-if |
| `POST /backtests` → 202 · `GET /backtests/{id}` | admin | backtest |
| `GET /models` · `POST /models/{version}:promote` (requires gate decision) | admin | registry |
| `GET /drift` · `GET /drift/{day}` | viewer | monitoring |
| `POST /clock:advance` · `POST /clock:reset` | admin | simulation |
| `GET /fleet/config` · `PUT /fleet/config` | admin | fleet config |

## 10. Architecture test: no LLM in the critical path
An import-linter contract forbids `planner.model`, `planner.risk`, `planner.planning`, `planner.backtest` from importing `packages/llm` or `planner.summary`. CI fails on violation.

## 11. Observability
Metrics: `p3_prediction_latency_seconds`, `p3_solver_status_total{status}`, `p3_solver_seconds`, `p3_max_psi`, `p3_rolling_coverage_90`, `p3_overrides_total{kind}`. Alerts: max PSI > 0.25, rolling coverage < 0.8 (when ≥ 20 outcomes), solver infeasible rate > 20% of runs.
