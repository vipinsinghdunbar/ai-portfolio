# P3 Risk Planner — app rules

Read `docs/products/p3-risk-planner/` (especially 03, 07, 08, 11) before changing this app.

- No LLM in prediction, risk scoring or planning. The optional summary (flag `p3.llm_summary`) reads a finished plan and cannot alter it.
- Every prediction is served with a conformal interval; an endpoint that returns a point prediction alone fails review.
- Data access goes through the `DataAdapter` interface (`planner.data.adapter`); C-MAPSS is one adapter.
- The FD001 test split and any held-out units are never used for model selection. Use grouped cross-validation by unit on the training set.
- The optimiser must return feasibility status; infeasible or timed-out solves are surfaced to the user, never replaced silently by a heuristic without a label.
- Plans become active only after engineer approval; overrides require a reason and are audited.
- Attribute NASA C-MAPSS in the UI footer and README as required by its terms.
