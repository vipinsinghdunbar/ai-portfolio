# Decision log

Append-only. Format: `docs/standards/project-context-framework.md`.

## D-0001 · 2026-12-11 · Portfolio · Three products, one monorepo
Status: accepted
Context: Three portfolio products share auth, audit, evidence, LLM access and evaluation tooling.
Options: A) three repositories; B) one monorepo with shared packages.
Decision: B.
Rationale: Shared components are built once; consistent standards; one CI; P1 can use P2's gate early.
Consequences: CI must be path-filtered; releases are tagged per product.
Reversibility: moderate.
Escalated: no (agreed in planning).

## D-0002 · 2026-12-11 · P1 · LLM proposes, deterministic engine decides
Status: accepted
Context: Invoice mapping errors have financial and legal effect.
Decision: The LLM proposes a declarative mapping specification; a deterministic engine executes it; official validators and reconciliation checks decide validity; a person approves.
Rationale: Accuracy and auditability over autonomy.
Reversibility: hard.
Escalated: no (agreed in planning).

## D-0003 · 2026-12-11 · P3 · No LLM in the risk or planning path
Status: accepted
Context: Maintenance decisions are safety-relevant.
Decision: Prediction, risk and optimisation are classical ML and operations research. An optional LLM summary is off by default and cannot change the plan.
Reversibility: easy (feature flag), but changing it requires a new governance assessment.
Escalated: no (agreed in planning).
