# P2 Release Gate — 13 Production-readiness checklist

## Product
- [ ] MVP stories meet acceptance criteria (test names listed).
- [ ] J1–J5 pass end-to-end; external sample repository shows a working gate comment.
- [ ] P1 and P3 registered with human-written AI Act notes.

## Correctness and integrity
- [ ] Evaluator unit coverage ≥ 95%; property tests pass; CLI/server contract tests pass.
- [ ] Tamper test detects chain break; daily verification job running.
- [ ] Evidence packs reproducible (manifest test).
- [ ] Staged degradation experiments recorded (blocked releases) with evidence.

## AI (judge)
- [ ] Calibration report exists with κ, CI, inter-rater κ, bias checks; gating status matches policy.
- [ ] Judge prompt and alias recorded; calibration validity key enforced.

## Security
- [ ] Token scope tests; override re-auth; CODEOWNERS on policies; base-branch policy in workflow.
- [ ] LiteLLM master key only in backend env (config review).
- [ ] ASVS L2 review; ZAP no high; dependency and image scans clean.

## Operations
- [ ] Sync lag, budget, chain and recording-failure alerts configured and test-fired.
- [ ] Backups and restore drill include `gate` DB and pack storage.
- [ ] Spend reconciliation vs LiteLLM within tolerance for a full week.

## Documentation
- [ ] Policy authoring guide; Action README with quick start; CLI reference.
- [ ] Wording review: no compliance claims; measured/estimated/simulated labels everywhere.

## Approval
- [ ] `/release-check p2` output attached; Vipin approved production and any publication (QUESTIONS.md IDs).
