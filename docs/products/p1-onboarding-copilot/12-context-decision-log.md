# P1 Onboarding Copilot — 12 Persistent project context and decision log

The general framework is in `docs/standards/project-context-framework.md`. This file seeds P1's context so a new session starts with the right facts.

## 1. Fixed context (changes only via decision log)
- Target standard: Peppol BIS Billing 3.0 (UBL 2.1 Invoice and CreditNote), EN 16931 semantic model.
- Source formats: CSV, XLSX, XML, JSON. Languages: Danish and English headers.
- Authority: validators and reconciliation decide; approver approves; AI suggests.
- LLM use cases: `p1-mapping`, `p1-repair`; aliases via gateway only.
- Evaluation splits by layout template; held-out sealed.
- Data: synthetic only, marked SYNTHETIC.

## 2. Seed decisions (P1-specific, to be copied into `project-state/DECISIONS.md` when P1 starts)
| ID | Decision | Rationale |
|----|---------|-----------|
| D-P1-01 | Declarative MappingSpec (ADR 0001) | Reviewable, safe, portable |
| D-P1-02 | Single-pass constrained generation + deterministic tool steps (ADR 0004) | Predictable cost and behaviour; easier to evaluate |
| D-P1-03 | Baseline mapper is also the fallback (ADR 0006) | Graceful degradation |
| D-P1-04 | Four-eyes approval except labelled demo single-user mode | Accountability |
| D-P1-05 | Signed specs (ADR 0005) | Integrity between approval and use |
| D-P1-06 | Repair suggestions verified in sandbox before display | Avoids showing fixes that do not work |

## 3. Seed assumptions
A-0002 (problem severity), A-0005 (3–5 samples enough), A-0006 (artefact licence) — see `project-state/ASSUMPTIONS.md` and `01-product-strategy.md`.

## 4. Progress tracker template (P1 section of PROGRESS.md)
```
## P1 status
Milestone: M2 (weeks 6–8)
| Item | Status | Evidence | Notes |
|------|--------|----------|-------|
| P1-1 | done | PR #12, tests test_onboarding_api.py | |
| P1-2 | in progress | | XLSX limits pending |
| P1-3 | ready | | |
Exit criteria: 2/4 met (links)
```

## 5. Handover notes template
When work pauses for more than two weeks or changes hands, write `docs/products/p1-onboarding-copilot/HANDOVER.md`: current state, what works (with evidence), what does not, known risks, open questions, how to run everything, where secrets live (not the secrets), next three steps.
