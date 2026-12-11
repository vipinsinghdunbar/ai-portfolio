# P3 Risk Planner — 05 UX/UI specification

Shared design system applies. Routes under `planner.<domain>`. A persistent banner states: "Demonstration on NASA C-MAPSS simulated data. Decision support only."

## 1. Information architecture
```
Fleet (ranking)                 /fleet
Asset detail                    /assets/:id
Plan                            /plans/current, /plans/:id
Scenarios (what-if)             /scenarios
Monitoring (drift, coverage)    /monitoring
Models (registry, cards)        /models
Backtest (reports)              /backtests
Settings (fleet config, clock)  /settings
```

## 2. Journeys
- **J1 Morning review (planner):** Fleet → filter class A → open top asset → check interval and reasons → back → Generate plan.
- **J2 Plan and approve:** Plan draft → summary cards → calendar grid → move one task (reason "crew trained only on Tuesdays") → re-optimise → acknowledge safety-flagged assets → approve → export.
- **J3 Infeasible plan:** pin two tasks on a full day → generate → diagnosis panel names the conflicting pins and capacity → apply suggested relaxation.
- **J4 Drift day (engineer):** alert → Monitoring → PSI by feature chart → linked P2 incident → assets with drift banner.
- **J5 What-if (manager):** Scenarios → baseline vs "one crew sick at site 2" vs "lead time +4 days" → compare expected cost, uncovered risk.

## 3. Screens
### S1 Fleet ranking
- Header with as-of simulated day, model version (badge with alias), drift indicator.
- Table: Rank, Asset (ID + site), Class, Predicted RUL with interval bar (point + 80% band + 90% band; text "62 (41–88)"), P(failure ≤ horizon) (percentage with text band low/medium/high), Risk (€ simulated), Safety flag, Status (planned day / unplanned), Data quality flags.
- Interval bar has accessible text and is never the only representation.
- Filters: site, class, status, risk band; sort by any column.
- Empty: "No assets yet. Advance the simulation clock to ingest cycles." Error: standard.

### S2 Asset detail
- Top: RUL card (point, 80/90% intervals, as-of cycle), risk breakdown (probability × consequence = risk), safety flag explanation.
- CDF chart: P(failure by day d) for d in 0..H+14 with horizon marker.
- "Why this prediction": top 8 TreeSHAP contributions as horizontal bars with plain names and units; note "Contributions explain the model, not the physical cause.".
- Sensor trends: small multiples for the top 6 sensors, with rolling windows shaded.
- Prediction history: point and intervals over the last 30 days.
- Maintenance history and outcomes (simulation).

### S3 Plan
- Summary cards: tasks scheduled, expected failures in horizon (with plan vs without plan, expected values, labelled), expected cost (simulated €) with robustness range, crew utilisation, solver status ("Optimal" / "Feasible, gap 2.1%" / "Infeasible").
- Calendar grid: rows = sites/crews, columns = days; task chips (asset, class, risk band; icon for pinned/moved); capacity counters per cell ("2/2"); closed windows hatched with text.
- Unscheduled list: assets not planned, sorted by risk, with reason (no capacity, blocked by parts until day X, low risk).
- Interactions: drag task to another day (keyboard alternative: select chip → "Move to…" dialog), pin, remove (reason required: dropdown + text).
- Actions: Re-optimise (keeps pins), Approve (approver; dialog lists safety-flagged assets requiring an acknowledgement checkbox each), Export CSV/ICS.
- Diagnosis panel (on infeasible): conflicting items as a list with "Unpin", "Increase capacity for this scenario", "Extend horizon" actions.

### S4 Scenarios
Up to 3 columns; each column shows editable parameters (capacity per site, lead times, class multipliers, horizon) and results (expected cost, expected failures, uncovered high-risk assets, utilisation). Differences highlighted vs baseline. "Promote to plan" creates a draft plan from a scenario.

### S5 Monitoring
- PSI by feature bar chart with threshold line; dataset drift status; data-quality issues table.
- Rolling coverage (90% nominal) and rolling error once outcomes exist, with "n outcomes" displayed; hidden with explanation when n < 20.
- Incidents linked to P2 with status.

### S6 Models
Versions table (version, alias, created, metrics: RMSE, NASA score, coverage, width, late-critical rate — each vs baseline; gate decision link). Model card view. Promote button only when a passing decision exists for that version (disabled otherwise with reason).

### S7 Backtest
Run form (policies, seeds, cost multipliers, capacity variations). Results: table per policy (failures, maintenance count, wasted life, cost — all with CIs and "Simulated" badge), cost-vs-failures scatter per policy and seed, sensitivity heatmap (ratio × capacity → best policy) with accessible table, assumptions list, method link.

## 4. Language and transparency
Use "predicted", "expected", "simulated" consistently. Never "will fail". Every number derived from simulation carries the "Simulated" badge. Units: cycles = days in this simulation (tooltip).

## 5. Accessibility and responsive
Calendar grid navigable by keyboard (arrow keys across cells; Enter opens cell list); drag-and-drop always has a dialog alternative. Charts have table toggles. Mobile: fleet ranking and asset detail usable; plan editing best on desktop, approval usable on tablet.
