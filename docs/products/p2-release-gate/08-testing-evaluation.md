# P2 Release Gate — 08 Testing and evaluation strategy

P2 is mostly deterministic software whose correctness is critical: a wrong gate decision is the worst failure. Testing concentrates on the evaluator, integrity and authorisation.

## 1. Test levels
| Level | Focus | Notes |
|------|-------|-------|
| Unit | Policy evaluator (every op, mode, severity, missing metric, missing previous, tolerance), lifecycle state machine, value kinds, statistics (κ, bootstrap) | Coverage ≥ 95% for `packages/evidence/policy.py` and `gate/domain/` |
| Property-based | Evaluator: monotonicity (raising a `>=` metric never turns pass into fail); idempotence; order independence of rules | Hypothesis |
| Contract | CLI vs server evaluation on shared fixtures (identical decisions); results bundle schema; LiteLLM admin API recorded fixtures | Blocks merge |
| Integration | API + DB: append-only grants, hash chain, override flow, sync job with fake LiteLLM | Postgres service |
| End-to-end | J1–J5 in Playwright; Action in the external sample repo (G5) | |
| Security | Token scopes (results for wrong use case → 403), override by non-approver, re-auth, CSRF, IDOR on decisions, policy change in same PR handled with base-branch policy | |
| Integrity | Tamper test: modify a decision row as DB superuser → chain verification reports the exact break | |
| Reproducibility | Build the same evidence pack twice → identical manifest | |
| Performance | CLI with 10k item results < 5 s; pack build < 1 min; console p95 < 300 ms | k6 + pytest-benchmark |

## 2. Evaluation of the judge (AI component)
| Aspect | Method |
|-------|--------|
| Calibration set | ≥ 100 items from P1 explanation outputs (rule summaries, repair explanations), stratified by rule type; drawn from dev runs |
| Human ratings | Rubric: accurate (no false statement about the rule or data), useful (says what to change), concise; binary pass/fail plus 1–5 usefulness. Vipin rates all; a second rater rates ≥ 30% if available |
| Agreement metrics | Cohen's κ (pass/fail) with bootstrap CI; weighted κ for 1–5; inter-rater κ as the ceiling reference |
| Bias checks | Position swap (pairwise mode), verbosity correlation, sensitivity to irrelevant formatting changes (5 perturbations) |
| Baseline | Simple heuristic judge (length + rule ID mention + keyword overlap) to show what the LLM judge adds |
| Decision | Judge gating allowed only if κ ≥ policy threshold and κ CI lower bound > baseline κ; otherwise advisory, documented |

## 3. Evaluation of the gate as a product (what P2 proves)
| Claim | Evidence |
|------|----------|
| The gate blocks regressions | Staged degradation experiments: (a) prompt with critical instruction removed, (b) weaker model alias, (c) dataset with injected label noise. Record decision outcomes. Plus any real blocks |
| Evidence is complete | Automated check across all decisions: required artefacts present = 100% |
| Access is controlled | Scripted denial tests: no key, wrong model, over budget, over rate → each appears in denials with right category |
| Costs are accurate | Spend view vs LiteLLM global report for the same period: difference ≤ €0.01 per use case per day |

## 4. Fixtures
Policy fixtures for every rule type; result bundles (passing, failing, missing metric, draft labels); recorded LiteLLM admin responses; seeded use cases. No real organisations.

## 5. Quality gates
Same CI gates as all products, plus: evaluator contract tests and integrity tests are required checks on `main`.
