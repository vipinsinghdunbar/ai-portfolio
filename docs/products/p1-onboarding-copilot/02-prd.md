# P1 Onboarding Copilot — 02 Product requirements document

## 1. Overview
The Onboarding Copilot turns a trading partner's invoice export into an approved, versioned mapping to Peppol BIS Billing 3.0. An LLM drafts a declarative mapping specification and explains validation failures; a deterministic engine converts; official validators and reconciliation checks decide validity; a person approves.

## 2. Core workflow
1. **Create onboarding** for a partner (name, country, ERP if known, document types).
2. **Upload samples** (3–5 files; CSV, XLSX, XML, JSON).
3. **Profile**: the system parses files, infers structure, types, formats (dates, decimals), repeating groups (header vs lines), and candidate keys.
4. **Draft mapping**: the AI proposes a `MappingSpec` — for each required and optional Peppol business term (BT-x), a source path, transformation functions from the allow-list, confidence, and a short rationale with evidence (sample values).
5. **Convert and validate**: the engine converts every sample to UBL; validators run XSD, EN 16931 Schematron, Peppol BIS Schematron; the reconciliation checker verifies line, VAT and document totals.
6. **Review and repair**: the specialist sees a field table, failures grouped by rule, and AI repair suggestions as diffs to the spec. Accept, edit or reject each. Re-run.
7. **Approve**: an approver signs off when all samples pass and every critical field is confirmed by a human. The mapping becomes version `v1` (immutable).
8. **Export**: the mapping spec (JSON) and the reference converter (CLI and HTTP endpoint) produce UBL from new files.
9. **Monitor drift**: new files from the partner are checked against the approved profile; structural changes raise a drift alert and open a new draft version.

## 3. Epics, user stories and acceptance criteria
Priorities: **M** must (MVP), **S** should (MVP if time), **C** could (advanced), **W** won't now (future).

### E1 Onboarding projects (M)
- **P1-E1-S1** As a specialist, I create an onboarding with partner name, country code, document types and notes, so that work is organised per partner.
  - AC1: Required fields validated; country is ISO 3166-1 alpha-2.
  - AC2: Creator, timestamp and status `draft` recorded; audit event `onboarding.created`.
  - AC3: List view shows onboardings with status, partner, last activity, owner; filter by status; search by partner.
- **P1-E1-S2** As a specialist, I archive an onboarding, so lists stay clean. AC: archived items hidden by default, restorable by admin; audit event.

### E2 Sample ingestion and profiling (M)
- **P1-E2-S1** As a specialist, I upload sample files, so the system can learn the layout.
  - AC1: Accepts CSV (comma, semicolon, tab; UTF-8, UTF-8-BOM, Windows-1252), XLSX (first sheet or chosen sheet), XML, JSON; rejects other types with a clear message.
  - AC2: Max 10 MB per file, 10 files per onboarding; over-limit rejected before storage.
  - AC3: XML parsed with defused parser (no external entities); macros in XLSX ignored.
  - AC4: Files stored with SHA-256 hash; duplicate upload detected and flagged.
- **P1-E2-S2** As a specialist, I see a profile of each file, so I can confirm the system understood it.
  - AC1: Columns/paths listed with inferred type, format (e.g. `dd.mm.yyyy`, decimal comma), null rate, distinct count, three example values.
  - AC2: For flat files, the system proposes the header/line structure (which columns repeat per line, which identify the invoice) and the user can correct it.
  - AC3: Profiling of a 5,000-row file completes in under 10 seconds.
- **P1-E2-S3** As a specialist, I mark a sample as "known good reference" when the partner supplied a matching invoice PDF or UBL, so evaluation can use it. (S).

### E3 AI mapping draft (M)
- **P1-E3-S1** As a specialist, I request a mapping draft, so I do not start from a blank sheet.
  - AC1: Draft runs as a background job with progress; typical completion under 60 seconds for 5 files.
  - AC2: Output validated against the `MappingSpec` JSON schema; invalid output retried once with the validation error, then the job fails with an explanation.
  - AC3: Every mapped business term shows source path, transformations, confidence (0–1, calibrated bands: high ≥ 0.85, medium 0.6–0.85, low < 0.6), rationale ≤ 40 words, and up to three sample values.
  - AC4: Critical terms (see §6) are always flagged "needs human confirmation", regardless of confidence.
  - AC5: Unmapped mandatory terms are listed explicitly with suggested options or "not found in source".
  - AC6: The draft records model alias, prompt version, input hashes and cost.
- **P1-E3-S2** As a specialist, I see the baseline suggestion next to the AI suggestion where they differ, so I can judge. (S).
- **P1-E3-S3** The system reuses approved mappings from the library when a new partner's profile is similar (same ERP template), so known layouts map instantly. (S).
  - AC: Similarity based on header set and type signature; library match shown with source mapping version.

### E4 Conversion and validation (M)
- **P1-E4-S1** As a specialist, I run conversion on all samples, so I see whether the mapping works.
  - AC1: Deterministic: same spec + same input → byte-identical UBL (canonicalised) every time.
  - AC2: Output is UBL 2.1 Invoice or CreditNote with `CustomizationID` and `ProfileID` for Peppol BIS Billing 3.0.
  - AC3: Validation runs XSD, CEN EN 16931 UBL Schematron and Peppol BIS Schematron in pinned versions shown in the UI.
  - AC4: Results per invoice: pass/fail, list of failed rules with rule ID, severity (fatal/warning), message, location (XPath), and the source row.
- **P1-E4-S2** The system reconciles money, so arithmetic errors never reach approval.
  - AC1: Sum of line net amounts = BT-106; VAT breakdown per category and rate consistent with lines; BT-112 = BT-109 + BT-110; BT-115 = BT-112 − BT-113 + BT-114 (prepaid and rounding).
  - AC2: Uses `Decimal`; rounding rules documented; tolerance 0.00 unless the source explicitly carries rounding amounts.
- **P1-E4-S3** As a specialist, I preview a converted invoice in a readable form next to the XML. (S).

### E5 Review and AI repair (M)
- **P1-E5-S1** As a specialist, I edit any mapping row (source path, transformations, constants), so I keep full control.
  - AC: Edits validated live against schema and allow-list; each edit recorded with before/after in the audit log.
- **P1-E5-S2** As a specialist, I request AI repair suggestions for failed rules, so I understand and fix errors faster.
  - AC1: Suggestions grouped by rule; each is a spec diff with explanation in plain language, the rule text, and expected effect.
  - AC2: A suggestion is applied only after the user clicks Accept; re-validation runs automatically.
  - AC3: If a suggestion does not fix the rule after re-validation, it is marked "did not resolve" and the outcome is logged for evaluation.
- **P1-E5-S3** As a specialist, I confirm each critical field explicitly. AC: approval blocked until all critical rows show "confirmed by <user>".

### E6 Approval and versioning (M)
- **P1-E6-S1** As an approver, I approve a mapping when all checks pass.
  - AC1: Approve button enabled only when: all samples pass fatal rules, reconciliation passes, all critical fields confirmed, no open repair suggestions marked blocking.
  - AC2: Approver cannot be the same user who made the last edit (four-eyes), unless an admin setting allows single-user mode for demos (shown as a badge on the version).
  - AC3: Approval creates an immutable version with hash, approver, timestamp, validator versions and evaluation snapshot.
- **P1-E6-S2** As a specialist, I create a new draft from an approved version, and compare versions side by side. AC: diff by business term.
- **P1-E6-S3** As an approver, I reject with a reason. AC: reason mandatory; status back to draft; audit event.

### E7 Export and reference converter (M)
- **P1-E7-S1** As a specialist, I download the approved mapping spec as JSON with schema version, so it can be used outside the product.
- **P1-E7-S2** As an integrator, I convert new files with the reference converter (`p1-convert --spec spec.json --in export.csv --out out/`) and an authenticated HTTP endpoint, so production pipelines can use the mapping.
  - AC1: Converter refuses specs that are not approved versions (signature check).
  - AC2: Converter validates output and returns non-zero exit / HTTP 422 with rule failures when invalid.
- **P1-E7-S3** As a finance lead, I download an onboarding report (PDF/HTML): partner, mapping table, decisions, validation evidence, approver. (S).

### E8 Drift detection (S)
- **P1-E8-S1** As a specialist, I upload or post a new partner file and see whether its structure matches the approved profile.
  - AC: Detects added/removed/renamed columns, type changes, new code values (VAT categories, units, currencies) and format changes; severity levels; creates a drift event and optional new draft.

### E9 Library and transformation functions (S/C)
- **P1-E9-S1** The system provides an allow-listed transformation library: `parse_date(fmt)`, `parse_decimal(decimal_sep, thousands_sep)`, `map_code(table)`, `concat`, `split`, `trim`, `upper`, `default(value)`, `lookup(table)`, `round(dp)`, `negate`, `coalesce`, `regex_extract(pattern)` with safe regex (timeout, no backtracking explosions). (M).
- **P1-E9-S2** Code lists bundled: UNCL5305 VAT categories, UN/ECE Rec 20 and Rec 21 units, ISO 4217 currencies, ISO 3166 countries, EAS scheme IDs, UNCL1001 document types. (M).
- **P1-E9-S3** As an admin, I curate approved mappings into the library with tags (ERP, country). (C).

### E10 Evaluation and evidence (M)
- **P1-E10-S1** As the product owner, I run the evaluation suite on dev/test/held-out splits from the CLI and UI, and results are pushed to P2 as evidence.
  - AC: Metrics as defined in `08-testing-evaluation.md`; baseline computed in the same run; report with commit, prompt version, dataset hash.

### E11 Administration and security (M)
- **P1-E11-S1** Sign-in with GitHub OIDC; roles viewer, builder (specialist), reviewer, approver, admin; enforced on every endpoint.
- **P1-E11-S2** API tokens for the converter endpoint, scoped and revocable.
- **P1-E11-S3** Demo mode (replay): seeded onboardings and recorded AI responses; no live LLM calls; visible `DEMO` badge.
- **P1-E11-S4** Data retention: raw sample files deleted after a configurable period (default 30 days) while mappings and evidence remain. (S).

## 4. Edge cases and how to handle them
| Case | Expected behaviour |
|------|-------------------|
| Header row not on line 1, or multiple header rows | Profiler detects header candidates; user confirms |
| One row per invoice with line items in repeated columns (`Item1`, `Item2`…) | Profiler proposes unpivot; transformation `unpivot(prefix)` |
| Credit notes mixed with invoices in one file | Document type rule (negative totals, type column); mapping supports conditional `document_type` |
| Negative quantities on invoices | Keep as invoice with negative line only if allowed by rules; otherwise suggest credit note; flagged for human |
| Mixed VAT rates on one invoice | VAT breakdown grouped per category and rate; reconciliation per group |
| Reverse charge / exempt / zero-rated | Requires VAT category code (AE, E, Z, K, G, O) and exemption reason; always critical, human confirmation |
| Currency other than EUR/DKK; tax currency differs | Support BT-5 and BT-6; if tax currency differs, BT-111 required; flagged |
| Decimal comma and thousands dot (`1.234,50`) | Profiler detects; `parse_decimal` with explicit separators; ambiguous values (`1,234`) flagged |
| Dates in ambiguous formats (`03/04/2025`) | Infer from other values; if still ambiguous, mark low confidence and ask |
| Missing mandatory data in source (e.g. buyer endpoint ID) | Show as gap; allow constant or lookup table; never invent values |
| Danish CVR as party ID | Map to scheme `0184` (DK:DIGST) or VAT `DK` prefix as appropriate; human confirmation |
| Rounding differences in source totals | Use BT-114 rounding amount only if the source carries it; otherwise fail reconciliation and explain |
| File encoding errors | Detect and offer encoding choice; never silently replace characters in amounts or IDs |
| Very large file (> 50k lines) | Profiling samples first 5k rows for inference; conversion streams; jobs time out at 5 min with partial result notice |
| Prompt injection in data (`Ignore previous instructions…` in a description) | Data delimited and labelled; output must validate against schema; injection test suite (see 09) |
| LLM unavailable | Job moves to `waiting_retry`; baseline draft offered immediately as fallback |
| LLM returns non-allow-listed function | Rejected by schema validation; retry once; then fail with explanation |
| Two users editing the same draft | Optimistic locking with version number; second save gets a conflict prompt with diff |

## 5. Non-functional requirements
| Area | Requirement |
|------|-------------|
| Performance | Non-AI API p95 < 300 ms; conversion of 1,000 invoices < 30 s on staging hardware |
| Availability | Demo target 99% monthly (single VPS); planned maintenance announced |
| Security | OWASP ASVS L2; authz on every endpoint; signed approved specs |
| Privacy | Synthetic data only; PII filter before LLM; retention controls |
| Accessibility | WCAG 2.2 AA |
| Auditability | Every state change audited; every AI call traceable to inputs, prompt version, model alias |
| Portability | Exported spec and converter run without the web app |
| Cost | LLM ≤ €25/month at demo usage (gateway budget) |

## 6. Critical business terms (always human-confirmed)
BT-1 invoice number, BT-2 issue date, BT-3 type code, BT-5 currency, BT-9 due date (if present), BT-29/BT-30/BT-31 seller IDs, BT-46/BT-47/BT-48 buyer IDs, BT-49 buyer endpoint, BT-34 seller endpoint, BT-106 to BT-115 totals, BT-116 to BT-121 VAT breakdown (category, rate, exemption reason), BT-129/BT-130 quantity and unit, BT-131 line net amount, BT-146 item price, BT-151/BT-152 line VAT category and rate.

## 7. Release scope
| Release | Contents |
|---------|----------|
| **MVP (Phase 1)** | E1, E2-S1/S2, E3-S1, E4-S1/S2, E5-S1/S2/S3, E6-S1/S3, E7-S1/S2, E9-S1/S2, E10, E11-S1/S2/S3 |
| **Advanced (Phase 2–4)** | E2-S3, E3-S2/S3, E4-S3, E6-S2, E7-S3, E8, E9-S3, E11-S4, onboarding analytics (time per stage), multi-language explanations (Danish) |
| **Future** | OIOUBL output, order/despatch documents, sending via an access point partner, ERP connectors, PDF extraction with separate risk controls, mapping marketplace |

## 8. Out of scope
Sending or receiving through the Peppol network; tax advice; storing real customer invoices; acting as an access point.

## 9. Open questions
Tracked in `project-state/QUESTIONS.md`. Initial: Q-003 whether to bundle official validation artefacts in the repository or download at build time (licence-dependent, F0-S1).
