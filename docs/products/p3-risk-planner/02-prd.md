# P3 Risk Planner — 02 Product requirements document

## 1. Overview
A fleet of assets reports sensor cycles daily (simulated from C-MAPSS trajectories by a "fleet clock"). Each day the system predicts RUL with calibrated intervals, converts predictions into failure probabilities within the planning horizon, weights them by consequence, and proposes a maintenance plan that respects crew capacity, maintenance windows and part lead times. A planner reviews, adjusts and approves the plan. Monitoring watches for data drift and model degradation.

## 2. Core workflows
- **W1 Daily risk review:** planner opens Fleet → sees assets ranked by risk with intervals and reasons → opens an asset to inspect sensor trends and explanation.
- **W2 Plan generation:** planner sets horizon (default 14 days) and constraints → system proposes a plan → planner reviews expected cost/risk summary → adjusts (pin, move, remove with reason) → re-optimises around pins → approves.
- **W3 What-if:** planner changes crew capacity, lead times or consequence class → compares scenarios side by side.
- **W4 Model release:** ML engineer trains a new model version → evaluation → P2 gate (`p3-rul` policy) → promotion to `production` alias only on pass.
- **W5 Drift:** monitoring detects drift (e.g. FD003 data injected) → alert → P2 incident → promotion blocked → engineer reviews.
- **W6 Backtest:** analyst runs policy comparison on the simulated fleet with chosen cost assumptions → report with sensitivity analysis.

## 3. Epics, stories and acceptance criteria
### E1 Data and fleet (M)
- **P3-E1-S1** As an ML engineer, I load C-MAPSS through the `DataAdapter` interface, so the product does not depend on one dataset.
  - AC1: Interface methods: `list_assets()`, `get_cycles(asset_id, until)`, `get_failure_labels()` (where known), `metadata()`.
  - AC2: C-MAPSS adapter validates schema (26 columns), unit IDs, monotonic cycles; data card generated (source, licence, attribution, splits).
- **P3-E1-S2** As an admin, I configure the simulated fleet (sites, crews, capacities, consequence classes, part types, lead times, windows) in YAML, versioned. AC: schema-validated; shown in UI; changes audited.
- **P3-E1-S3** The fleet clock advances one simulated day per trigger (manual or scheduled), releasing new cycles per asset. AC: deterministic with seed; reset to a scenario start.

### E2 Prediction with uncertainty (M)
- **P3-E2-S1** As a planner, I see for each asset: predicted RUL, 80% and 90% intervals, and data freshness.
  - AC1: Every prediction has intervals; an endpoint without intervals fails contract tests.
  - AC2: Predictions stored with model version, feature version, timestamp.
- **P3-E2-S2** As a reliability engineer, I see why the model predicts what it does: top feature contributions (TreeSHAP) and sensor trends with the windows used. AC: contributions sum check; plain-language names for sensors (e.g. "HPC outlet temperature (T30)") with source mapping documented.
- **P3-E2-S3** Failure probability within horizon: P(RUL ≤ h) for h in the plan horizon days, from the predictive distribution. AC: monotonic non-decreasing in h; reliability diagram on test units.

### E3 Risk engine (M)
- **P3-E3-S1** Risk score = P(failure within horizon) × consequence cost (by class), plus a safety flag that forces review if P > threshold for class A.
  - AC: risk breakdown visible (probability, consequence, safety flag); deterministic; unit tests.
- **P3-E3-S2** Fleet ranking by risk with filters (site, class, status). (M).

### E4 Planning (M)
- **P3-E4-S1** As a planner, I generate a plan for a horizon of 7–28 days.
  - AC1: CP-SAT model with constraints: crew capacity per site per day; maintenance windows; earliest start from part lead time; at most one maintenance per asset in horizon; pinned tasks respected.
  - AC2: Objective minimises expected cost (03 §6.4); solver time limit 10 s (configurable); returns status (optimal, feasible, infeasible, timeout) and the objective gap.
  - AC3: Infeasible → the UI shows which constraints conflict (via assumption-based diagnosis) and suggests relaxations; never silently drops constraints.
  - AC4: Plan summary: tasks per day, expected failures avoided (expected value), expected cost by component, utilisation.
- **P3-E4-S2** As a planner, I pin, move or remove a task with a reason, and re-optimise around my changes. AC: reasons from list + free text; overrides audited; re-optimisation respects pins.
- **P3-E4-S3** As a planner, I approve a plan, which locks it as the active plan for its horizon. AC: approver role; plan version immutable; previous active plan superseded; export CSV/ICS.
- **P3-E4-S4** What-if scenarios: copy current inputs, change parameters, compare up to 3 scenarios. (S).
- **P3-E4-S5** Opportunistic grouping: reward maintaining assets at the same site on the same day. (C).

### E5 Backtest (M)
- **P3-E5-S1** As an analyst, I run a backtest comparing policies: run-to-failure, fixed interval (N cycles), point-threshold (maintain when predicted RUL < k), risk-based planner.
  - AC1: Uses out-of-fold predictions only (no unit seen in training of the model that predicts it).
  - AC2: Same fleet, same constraints, same random seeds for all policies.
  - AC3: Outputs per policy: unplanned failures, planned maintenance count, mean wasted life, simulated total cost, constraint violations, with bootstrap intervals over fleet resamples.
  - AC4: Sensitivity analysis over failure/planned cost ratio (3×–30×) and crew capacity; report where the policy ranking changes.
  - AC5: Every figure labelled `simulated`; assumptions listed in the report.

### E6 Model lifecycle and governance (M)
- **P3-E6-S1** Training pipeline reproducible from config (DVC + MLflow): data version, feature version, hyperparameters, seed. AC: re-run yields same metrics within tolerance.
- **P3-E6-S2** Evaluation produces a results bundle for `aigate`; model promotion to `production` alias only after P2 decision `pass` (or approved override). AC: promotion API checks decision ID.
- **P3-E6-S3** Model card generated (intended use, limitations, metrics with intervals, data, ethical considerations, not-for list).

### E7 Monitoring and drift (M)
- **P3-E7-S1** Daily drift job computes PSI per feature and dataset-level drift (Evidently) vs training reference; prediction distribution drift; data quality checks (missing sensors, out-of-range).
- **P3-E7-S2** Drift above threshold opens a P2 incident (dedupe) and blocks promotion; banner in UI on affected assets ("Predictions may be unreliable: drift detected on 6 features").
- **P3-E7-S3** Ground-truth feedback: when a simulated asset fails or is maintained, record realised outcome; rolling coverage and error metrics computed when truth becomes available.

### E8 Optional LLM summary (C, off by default)
- **P3-E8-S1** A plain-language summary of an approved plan for operations managers, generated from the plan JSON via gateway alias `fast-cheap`. AC: cannot alter plan; labelled AI-generated; numbers in summary checked against plan JSON (mismatch → summary withheld); flag `p3.llm_summary`.

### E9 Platform (M)
Auth, roles (viewer, planner = builder, approver, admin), audit, demo mode with seeded scenario (including a drift day), NASA attribution in footer and README.

## 4. Edge cases
| Case | Behaviour |
|-----|-----------|
| Asset with very few cycles (< window length) | Prediction marked "insufficient history"; wide interval; excluded from automatic planning unless pinned |
| Sensor constant or missing | Feature pipeline handles constant sensors (dropped by config); missing values flagged in data quality; prediction withheld if critical features missing |
| Predicted RUL negative or above cap | Clip to [0, cap]; interval clipped; flagged |
| All crews full, many high-risk assets | Plan infeasible to cover all; solver prioritises by expected cost; uncovered high-risk assets listed prominently |
| Part lead time beyond horizon | Task cannot be scheduled; shown as "blocked by parts" with earliest date |
| Planner pins conflicting tasks | Infeasible with diagnosis naming the pins |
| Solver timeout | Return best feasible with gap; label "not proven optimal" |
| Drift on a subset of assets | Banner only on affected assets; fleet-level indicator |
| Model version changes mid-horizon | Active plan unchanged; new predictions show; planner can re-plan |
| Clock reset | Clears predictions after reset point; plans archived |

## 5. Non-functional requirements
Prediction for 100 assets < 5 s; planning 100 assets × 14 days < 10 s (time limit); UI p95 < 300 ms; reproducible training; WCAG 2.2 AA; no LLM in critical path (architecture test).

## 6. Release scope
| Release | Contents |
|--------|----------|
| **MVP (Phase 3)** | E1, E2, E3, E4-S1..S3, E5, E6, E7-S1/S2, E9 |
| **Advanced** | E4-S4 what-if compare, E4-S5 grouping, E7-S3 feedback metrics, E8 summary, sensitivity UI |
| **Future** | Real data adapter (pilot), work-order integration, parts inventory optimisation, multi-component assets, survival models comparison |
