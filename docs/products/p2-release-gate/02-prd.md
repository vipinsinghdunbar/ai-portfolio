# P2 Release Gate — 02 Product requirements document

## 1. Overview
Four connected capabilities: **Register** (what AI use cases exist, who owns them, what artefacts and risks they carry), **Gate** (evaluate results against policy-as-code and record a decision), **Control** (LLM access, budgets and denials through the gateway), **Evidence and value** (packs for audits, costs and outcomes with honest labels, incidents).

## 2. Core workflows
- **W1 Register a use case:** owner creates a use case → fills purpose, users, autonomy level, data categories, model aliases, human-written risk notes and AI Act fields → links a policy file → status `proposed`.
- **W2 Gate a release in CI:** PR changes a prompt → `eval-gate.yml` runs evaluation → `aigate check` evaluates policy → decision `pass` / `fail` posted to the PR and recorded in the console with an evidence record.
- **W3 Override:** a blocking rule fails for a known, accepted reason → approver opens the decision in the console → overrides with a mandatory reason and expiry → evidence pack shows the override prominently.
- **W4 Control LLM access:** platform lead issues a virtual key for a use case with model allow-list and monthly budget → spend and denials visible per use case.
- **W5 Calibrate a judge:** reviewer rates a calibration set → system computes agreement with the judge → judge enabled for gating only if threshold met.
- **W6 Evidence pack:** reviewer downloads a pack for a release: use-case record, policy version, results, baseline, data card, approvals, overrides, incidents.
- **W7 Incident:** drift alert from P3 or a user report opens an incident linked to the use case; promotion of that use case is blocked until closed (configurable).

## 3. Epics, stories and acceptance criteria

### E1 Use-case register (M)
- **P2-E1-S1** As an AI product owner, I create and edit a use case.
  - AC1: Fields: name, slug (unique), purpose, users, owner, autonomy level (suggest / act with approval / act with review / autonomous), data categories (none, synthetic, business, personal, special category), model aliases, linked repos/paths, policy file path, status (proposed, in evaluation, approved, in production, suspended, retired).
  - AC2: AI Act fields (human-written): operator role (provider/deployer/both/unclear), intended purpose, risk notes, reasoning for risk level, transparency obligations considered, human oversight measures, last reviewed by/at. The UI shows guidance text and links; it never computes a classification.
  - AC3: Status transitions follow a state machine; `in production` requires at least one `pass` or `override` decision on the current artefact versions.
  - AC4: All changes audited with before/after.
- **P2-E1-S2** As a reviewer, I see the register as a table and export it as CSV/JSON. AC: filters by status, owner, autonomy, data category; export includes AI Act fields.
- **P2-E1-S3** As an owner, I attach documents (model card, data card, DPIA screening) as links or uploads. (S).

### E2 Artefact versions (M)
- **P2-E2-S1** The system records versions of prompts, model aliases (with resolved provider model at time of evaluation), datasets (hash), policies (hash), code commit, and app version for each evaluation and decision.
  - AC: Artefacts submitted by `aigate` in the results bundle; immutable once recorded; diff between two versions of a use case's artefact set.

### E3 Evaluation runs (M)
- **P2-E3-S1** As an engineer, I submit evaluation results produced by `evalkit` (offline) to the server. AC: schema-validated bundle (metrics, per-item results optional, baseline metrics, split, labels status share, config); rejected if labels status share is below policy requirement.
- **P2-E3-S2** As an engineer, I trigger a registered evaluation suite from the console for a use case (server runs it in a worker). (S) AC: same outputs as CLI; job progress.
- **P2-E3-S3** As an owner, I see evaluation history per use case with trends and deltas vs baseline and vs previous approved release. AC: chart per metric; labels for measured values; links to reports.

### E4 Policy-as-code gate (M)
- **P2-E4-S1** As an engineer, I run `aigate check` locally or in CI against a policy file and results, and get a clear decision. AC1: decision `pass` / `fail` / `advisory_fail`; per-rule table (metric, op, threshold, actual, severity, status); exit code 0/1; Markdown summary; JSON output.
  - AC2: Missing metric for a blocking rule = fail ("metric missing"), never silent pass.
  - AC3: Required evidence missing = fail.
  - AC4: Policy schema errors = exit 2 with message.
- **P2-E4-S2** As an engineer, I use the GitHub Action `aigate-action` with inputs `use-case`, `policy`, `results`, `server-url` (optional), `comment-pr` and get a PR comment. AC: works in an external sample repository; versioned releases (`v1`), README with examples.
- **P2-E4-S3** The server records every decision as an evidence record (schema in `docs/portfolio/02-shared-components.md`) and links it to commit and PR. AC: idempotent on (use case, commit, policy hash).
- **P2-E4-S4** As an approver, I override a failed decision. AC: reason (≥ 30 chars) and expiry date required; cannot override rules marked `override: never`; override recorded as a new evidence record referencing the original; PR comment updated.
- **P2-E4-S5** Policy modes: `enforcing`, `advisory` per policy and per rule (provisional thresholds start advisory). AC: mode shown in every report.

### E5 Gateway control (M)
- **P2-E5-S1** As a platform lead, I create, rotate and revoke virtual keys per use case through the console (LiteLLM admin API). AC: model allow-list, monthly budget (EUR), rate limit; key shown once; stored only as LiteLLM hash; audit event.
- **P2-E5-S2** As a platform lead, I see spend per use case, per model, per day, and remaining budget. AC: data pulled from LiteLLM spend logs on a schedule (every 15 min); labelled `measured`.
- **P2-E5-S3** As a platform lead, I see denied requests (no key, model not allowed, budget exceeded, rate limited) with timestamps and use case. AC: denial categories; counts; drill-down to a list.
- **P2-E5-S4** Alerts at 80% and 100% budget. AC: email via Grafana or app mailer; recorded as events.

### E6 LLM-as-judge with calibration (S → M for gating)
- **P2-E6-S1** As a reviewer, I rate items in a calibration set (pass/fail or 1–5 with rubric). AC: blind to judge output; at least two raters supported; inter-rater agreement shown.
- **P2-E6-S2** The system runs the judge on the same items and computes Cohen's κ (binary) or weighted κ (ordinal), position-bias rate (swap test) and verbosity correlation. AC: report saved as `calibration_report` evidence.
- **P2-E6-S3** Judge metrics can be used in policies only when the judge's calibration evidence is current (same judge prompt and model alias) and meets P2-R1. AC: otherwise judge rules are forced to advisory with a visible reason.

### E7 Evidence packs (M)
- **P2-E7-S1** As a reviewer, I download an evidence pack for any decision. AC: ZIP with `manifest.json` (hashes of every file), `report.html` (human-readable), use-case record snapshot, policy file, results bundle, baseline, calibration report if used, overrides, linked incidents, approver identities; generated in < 1 min; reproducible from stored records.
- **P2-E7-S2** Packs are retained per retention policy (default 3 years for decisions; configurable). (S).

### E8 Cost and value (S)
- **P2-E8-S1** As an owner, I define outcome events for a use case (e.g. `p1.mapping_approved`) that products send to `/events`. AC: authenticated with use-case-scoped token; idempotent event IDs.
- **P2-E8-S2** As an owner, I see cost per successful outcome = measured LLM cost ÷ outcome events, per month. AC: labelled `measured`; shown only when both inputs are measured.
- **P2-E8-S3** As an owner, I record value assumptions (e.g. minutes saved per outcome, hourly cost) and see an estimated value. AC: labelled `estimated`, assumptions visible, never summed with measured values; simulated values (from P3 backtests) labelled `simulated`.

### E9 Incidents (S)
- **P2-E9-S1** As anyone with builder role, I open an incident: use case, severity S1–S4, description, detected by, links. AC: status open → mitigated → closed with root cause and actions.
- **P2-E9-S2** Products can open incidents via API (e.g. P3 drift). AC: dedupe key; flag `incident_auto_open_on_drift`.
- **P2-E9-S3** Open S1/S2 incidents block promotion of the use case (gate rule `no_open_incidents`). AC: shown in gate output.

### E10 Retention and administration (S)
- **P2-E10-S1** Retention settings per record type; daily job deletes or anonymises expired data; deletion logged.
- **P2-E10-S2** Users, roles, tokens via `packages/auth`.
- **P2-E10-S3** Demo mode with seeded use cases (P1, P3, two fictional) and seeded decisions, including one blocked release and one override.

## 4. Edge cases
| Case | Behaviour |
|-----|-----------|
| Metric missing from results | Blocking rule fails with "metric missing" |
| Results from draft labels | Rejected if below `labels.min_approved_share` |
| Same commit evaluated twice | Second decision recorded as re-run; latest wins; both kept |
| Policy changed in the same PR as the prompt | Gate evaluates with the **base branch** policy and reports the new policy's result as advisory; policy changes need approver review (CODEOWNERS) |
| Gateway unreachable | Spend view shows last sync time and "stale"; gate unaffected (works offline) |
| Server unreachable in CI | `aigate check` still decides offline; recording retried; PR comment notes "not recorded" |
| Override expiry passes | Use case status flagged; next release requires a fresh pass or override |
| Judge model alias resolves to a new provider model | Calibration becomes stale; judge rules forced to advisory |
| Clock skew in events | Server timestamps authoritative; event time stored separately |
| Very large per-item results | Stored compressed; UI paginates; pack includes them |

## 5. Non-functional requirements
`aigate check` runs offline in < 5 s for 10k item results; console p95 < 300 ms; evidence pack < 1 min; WCAG 2.2 AA; immutable evidence (append-only table, hash chain per use case); OWASP ASVS L2.

## 6. Release scope
| Release | Contents |
|---------|----------|
| **Minimal (Phase 1)** | `aigate check` offline, policy schema, P1 policy, GitHub workflow, evidence JSON artefact (no server) |
| **MVP (Phase 2)** | E1, E2, E3-S1/S3, E4 (all), E5-S1..S3, E7-S1, E10-S2/S3, Action published |
| **Advanced (Phase 2 end / Phase 4)** | E3-S2, E5-S4, E6, E7-S2, E8, E9, E10-S1 |
| **Future** | OPA/Rego backend option, SSO (OIDC generic), multi-tenant, signed evidence with Sigstore, ISO 42001 control mapping view |

## 7. Out of scope
Automatic AI Act classification, legal sign-off, hosting models, replacing observability tools.
