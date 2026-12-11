# P3 Risk Planner — 01 Product strategy

## 1. Problem statement
Predictive-maintenance projects often stop at a model that predicts remaining useful life (RUL). Planners cannot act on a number without knowing how certain it is, what the consequence of failure would be, and whether crews, parts and maintenance windows allow the work. The result is that predictions sit in dashboards while maintenance continues on fixed intervals or after breakdowns. The gap is not a better model; it is the step from prediction to a feasible, explainable, approved plan.

## 2. Positioning and honesty
A **method and product demonstration** of decision-grade predictive maintenance: calibrated uncertainty → risk → constrained plan → human approval → monitoring. It uses NASA's public C-MAPSS turbofan simulation data. **It makes no claims about aviation, wind, energy or any specific sector's performance.** A `DataAdapter` interface allows a real dataset to be plugged in during a pilot.

## 3. Target users and personas
| Persona | Job to be done | Pain today |
|--------|----------------|-----------|
| **Maintenance planner** (primary) | Build next fortnight's work plan within crew, parts and windows | Juggling spreadsheets; predictions not in a usable form |
| **Reliability engineer** | Decide which assets need attention and why; challenge the model | Black-box scores; no uncertainty; no way to record disagreement |
| **Operations / asset manager** | Balance cost, availability and risk | No view of the trade-off between early maintenance and failure risk |
| **Data scientist / ML engineer** | Keep the model trustworthy in operation | Monitoring disconnected from action |

## 4. Value proposition
"Turn remaining-useful-life predictions into a risk-ranked, feasible maintenance plan with honest uncertainty, clear reasons, and an engineer's approval — and know when the model stops being trustworthy."

## 5. Vision
A planning assistant that operations teams trust because it shows its uncertainty, respects real constraints, explains itself, accepts overrides, and raises its hand when the data drifts.

## 6. Objectives
1. Calibrated RUL intervals with measured coverage on unseen units.
2. A risk model linking failure probability within a horizon to consequence.
3. A CP-SAT planner respecting crew capacity, maintenance windows and part lead times, with what-if analysis.
4. A backtest comparing run-to-failure, fixed-interval, point-threshold and risk-based policies on the same simulated fleet.
5. Engineer approval, override with reason, and override analysis.
6. Drift monitoring that opens a P2 incident and blocks promotion.

## 7. Success metrics
| Metric | Definition | Target | Status |
|-------|-----------|--------|--------|
| RMSE (FD001 test) | Root mean squared error of RUL at last observed cycle, capped target 125 | Lower than baseline; literature range used as context only | TBD (not yet measured) |
| NASA asymmetric score | Standard C-MAPSS scoring function (penalises late predictions more) | Lower than baseline | TBD |
| Interval coverage | Share of test units whose true RUL lies within the 90% interval | 0.85–0.95 | TBD |
| Interval width | Mean width of 90% intervals | Reported (narrower at equal coverage is better) | TBD |
| Late critical predictions | Units with true RUL < 30 where prediction exceeds truth by > 15 | ≤ 5% (provisional) | TBD |
| Unplanned failures (backtest) | Failures before maintenance in simulated fleet | Fewer than fixed-interval at equal or lower cost | TBD (simulated) |
| Wasted life (backtest) | Mean remaining cycles at maintenance | Reported per policy | TBD (simulated) |
| Simulated cost | Sum of maintenance, failure and downtime costs under stated assumptions | Reported per policy, labelled simulated | TBD (simulated) |
| Plan feasibility | Constraint violations in generated plans | 0 | TBD |
| Override rate | Share of planned tasks changed by engineers (demo sessions) | Reported with reasons | TBD |

## 8. Competitive landscape (verify)
| Category | Examples | Gap P3 targets |
|---------|----------|----------------|
| Enterprise asset management with predictive modules | Large EAM/APM suites | Heavy, costly; often point scores without calibrated uncertainty |
| Industrial AI platforms | Vendor platforms | Model-centric; planning left to users |
| Open-source PdM examples | Notebooks on C-MAPSS | Stop at RMSE; no planning, governance or monitoring |
P3's differentiation is the full chain with uncertainty and governance, not model novelty.

## 9. Assumptions and risks
| ID | Statement | Test |
|----|-----------|------|
| A-0003 | C-MAPSS licence permits public demo use with attribution | F0-S3 |
| A-0301 | Conformal intervals reach near-nominal coverage on FD001 test units | Measure |
| A-0302 | Planners value feasibility and explanation over marginal accuracy | 3 conversations with maintenance or reliability practitioners |
| R-P3-1 | Seen as academic | Planning layer, operations constraints, engineer workflow, honest framing |
| R-P3-2 | Backtest cost assumptions dominate results | Sensitivity analysis over cost ratios; show where the ranking of policies changes |
| R-P3-3 | Simulated fleet mapping looks artificial | Document mapping clearly; keep it simple and explicit |

## 10. Scope
**In:** C-MAPSS adapter (FD001 primary, FD003 drift scenario), feature pipeline, LightGBM + conformal, risk engine, CP-SAT planner (crew, windows, lead times), backtest, UI (fleet, asset, plan, what-if, approval), drift monitoring, P2 integration, optional LLM summary (off).
**Out:** real sensor ingestion, work-order system integration, spare-parts inventory optimisation, multi-site routing, sector-specific claims.

## 10a. Simulated fleet definition
Each C-MAPSS unit becomes an asset in a fictional fleet: 3 sites, 2 crews per site, capacity 2 jobs per crew per day; assets assigned consequence classes A (high: failure cost 20× planned), B (8×), C (3×); part types with lead times 0, 3 or 7 days; maintenance windows (e.g. site 2 only on weekdays). All values are configuration, documented, and varied in sensitivity analysis.

## 11. Professional value (summary)
Shows classical ML with rigorous evaluation, uncertainty quantification, operations research, human-in-the-loop design and MLOps — and the judgement not to use an LLM where it adds risk without value. See `docs/portfolio/03-professional-value.md`.
