# P2 Release Gate — 01 Product strategy

## 1. Problem statement
Teams ship AI features faster than they can show they are safe, effective and affordable. Evaluations live in notebooks, prompts change without review, LLM spend is visible only on the provider invoice, and when someone asks "why did this go live, and on what evidence?" the answer is a Slack thread. Enterprise GRC suites solve the paperwork for large organisations but are heavy, expensive and disconnected from the engineering workflow. Smaller teams and platform teams need something that sits where releases actually happen: in CI and in the LLM traffic path.

Regulatory pressure adds urgency. The EU AI Act phases in obligations from 2025 to 2027 (AI literacy and prohibited practices first, general-purpose AI obligations next, high-risk system obligations later). Even teams outside high-risk categories are asked by customers and auditors for an inventory of AI use, evidence of testing and human oversight. ISO/IEC 42001 and the NIST AI RMF give structure but not tooling.

> Regulatory dates must be re-verified against the Official Journal and Commission guidance before public use; record the check in the decision log.

## 2. Positioning
**Policy-as-code and evidence glue for AI releases, built on open-source components, for teams without an enterprise GRC suite.** Deliberately small. It does not replace LiteLLM, Langfuse or an evaluation framework; it connects them to a release decision and an evidence trail.

## 3. Target users and personas
| Persona | Job to be done | Pain today |
|--------|----------------|-----------|
| **AI product owner** (primary) | Decide whether an AI change can ship; show the value and cost of each AI use case | No single view of quality, cost and risk per use case |
| **AI/ML engineer** | Get a clear pass/fail in CI with reasons; avoid manual paperwork | Ad-hoc thresholds, evidence collection by hand |
| **Platform lead** | Control which models are used, by whom, at what cost | Keys spread across services, surprise invoices |
| **Risk / compliance reviewer** | See an inventory, risk notes, human oversight and evidence for audits | Evidence scattered; no link between policy and actual releases |

## 4. Value proposition
"Every AI release passes the same visible gate: evaluated against thresholds you wrote, with a recorded decision, a downloadable evidence pack, and controlled model access and spend."

## 5. Vision
The gate becomes the standard step between "AI change" and "AI in production" for small and mid-size teams: a CLI and GitHub Action anyone can drop into a repository, with an optional console that keeps the register, evidence, costs and incidents.

## 6. Objectives
1. Ship `aigate` CLI and GitHub Action usable outside this repository (documented, versioned, tested).
2. Gate P1 and P3 releases end to end with evidence packs.
3. Demonstrate control of the LLM path: per-use-case keys, model allow-lists, budgets, denial logs.
4. Make LLM-as-judge trustworthy enough to use, or show clearly why it is advisory.
5. Show cost per successful outcome with honest labels.

## 7. Success metrics
| Metric | Definition | Target | Status |
|-------|-----------|--------|--------|
| Gate coverage | Share of AI-path changes in this repo evaluated by the gate | 100% | TBD (not yet measured) |
| Evidence completeness | Releases with all `requires` artefacts present | 100% | TBD |
| Demonstrated blocks | Releases blocked by a blocking rule (deliberate degradation tests and real regressions) | ≥ 1 real or staged, documented | TBD |
| Out-of-policy denials | Requests denied by gateway policy (wrong model, over budget, no key) observed and logged | Logged with reasons | TBD |
| Judge calibration | Cohen's κ between judge and human raters on calibration set | ≥ 0.6 to enable gating (provisional) | TBD |
| Cost per successful outcome | LLM EUR ÷ outcomes accepted by users (e.g. approved P1 mappings) | Reported, measured only | TBD |
| External adoption (stretch) | Repositories outside this monorepo using the Action | ≥ 1 (own or friendly) | TBD |
| Time to evidence pack | From gate decision to downloadable pack | < 1 min | TBD |

## 8. Competitive landscape (verify during build)
| Category | Examples | Gap P2 targets |
|---------|----------|----------------|
| Enterprise AI governance / GRC | Large GRC suites, specialised AI governance platforms | Heavy, costly, procedural; weak CI integration |
| LLM observability and evaluation | Langfuse, other tracing/eval tools | Measure but do not decide releases or keep evidence packs |
| LLM gateways | LiteLLM and commercial gateways | Control traffic but have no release concept |
| Policy engines | OPA and similar | General-purpose; need AI-specific metrics and evidence model |
P2 combines the last three with a small register and evidence model.

## 9. Assumptions and risks
| ID | Statement | Test |
|----|-----------|------|
| A-0201 | Teams want gating in CI rather than a separate approval tool | Feedback from 3 engineers who try the Action |
| A-0202 | YAML policies are expressive enough for typical thresholds | Write policies for P1, P2-judge, P3; log gaps |
| A-0203 | Judge calibration is achievable with ~100 human-rated items | Calibration experiment |
| R-P2-1 | Seen as "yet another dashboard" | Lead with the CLI/Action and evidence pack, not the console |
| R-P2-2 | Over-claiming compliance | Wording: "supports evidence for", never "compliant with" |

## 10. Scope
**In:** register, artefact versions, evaluation results ingestion and runner, policies and gate, overrides, evidence packs, gateway key management (LiteLLM API), spend and denial views, value view, incidents, AI Act metadata fields, retention settings, `aigate` CLI + GitHub Action.
**Out:** automatic risk classification, legal advice, model hosting, full GRC workflows (policies library, attestations across the company), training-data lineage beyond dataset version references.

## 11. Professional value (summary)
Shows AI governance as an engineering product: policy-as-code, evaluation design, LLMOps, cost control and regulation-aware design. See `docs/portfolio/03-professional-value.md`.
