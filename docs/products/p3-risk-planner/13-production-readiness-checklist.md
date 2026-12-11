# P3 Risk Planner — 13 Production-readiness checklist

## Product
- [ ] MVP stories meet acceptance criteria; J1–J5 pass on staging.
- [ ] Demo banner and NASA attribution visible; "simulated" labels on all simulated values.
- [ ] Practitioner conversations logged (observations only).

## Model quality and governance
- [ ] Gate `p3-rul` pass recorded for the production model version.
- [ ] Baseline comparison, CV results, single test evaluation, coverage by RUL band, worst-unit analysis in report.
- [ ] Conformal method decision (P3-SP1) with evidence.
- [ ] Model card and data card published; limitations and "not for" list.
- [ ] Leakage and reproducibility tests pass.
- [ ] Import-linter no-LLM contract passes.

## Planner and backtest
- [ ] Property tests: zero constraint violations; time limit honoured.
- [ ] Infeasibility diagnosis demonstrated.
- [ ] Backtest report with CIs, sensitivity, assumptions and explicit non-wins.

## Monitoring
- [ ] Drift job, PSI threshold, incident creation and promotion block demonstrated (FD003).
- [ ] Rolling coverage metric in place (shown when n ≥ 20).
- [ ] Alerts configured and test-fired.

## Security and operations
- [ ] Authz matrix tests; admin endpoints restricted; MLflow behind allow-list.
- [ ] Backups include planner DB and MLflow artefacts; restore drill done.
- [ ] Model rollback via alias tested.
- [ ] Dependency, image and secret scans clean.

## Documentation
- [ ] README, runbooks, ADRs, method write-up; honesty review of wording.

## Approval
- [ ] `/release-check p3` output attached; Vipin approved production deployment.
