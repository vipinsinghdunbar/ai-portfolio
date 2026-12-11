# Professional and strategic value

This document answers section 10 of the brief for each product and for the portfolio. It is written to be honest in interviews: every claim here is about what the product *demonstrates once built and measured*, not about experience already held.

## Market context (Denmark and the Nordics, December 2026)

Sources and fuller analysis: the research paper "Enterprise AI in Denmark and the Nordics" (December 2026). Key points:
- Denmark leads the EU in enterprise AI use (42% of firms with 10+ employees in 2025, Eurostat), but use is shallow: 45% ad hoc only (DI, 2026) and about 5% report significant ROI (BCG, 2026).
- Employers hire for making AI operable: AI platform and gateway product owners, GenAI product owners with evaluation and guardrail duties, AI governance leads (Nordea, Danske Bank, TDC NET, Økonomistyrelsen and others).
- Danish e-invoicing changes (SAF-T 2.1 from January 2027, Peppol BIS 4 migration 2028–29, EU ViDA cross-border e-invoicing from July 2030) create sustained integration work.
- Energy and industrial firms (Ørsted, Vestas, Siemens Gamesa, Grundfos, Danfoss) invest in predictive maintenance; the gap is turning predictions into decisions.
- The EU AI Act's high-risk obligations apply from 2 December 2027 (stand-alone) and 2 August 2028 (embedded), raising demand for governance evidence.

## P1 Onboarding Copilot

| Question | Answer |
|----------|--------|
| Industry challenge | Slow, error-prone onboarding of trading partners and customers onto structured data exchange; e-invoicing format changes. |
| Job-market alignment | Integration and platform product owners, ERP and e-invoicing programmes, logistics and finance IT, AI product owners. |
| Technical competencies | Bounded agents with tool calling, retrieval (RAG) over standards, structured outputs, deterministic validation (XSD, Schematron), declarative transformation design, security against prompt injection. |
| Product competencies | Problem discovery with practitioners, scoping, baseline design, acceptance criteria, measuring business outcome (onboarding time). |
| Leadership competencies | Deciding where AI must not decide; human approval design; stakeholder interviews. |
| AI literacy shown | Advanced practitioner: knows when an LLM proposes and rules decide; evaluates against a non-AI baseline. |
| Engineering maturity | Production-grade: auth, audit, versioned mappings, CI gates, monitoring, replay demo. |
| How measured and validated | Held-out partner formats with human-approved gold mappings; field, critical-field and invoice-level accuracy; first-pass validation rate; corrections per partner; time per partner; practitioner review recorded in the case study. |
| CV / GitHub / interview | CV: two bullets (build + measured result vs baseline). GitHub: README with problem, architecture, evaluation table, demo video. Interview story: "where I deliberately didn't let the LLM decide". |
| Fit with the others | It is the generative-AI workflow that P2 governs. |

## P2 Release Gate

| Question | Answer |
|----------|--------|
| Industry challenge | AI launched without ownership, testing, cost control or value evidence; AI Act evidence needs. |
| Job-market alignment | AI platform and gateway product owners, GenAI product owners, AI governance and delivery leads, technology delivery managers. |
| Technical competencies | Policy-as-code, CI release gates, LLM gateway configuration, evaluation design, judge calibration, observability, cost attribution, audit trails. |
| Product competencies | Platform product thinking: internal customers, adoption, reusable tooling (GitHub Action), value measurement. |
| Leadership competencies | Turning governance principles into controls teams accept; documenting a rejected use case. |
| AI literacy shown | Advanced: evaluation methodology, judge reliability, lifecycle governance across GenAI and ML. |
| Engineering maturity | Production-grade platform with reusable CLI and Action, negative tests, SLOs. |
| How measured and validated | Blocked releases recorded with evidence; policy test suite pass rate (all should-block blocked); traffic coverage; judge–human agreement (Cohen's kappa); gateway p95 overhead; external review by a platform or governance practitioner. |
| CV / GitHub / interview | Lead project for AI platform and governance roles. Interview story: "how I decide an AI feature is ready, and when I stop it". |
| Fit with the others | The operating layer for P1 and P3. |

## P3 Risk Planner

| Question | Answer |
|----------|--------|
| Industry challenge | Predictions that do not become maintenance decisions; downtime versus over-maintenance. |
| Job-market alignment | Energy, wind, utilities, manufacturing, technical and data product roles. |
| Technical competencies | Time-series feature engineering, gradient boosting, conformal prediction, leakage-free validation, constrained optimisation, MLOps, drift detection. |
| Product competencies | Decision economics, translating model output into planner workflows, what-if analysis. |
| Leadership competencies | Safety-first design: engineer approval, no automatic work orders. |
| AI literacy shown | Advanced practitioner in classical ML and uncertainty; knows when an LLM is unnecessary. |
| Engineering maturity | Production-grade ML service with registry, monitoring, drift-triggered incidents. |
| How measured and validated | RMSE and NASA score vs baselines; interval coverage; missed critical failures; backtest of three strategies with sensitivity analysis; reliability-engineer review. |
| CV / GitHub / interview | Lead project for industrial roles. Interview story: "why the most accurate model is not always the best business choice". |
| Fit with the others | Shows the governance layer works for non-LLM AI; balances a GenAI-heavy market. |

## Coherent narrative

1. **P1** shows you can put generative AI into a real business process and prove it helps.
2. **P2** shows you can make AI safe, tested, costed and measurable — the platform product owner's job.
3. **P3** shows depth beyond LLMs and the discipline of decision-making under uncertainty.

Together: *a platform and integration product owner who takes AI from idea to a governed, measured system.* What the portfolio cannot show — organisational adoption and leadership at scale — must come from employment history and a pilot.
