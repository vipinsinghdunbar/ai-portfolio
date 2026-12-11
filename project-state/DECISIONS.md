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

## D-0004 · 2026-12-11 · Portfolio · Workspace package names and toolchain pins
Status: accepted
Context: F0-1 needed concrete Python distribution/import names and a working web toolchain.
Options: A) bare import names (`core`, `auth`, …); B) prefixed names (`portfolio_core`, …).
Decision: B for shared packages (`portfolio-core` → `portfolio_core`, likewise auth, audit, evidence, llm, evalkit); apps keep `onboarding`, `gate`, `planner` as the docs use. Python pinned to 3.12 via `.python-version`. TypeScript pinned to 6.x because typescript-eslint 8.75 does not support TypeScript 7.
Rationale: bare names like `core` and `auth` collide with PyPI packages and are ambiguous in tracebacks.
Consequences: docs that say `packages/core.settings` mean `portfolio_core.settings`. Revisit the TS pin when typescript-eslint supports TS 7.
Reversibility: easy.
Escalated: no.

## D-0005 · 2026-12-11 · Portfolio · Deploy workflow off until staging exists
Status: accepted
Context: `deploy.yml` builds app images on every push to `main`, but no Dockerfiles or servers exist yet, so every push would fail.
Decision: the build job runs only when the repository variable `DEPLOY_ENABLED` is `true`. Turn it on in F0-10.
Reversibility: easy.
Escalated: no.

## D-0006 · 2026-12-11 · P1 · Peppol validation engine: saxonche + SchXslt, no Java sidecar
Status: accepted
Context: F0-S1 had to show whether the official Schematron rules run from Python (R-03).
Options: A) pyschematron (pure Python); B) saxonche + SchXslt-compiled XSLT; C) Java sidecar (phive or the Peppol testbed).
Decision: B. Compile the pinned `.sch` files to XSLT with SchXslt 1.10.1 at build time and run them with saxonche in-process.
Rationale: B matched 369/369 official Peppol unit-test expectations and agreed exactly with the official CEN XSLT; A cannot load the Peppol rules (XSLT functions inside the schema); C adds a container and a JVM.
Consequences: saxonche (Saxon-HE, MPL-2.0) becomes a P1 dependency; artefact versions are pinned and upgraded deliberately (P1-6). UBL XSD validation via lxml still to be confirmed.
Reversibility: moderate (validator sits behind `onboarding.validation`).
Escalated: no.

## D-0007 · 2026-12-11 · Portfolio · LiteLLM gateway confirmed; Langfuse must be v3
Status: accepted (hosting consequence escalated as Q-004)
Context: F0-S2 checked keyless refusal, model allow-lists, budgets and tracing in CI.
Decision: keep LiteLLM as the gateway (all four controls work). Replace `langfuse/langfuse:2` with Langfuse v3 (web, worker, ClickHouse, Redis, S3-compatible storage) wherever tracing is used; pin image digests rather than moving tags.
Rationale: current LiteLLM exports traces over OTLP, which Langfuse v2 does not serve (HTTP 404).
Consequences: about 3.2 GiB RAM for gateway + tracing before product services; `infra/compose.base.yml` must be updated in F0-9.
Reversibility: easy.
Escalated: yes, hosting size and tracing choice (QUESTIONS.md Q-004).
