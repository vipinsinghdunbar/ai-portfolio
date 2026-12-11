# ADR 0001 — No LLM in the prediction, risk or planning path

**Status:** accepted · 2026-12-11

## Context
Maintenance planning is safety- and cost-relevant. Prediction and optimisation are well served by classical ML and operations research, which are testable and explainable.

## Decision
No LLM is used in prediction, risk scoring or planning. An optional, flag-gated summary may describe an approved plan; it cannot change it, and its numbers are checked against the plan.

## Consequences
- Simpler evaluation and governance; lower cost; no prompt-injection surface in the core.
- Demonstrates judgement about when not to use generative AI.
- Enforced by an import-linter contract in CI.
