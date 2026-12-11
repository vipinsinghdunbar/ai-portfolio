# AI governance and security baseline

Product-specific frameworks (document 09 in each product folder) build on this baseline.

## Where AI may and may not be used
| Use AI for | Do not use AI for |
|-----------|-------------------|
| Interpreting unstructured or semi-structured input | Final decisions with financial, safety or legal effect |
| Proposing options with evidence | Executing actions on external systems without approval |
| Ranking and summarising for a human | Computing totals, tax, money, thresholds (deterministic code only) |
| Predicting with quantified uncertainty | Generating gold labels for its own evaluation |
| Explaining a decision computed elsewhere | Access control, policy decisions |

## Mandatory controls
1. **Gateway only.** All LLM calls through LiteLLM with a use-case key, model allow-list, budget and logging.
2. **Structured outputs.** Free-text LLM output never flows into a system action; outputs are validated against schemas.
3. **Deterministic authority.** Validators, policies and computations decide; the model proposes.
4. **Human approval** before any change becomes active (mappings, releases, maintenance plans).
5. **Prompt-injection defence.** Untrusted content is delimited and labelled as data; tools have least privilege; tool outputs are validated; injection test suites run in CI.
6. **Uncertainty is shown.** Confidence or intervals are displayed and below-threshold items are routed to review.
7. **Observability.** Traces (Langfuse), metrics and cost per use case; alerts on cost, error rate and drift.
8. **Evidence.** Every release has an evidence record in P2.

## Data protection (GDPR)
- Default: no personal data. Demo and test data are synthetic or public.
- If personal data appears in uploads (e.g. contact names on invoices), it is redacted before LLM calls by the gateway's PII filter, and raw files are retained for at most 30 days (configurable) and deletable on request.
- Logs store metadata (token counts, latency, model, use case), not prompt text, by default. Prompt capture is opt-in per use case in non-production environments.
- Records of processing and a short DPIA-style assessment are kept per product in document 09.
- LLM providers are configured for EU data processing where available; providers that train on API data are not allowed.

## EU AI Act (orientation, not legal advice)
- Each product records its intended use, the operator's role (provider or deployer), and a reasoned risk assessment written by a human.
- P1 and P2 are expected to fall outside high-risk categories. P3 could approach Annex III (safety component in critical infrastructure) if deployed for real operations; the product is therefore decision support only, with mandatory human approval, and a pilot would require a fresh assessment.
- Transparency: users are told when content is AI-generated (labels on every AI suggestion).
- AI literacy: each product's README explains its limits in plain language.

## Security baseline
- OWASP ASVS level 2 as the checklist for web apps; OWASP Top 10 for LLM applications for AI features.
- TLS everywhere; HSTS; secure cookies; CSRF protection on cookie-authenticated routes; strict CORS.
- Rate limits per user and per IP; upload size and type limits; antivirus scan optional.
- Dependency scanning and image scanning in CI; weekly update PRs (Renovate).
- Least-privilege database roles; secrets via environment files with restricted permissions on servers.
- Security test suite per product (authz negative tests, injection tests, file upload abuse).
