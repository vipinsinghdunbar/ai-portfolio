# P1 Onboarding Copilot — 01 Product strategy

## 1. Problem statement
Connecting a new trading partner to e-invoicing is slow, manual and error-prone. Each partner's ERP exports invoice data in its own layout: different column names, date and number formats, VAT codes, unit codes and party identifiers. An onboarding specialist maps those fields to the target standard (Peppol BIS Billing 3.0, built on EN 16931), runs validators, interprets cryptic rule failures, fixes the mapping, and repeats. Mapping knowledge lives in people's heads and in one-off scripts, so it is not reused and not auditable.

Pressure is rising. EU *VAT in the Digital Age* (ViDA) makes structured e-invoicing the norm for intra-EU B2B transactions from 2030 and lets member states mandate domestic e-invoicing; several neighbouring countries already have B2B mandates or receiving obligations. Denmark has used OIOUBL and NemHandel in the public sector for years and is moving towards Peppol. Every new mandate creates a wave of onboarding work for service providers, ERP partners and finance teams.

> Market facts in this section must be re-verified with primary sources (EU Official Journal, national tax authority pages, OpenPeppol) before any public use. Record the check in `project-state/DECISIONS.md`.

## 2. Target users and personas
| Persona | Context | Job to be done | Pain today |
|--------|---------|----------------|-----------|
| **Onboarding specialist** (primary) | Works at an e-invoicing service provider, Peppol access point or ERP partner; onboards 5–30 senders a month | Get a sender's export producing valid Peppol invoices quickly and safely | Manual mapping, repeated validation cycles, rule errors that are hard to interpret, no reusable library |
| **Integration consultant** | Implements finance integrations for mid-size companies | Deliver a reliable conversion with documentation the client can maintain | Each project starts from scratch; documentation is an afterthought |
| **Finance/IT lead at a sender** (secondary) | Mid-size company asked by customers or law to send e-invoices | Know the mapping is correct and what to change when the ERP changes | Black-box conversions; surprises when an ERP upgrade breaks exports |
| **Approver / team lead** | Accountable for quality | Approve mappings with evidence; see team throughput | No audit trail of who mapped what and why |

## 3. Value proposition
"From a sample export to a validated, approved, versioned Peppol mapping in hours instead of days — with every AI suggestion explained, every invoice checked by the official rules, and a person approving before anything goes live."

## 4. Product vision
A mapping workbench where AI does the tedious first draft and the investigation of validation failures, deterministic validators decide correctness, and specialists spend their time on judgement. Over time the product accumulates a reusable library of approved mappings and transformation functions, so each new onboarding is faster than the last.

## 5. Strategic objectives (12 months from start of build)
1. Demonstrate a working end-to-end flow on realistic synthetic data and public Peppol samples.
2. Show a measured improvement over a non-AI baseline on held-out partners, with human-approved labels.
3. Show safe AI design: no AI output takes effect without validation and approval.
4. Produce a reusable output (mapping spec + reference converter) that works without the product.
5. Validate the problem with at least five practitioners (discovery gate) and record what they said.

## 6. Success metrics
| Type | Metric | Definition | Target | Status |
|------|--------|-----------|--------|--------|
| North star | Time to first valid invoice | Minutes from upload of samples to first invoice passing XSD + Schematron, measured in timed sessions | Lower than manual baseline in timed sessions; target set after baseline | TBD (not yet measured) |
| Quality | Field-mapping accuracy | Correct source→target assignments ÷ gold assignments, held-out partners | ≥ baseline; provisional goal ≥ 0.90 | TBD |
| Quality | Critical-field accuracy | Same, restricted to amounts, VAT category/rate, dates, currency, party IDs | ≥ 0.99 before approval is offered | TBD |
| Quality | First-pass validation rate | Share of sample invoices valid after the first AI draft, before human edits | Reported vs baseline | TBD |
| Effort | Human edits per mapping | Count of field-level changes before approval | Lower than baseline | TBD |
| Safety | Unapproved mappings used in conversion | Count | 0 (enforced) | TBD |
| Cost | LLM cost per onboarding | EUR from gateway | ≤ €0.50 (provisional) | TBD |
| Adoption (pilot only) | Onboardings completed per specialist per week | From audit log | Pilot-defined | TBD |

## 7. Competitive landscape (to research and verify during discovery)
| Category | Examples | Gap P1 targets |
|---------|----------|----------------|
| Peppol access points / e-invoicing networks | Large networks and national providers | Onboarding tooling is internal and often manual; P1 is a specialist workbench with AI drafting and evidence |
| iPaaS / integration platforms | General integration suites with mapping canvases | Generic mapping without Peppol-specific validation loops and repair suggestions |
| ERP-native e-invoicing modules | ERP add-ons | Locked to one ERP; P1 is format-agnostic |
| AI data-mapping tools | General schema-matching products | Not specialised in EN 16931 rules, money reconciliation and approval governance |

Positioning: **specialist, governed, standards-first.** Not a network, not an ERP, not a generic iPaaS.

## 8. Business model hypotheses (for discussion, not to be built)
- Per-onboarding fee or seat licence for service providers and integration partners.
- Free reference converter and spec format to drive adoption; paid workbench, library and team features.
These are hypotheses for interviews only.

## 9. Assumptions and risks
| ID | Assumption / risk | Test |
|----|-------------------|------|
| A-0002 | Onboarding takes days per partner and mapping/validation is the main effort | Five practitioner conversations before week 6 of Phase 1 |
| A-0005 | 3–5 sample files per partner are enough to infer a mapping | Evaluate accuracy vs number of samples (1, 3, 5) |
| A-0006 | Official Peppol validation artefacts can be bundled and versioned in the product | Licence check in F0-S1 |
| R-P1-1 | AI accuracy on critical fields is not high enough to save time | Confidence routing and baseline comparison; product still useful as validation + repair tool |
| R-P1-2 | Practitioners reject AI in financial mapping | Emphasise deterministic authority; measure trust in pilot |

Fallback (critical review P1.7): if the discovery gate fails, reuse the same engine for logistics or order formats where mapping effort is also high.

## 10. Scope boundaries
**In:** invoice and credit note (UBL Invoice / CreditNote, Peppol BIS Billing 3.0), CSV/XLSX/XML/JSON sources, Danish and English headers, mapping workbench, validation, repair suggestions, approval, versioning, drift detection, export of spec and reference converter.
**Out (MVP):** sending through the Peppol network, receiving, OIOUBL output (future), order and despatch documents (future), ERP connectors, PDF/OCR extraction (future, different risk profile).

## 11. Professional and strategic value (summary)
See `docs/portfolio/03-professional-value.md`. In short: shows domain-grounded agentic AI with deterministic guardrails in a regulated, growing Nordic market; demonstrates product discovery, evaluation design and integration engineering together.
