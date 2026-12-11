# P3 Risk Planner — 10 Deployment and operations guide

Shared environments and pipeline as P1 (`../p1-onboarding-copilot/10-deployment-operations.md`). P3 specifics:

## 1. Additional services
`mlflow` (Postgres backend database `mlflow`, artefact volume `mlartefacts`), defined in `infra/compose.apps.yml` under profile `p3`. Worker schedules: fleet clock advance (demo: every hour in production demo, configurable), drift job after each advance, nightly MLflow artefact backup (included in restic set).

## 2. Model deployment
Models are not baked into images. The worker loads the MLflow `production` alias at start and on a `model.promoted` event. Promotion flow: train (local or CI job) → evaluate → `aigate` → `POST /models/{v}:promote` with decision ID → audit → worker reloads. Rollback: re-point alias to previous version (admin action, audited).

## 3. Configuration
`MLFLOW_TRACKING_URI`, `P3_HORIZON_DAYS=14`, `P3_SOLVER_TIME_LIMIT_S=10`, `P3_CLOCK_INTERVAL_MIN`, `P3_DRIFT_PSI_THRESHOLD=0.25`, `P3_FLEET_CONFIG=/config/fleet.yaml`, `P3_LLM_SUMMARY=false`.

## 4. Monitoring and alerts
| Signal | Alert |
|-------|-------|
| `p3_max_psi` | > 0.25 (also opens incident) |
| `p3_rolling_coverage_90` | < 0.80 with ≥ 20 outcomes |
| Solver infeasible/timeout share | > 20% of runs in a day |
| Clock job failures | any |
| Prediction job duration | > 60 s |

## 5. Runbooks
| Situation | Steps |
|----------|-------|
| Drift incident | Confirm data quality; inspect PSI by feature; compare with FD003 scenario; decide retrain or keep; close incident with root cause |
| Coverage degradation | Check drift; recalibrate conformal on recent outcomes (requires new evaluation and gate pass) |
| Solver timeouts | Increase time limit for scenario, reduce horizon, check unusual pins |
| Model rollback | Re-point alias; record decision; open incident if user-facing impact |

## 6. Costs
Shares VPS; MLflow artefacts small (< 1 GB). No LLM costs unless flag enabled.
