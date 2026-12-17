# Critical review of the three products

**Purpose:** the brief asked for the products to be challenged, not just expanded. This document records what was challenged, what changed, and what remains a risk. Every product document reflects these decisions.

## Cross-cutting challenges

| # | Assumption in earlier plans | Challenge | Decision |
|---|-----------------------------|-----------|----------|
| X1 | "Production-ready products" | Independent builds cannot show production use. Claiming it would not survive an interview. | Target production-grade engineering; production use only via a pilot (Phase 5). |
| X2 | Everything is built automatically, including evaluation | If the same process writes the system and also writes the gold labels, the evaluation is circular and the numbers are worthless. | Gold labels and acceptance thresholds are created or verified by a human. The system may draft candidate labels, marked `draft`, which do not count until a human approves them. |
| X3 | Streamlit for UIs | Fast, but reads as a prototype and limits accessibility, state handling and role-based screens. | React + TypeScript + Vite with a shared design system; FastAPI back ends. |
| X4 | Public demos call LLMs live | Recruiters clicking around would spend money and could abuse the endpoint. | Every product has a **replay mode**: seeded, read-only demo data and recorded LLM responses. Live mode requires login. |
| X5 | "Agentic" as a selling point | Most of each workflow is a fixed pipeline. Calling everything an agent invites scepticism. | Use bounded agents only where the next step genuinely depends on model judgement (P1 repair loop and retrieval choices). Everything else is a deterministic state machine. Documents say so plainly. |
| X6 | Separate infrastructure per product | Triples ops cost and effort. | One monorepo, shared packages, one Compose stack per environment. |
| X7 | Hosted SaaS everywhere | Cost and EU data residency. | Open source, self-hosted on EU VPS; provider-agnostic LLM access through LiteLLM. |

## P1 Onboarding Copilot

| # | Earlier assumption | Challenge | Change |
|---|--------------------|-----------|--------|
| P1.1 | "Partner sends an invoice export; map it to Peppol" | Who actually has this problem? Buyers receive e-invoices already structured. The real mapping work sits with **senders**: companies, and the service providers, access points and integration consultancies that onboard them, converting ERP or accounting exports into Peppol BIS 3.0. | Primary users: onboarding teams at e-invoicing service providers and integration consultancies, and finance-IT teams at mid-size senders. Scenario rewritten accordingly. |
| P1.2 | One-off mapping | Real onboarding is repeated: formats change, customers add fields, ERP upgrades break exports. | Added **mapping library with versions**, **format-drift detection** on new files, and **re-validation** of existing mappings. |
| P1.3 | Field-to-field mapping only | Peppol needs value transformations: dates, decimals, VAT category codes (UNCL5305), currency codes, unit codes (UN/ECE Rec 20), and totals that must reconcile. | Added a **transformation function library** and **code-list lookup tables** with deterministic execution, plus totals reconciliation rules. |
| P1.4 | Output stays inside the tool | Integration teams use iPaaS, XSLT or code. A mapping trapped in the tool has low adoption. | Added **export** of approved mappings as JSON spec, and a documented reference converter (CLI and API) that runs the spec outside the UI. |
| P1.5 | Field-level accuracy is enough | A single wrong VAT category makes an invoice invalid even if 29 of 30 fields are right. | Added **invoice-level correctness** and **critical-field accuracy** (amounts, VAT, parties) as primary metrics. |
| P1.6 | LLM writes transformation code | Code generation from untrusted input is a security risk. | LLM writes only a **declarative mapping spec** validated against a JSON Schema and a whitelist of functions. |
| P1.7 | Demand is real | Unvalidated. | Phase 0 interviews are a hard gate. Fallback scenario (logistics exception handling) documented in the strategy. |

## P2 Release Gate

| # | Earlier assumption | Challenge | Change |
|---|--------------------|-----------|--------|
| P2.1 | Build a governance platform | Competes with ServiceNow, Saidot, OneTrust, Credo AI and with LiteLLM and Langfuse themselves. | Positioned as **policy-as-code and evidence glue** over open-source components, for teams without an enterprise GRC suite. Deliberately small. |
| P2.2 | It lives only inside this portfolio | Reviewers value reusable, independently usable software. | The gate is packaged as a **reusable GitHub Action and CLI** (`aigate`) usable in any repository, plus the web console. |
| P2.3 | Register + gate + gateway is enough | Missing: incidents, versioned prompts and models, human override audit, retention rules, AI Act metadata. | Added **incident log**, **artefact versions**, **override with reason**, **retention policy** and **AI Act metadata fields** (role, risk notes, transparency duties). Classification stays human. |
| P2.4 | LLM judge results are trustworthy | Judges drift and can be biased. | Judge calibration against human labels is a release requirement; calibration below threshold disables the judge for gating. |
| P2.5 | Value view shows ROI | ROI from simulated data is misleading. | Value view separates **measured**, **simulated** and **estimated** values with labels and never sums them. |

## P3 Risk Planner

| # | Earlier assumption | Challenge | Change |
|---|--------------------|-----------|--------|
| P3.1 | C-MAPSS shows wind or medical performance | It is simulated turbofan data. | Positioned as a **method and product** demonstration; sector claims prohibited. Data adapter interface added so a real dataset can be plugged in during a pilot. |
| P3.2 | Rank by risk and crew capacity | Real planning also depends on spare-part lead times, maintenance windows and grouping work on the same asset or site. | Added **parts lead time**, **maintenance windows** and **opportunistic grouping** constraints to the optimiser (MVP: lead time and windows; grouping in advanced scope). |
| P3.3 | Point predictions | Planners need uncertainty to trust a plan. | Conformal intervals are mandatory; plans are evaluated under uncertainty, not on point estimates. |
| P3.4 | Engineers will trust the rank | Trust needs explanation and override. | Added **explanations** (feature contributions plus risk breakdown), **what-if** analysis and **override with reason** feeding back into evaluation. |
| P3.5 | An LLM adds value | Not needed for prediction or optimisation. | No LLM in the critical path. An optional plain-language summary is the only LLM feature, behind the gateway, off by default. |
| P3.6 | Model monitoring is a dashboard | Monitoring must trigger action. | Drift alerts open an incident in P2 and block automatic promotion of new model versions until reviewed. |

## Remaining risks accepted

- P1 demand remains a hypothesis until interviews (Phase 0 gate).
- Peppol validation tooling may need a Java fallback if the Python route is insufficient (spike in Phase 0).
- Synthetic partner formats may flatter P1 results; mitigated by practitioner-made formats and a strict held-out set.
- Calendar time depends on Vipin's availability for labelling and review.
