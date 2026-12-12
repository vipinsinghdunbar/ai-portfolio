# Release policies (policy as code)

Each AI use case has one policy file. `aigate check` reads the evaluation results and evaluates every rule. A release passes only if all `blocking` rules pass. `warning` rules are reported but do not block. An override requires a user with role `approver`, a written reason, and is recorded in the evidence pack.

Schema (generated from the Pydantic model into `packages/evidence/src/portfolio_evidence/policy_schema.json`; check with `uv run aigate policy lint policies/*.yaml`):
- `use_case_id`, `version`, `owner`.
- `requires`: evidence that must exist (evaluation report, data card, risk assessment, approval).
- `rules`: list of `{id, metric, op, threshold, split, severity, description}` where `op` is one of `>=`, `<=`, `==`, `delta_vs_baseline>=`, `delta_vs_previous>=`.
- `labels`: minimum share of human-approved labels in the evaluated split.
- `budget`: monthly cost ceiling in EUR for the use case's gateway key.

Thresholds marked `provisional: true` (and commented `# PROVISIONAL`) are starting points chosen before any measurement. They must be confirmed or changed by Vipin (decision log) after the first baseline run; until then the gate evaluates that rule in `advisory` mode. Remove `provisional: true` to make the rule enforcing.
