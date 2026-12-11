# P1 Onboarding Copilot — 09 AI governance and security framework

Builds on `docs/standards/ai-governance-baseline.md`.

## 1. Use-case record (registered in P2)
| Field | Value |
|------|-------|
| Use case ID | `p1-mapping` (draft) and `p1-repair` (repair suggestions) |
| Purpose | Propose mapping specifications and validation fixes for invoice onboarding |
| Users | Onboarding specialists, approvers |
| Decision authority | Human approver; deterministic validators |
| Autonomy level | Suggest only (level 1 of 4: suggest → act with approval → act with review → autonomous) |
| Data | Synthetic invoice exports; public examples; no personal data intended |
| Models | Gateway aliases `reasoning-primary`, `reasoning-fallback`, `embed` |
| Risk classification (human-written) | Expected minimal/limited risk under the EU AI Act: not an Annex III use; no interaction with natural persons as subjects of decisions. Transparency: AI suggestions labelled. *To be confirmed by Vipin; not legal advice.* |
| Owner | Vipin |

## 2. Where AI is used and where it is not
| Step | AI? | Reason |
|------|-----|--------|
| Profiling | No | Deterministic statistics are reliable and explainable |
| Mapping draft | Yes | Semantic matching across languages and naming conventions |
| Confidence | Calibrated model on top of AI + deterministic signals | Honest uncertainty |
| Conversion | No | Must be exact and reproducible |
| Validation | No | Official rules are the authority |
| Reconciliation | No | Arithmetic |
| Repair suggestions | Yes, verified in sandbox | Interpreting rule failures is where humans lose time |
| Plain-language rule summaries | Yes, labelled, cached per rule | Helpfulness; the official text is always shown too |
| Approval | No | Accountability |

## 3. Human-in-the-loop design
- Critical BTs require explicit confirmation by a named user.
- Approval requires a second person (four-eyes) outside demo mode.
- Users can reject AI output and the system records why (feedback for evaluation).
- Users can always see the full spec and the evidence behind each suggestion.

## 4. Guardrails
| Risk | Guardrail | Test |
|------|-----------|------|
| Prompt injection via data | Data delimited and labelled untrusted; no tools exposed to model; output schema-constrained; constants proposed by the model must appear in source data or the code-list tables, else flagged | Injection suite (P1-14) |
| Hallucinated mappings | "Not in source" is a valid output and rewarded in evaluation; mandatory gaps shown explicitly | Hallucinated mapping rate metric |
| Over-trust | Confidence bands; critical confirmations; origin labels | Usability observations |
| Silent degradation | CI eval gate; production drift on schema retry rate and acceptance rate | Alerts |
| Cost runaway | Gateway key budget €25/month; per-job token cap | F0-S2 test |
| Provider outage | Fallback alias; baseline fallback | Integration test with failing stub |
| Data leakage to provider | PII filter; no prompt logging by default; EU processing; no-training terms | PII test set; config review |

## 5. LLMOps
- Prompts versioned in `apps/onboarding/prompts/*.vN.md` with header (version, date, author, change note). Any change triggers `eval-gate.yml`.
- Model alias changes are config changes in `infra/litellm/config.yaml` and also trigger the gate (the workflow path filter includes `infra/litellm/**`).
- Recorded responses refreshed per prompt version.
- Langfuse: traces tagged with use case, prompt version, onboarding ID (no content by default).
- Monitoring in production: acceptance rate of AI rows, repair resolution rate, schema retry rate, cost per job, latency. Alert if acceptance rate drops > 15 points week over week.

## 6. Data protection (GDPR)
- Purpose: technical demonstration with synthetic data. Lawful basis is not engaged while no personal data is processed.
- If a pilot processes real exports: invoices contain personal data of sole traders and contact persons. Required before pilot: data processing agreement, records of processing, DPIA screening, retention ≤ 30 days for raw files, EU hosting, sub-processor list (hosting, LLM provider), deletion on request, PII filter enabled.
- Logs: no file contents; IDs and hashes only.

## 7. Security controls
| Area | Control |
|------|---------|
| Authentication | GitHub OIDC (allow-listed logins); session 8 h; re-auth for approval after 30 min idle |
| Authorisation | Role + object-level checks; tested matrix (role × endpoint) |
| API tokens | Scoped (`convert:<onboarding_id>`), expiring, argon2-hashed, revocable |
| Input | Upload limits, defusedxml, XLSX unzip limits (ratio and size), CSV row limits, timeouts |
| Output integrity | HMAC-signed approved specs; validator versions pinned and recorded |
| Secrets | `.env` on server (0600), GitHub environment secrets; gitleaks |
| Supply chain | Locked dependencies (uv.lock, pnpm-lock), pip-audit, Renovate, Trivy |
| Transport | TLS via Caddy; HSTS; strict CSP |
| Audit | All state changes; approval and token events highlighted in admin view |
| Rate limiting | 60 req/min per user UI API; 600 conversions/hour per token |

## 8. Threat model (STRIDE summary)
| Threat | Example | Mitigation |
|-------|---------|-----------|
| Spoofing | Stolen API token | Scope, expiry, revoke, IP allow-list option |
| Tampering | Modified spec used by converter | Signature check |
| Repudiation | "I didn't approve that" | Audit with user ID, timestamp, request ID |
| Information disclosure | IDOR on another onboarding | Object-level authz tests |
| Denial of service | Huge uploads, pathological regex | Limits, regex guard, job timeouts |
| Elevation | Builder approving | Role checks + four-eyes |

## 9. Incident handling
Severity levels S1 (wrong invoice data could reach production conversion) to S4 (cosmetic). S1/S2: disable converter endpoint (feature flag), notify Vipin, open incident in P2, root cause and regression test before re-enabling.
