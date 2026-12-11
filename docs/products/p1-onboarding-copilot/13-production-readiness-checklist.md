# P1 Onboarding Copilot — 13 Production-readiness checklist

Tick an item only with evidence (link to test, report, config or screenshot). "Production" here means the public production environment of the portfolio, not use with real customer data.

## Product
- [ ] All MVP stories in `02-prd.md` meet acceptance criteria (test names listed).
- [ ] Journeys J1–J4 pass end-to-end on staging.
- [ ] Usability test with ≥ 2 practitioners done; findings triaged.
- [ ] Known limitations documented in README and in-app help.

## AI quality and governance
- [ ] Test-split results meet enforcing policy thresholds; thresholds confirmed by Vipin (decision ID).
- [ ] Baseline comparison, 3 runs, CIs, error analysis in the evaluation report.
- [ ] All test and held-out labels approved (`labels_status: approved` = 100%).
- [ ] Injection suite 100% contained.
- [ ] Use case registered in P2 with risk notes; evidence pack generated for the release.
- [ ] Prompt versions and model aliases recorded; replay recordings match current prompt version.
- [ ] Cost per onboarding measured and within budget.

## Security
- [ ] Authz matrix test passes for all endpoints.
- [ ] Upload abuse tests pass (XXE, zip bomb, oversize, wrong type).
- [ ] OWASP ASVS L2 checklist reviewed; exceptions logged.
- [ ] ZAP baseline on staging: no high findings.
- [ ] gitleaks history scan clean; pip-audit/pnpm audit no high/critical; Trivy no critical.
- [ ] Secrets only in server `.env`/GitHub environments; rotation documented.
- [ ] Rate limits active and tested.

## Reliability and operations
- [ ] Health and readiness endpoints; container health checks.
- [ ] Dashboards and alerts configured and test-fired.
- [ ] Backups running; restore drill done within last 30 days (time recorded).
- [ ] Automatic rollback tested once on staging.
- [ ] k6 test results recorded against NFRs.
- [ ] Runbooks reviewed.

## Data protection
- [ ] No real personal data in repository, fixtures, logs or demo DB (scan result).
- [ ] PII filter tests pass; prompt logging off in production.
- [ ] LLM provider terms checked (EU processing, no training on API data) — decision ID.

## Documentation and handover
- [ ] README (run, test, deploy) verified by a fresh clone.
- [ ] ADRs up to date; API docs published (auth-protected).
- [ ] `project-state/` up to date; METRICS.md contains only measured values.
- [ ] Case study draft reviewed for honesty (production-grade vs production use wording).

## Approval
- [ ] `/release-check` output attached; Vipin approved production deployment (QUESTIONS.md ID).
