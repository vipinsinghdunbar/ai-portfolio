# Progress

**Phase:** 0 — Foundation (all buildable items merged; F0-10 staging blocked on Q-001) · P1 M1 in progress
**Active product:** P1 Onboarding Copilot
**Last updated:** 2026-12-17

**Mode:** plug-and-play first, data later (D-0012, `docs/portfolio/04-plug-and-play.md`).

## Phase 0 plan (kickoff, 2026-12-11)

| Order | Item | Depends | Risk / note |
|-------|------|---------|-------------|
| 1 | F0-1 Monorepo skeleton | — | Done: see below |
| 2 | F0-S3 Spike: C-MAPSS data and licence | F0-1 | Licence is a legal question → result goes to Vipin if unclear (A-0003) |
| 3 | F0-S1 Spike: Peppol BIS 3.0 validation in Python | F0-1 | R-03: Schematron may need a Java sidecar (A-0001) |
| 4 | F0-S2 Spike: LiteLLM + Langfuse on Compose | F0-1 | Needs a provider key for the live part (Q-002); keyless refusal and budgets testable with a stub |
| 5 | F0-2 packages/core | F0-1 | — |
| 6 | F0-4 packages/audit | F0-2 | Needs Postgres in CI (service container exists) |
| 7 | F0-3 packages/auth | F0-2 | GitHub OAuth app needed for live login (Vipin) |
| 8 | F0-7 packages/evalkit | F0-2 | — |
| 9 | F0-5 packages/llm | F0-2, F0-S2 | — |
| 10 | F0-6 packages/evidence + `aigate check` | F0-7 | — |
| 11 | F0-8 web/ui design system | F0-1 | — |
| 12 | F0-9 Infra + CI hardening | F0-2 | Dockerfiles, Trivy, non-root images |
| 13 | F0-10 Staging server | F0-9, Q-001 | Blocked on Q-001 (hosting + domain) |
| — | F0-D1 Discovery interviews (Vipin) | — | Data stage (D-0012); human-only |

## Now
| Item | Status | Evidence |
|------|--------|----------|
| F0-1 Monorepo skeleton | done (merged #1) | `make lint` and `make test` pass locally (9 Python + 1 web test); `pip-audit` clean; pre-commit passes on all files |
| F0-S1 Peppol validation spike | done (Schematron; XSD confirmed in P1-6) | `spikes/f0-s1-peppol-validation/` — 369/369 unit expectations, 10/10 examples; D-0006 |
| F0-S3 C-MAPSS spike | partly done | Licence not stated → Q-003; download blocked in build env, to run locally or in CI |
| F0-5 packages/llm | done (merged #3) | 21 tests, 100% coverage: schema repair retries, replay determinism, refusals not retried, backoff, circuit breaker, live mode fails closed without a key |
| F0-6 packages/evidence + aigate | done (merged #4) | `aigate check`, `policy lint`, `eval`; policies marked provisional |
| F0-2 packages/core | done (merged #2) | 32 tests, 100% coverage; problem+json contract tests (404/409/403/429/422/500) |
| F0-4 packages/audit | done (merged #2) | Postgres integration tests: app role UPDATE/DELETE/TRUNCATE denied, owner blocked by trigger, audit row rolls back with the change |
| F0-7 packages/evalkit | done (merged #2) | Draft labels excluded from headline (test); held-out guarded and logged; bundle 1.0 + report with sample-data notice; LLM-judge runner deferred to after F0-5 |
| F0-3 packages/auth | done (merged #5) | 61 tests incl. every role boundary (25 pairs), token wrong/malformed/revoked, scope denial, bad bearer never falls back, replay-mode guard, GitHub allow-list refusal (faked client), Postgres stores; live GitHub login needs an OAuth app (Vipin) |
| F0-8 web/ui design system | done (merged #6) | 12 components, 66 Vitest tests; axe in jsdom on all 12 stories and in Chromium on the gallery (light + dark, incl. colour contrast): zero serious/critical; token contrast tests found the warning colour below AA (D-0013). DiffViewer, JSONViewer, FileDropzone, Toasts, Stepper, charts come with the first screen that needs them |
| F0-9 Infra + CI hardening | done (merged #7, CI is the evidence) | App Dockerfiles (multi-stage uv, uid 10001, read-only root, cap-drop ALL, image health check); CI `images` job builds each app, asserts non-root, waits for healthy, Trivy blocks fixable criticals; CI `infra` job checks every third-party image is tag@digest pinned and Compose renders; Langfuse v3 stack in `infra/compose.base.yml`; all GitHub Actions pinned to commit SHAs; Trivy action moved off tags compromised in GHSA-69fq-xp46-6x23 (D-0014) |
| evalkit LLM judge | done (merged #8) | Cohen and weighted kappa, position-bias rate, bootstrap CI; LLMJudge via packages/llm; 25 tests. Judge agreement on real data: TBD (not yet measured) |
| P1-D1 BT catalogue + code lists | done (merged #9) | 163 business terms (162 from the BIS binding, plus BT-150 marked as a supplement) with cardinality, effective mandatory flag, level, UBL XPaths, rules, code lists and critical flag (A-0101); 17 versioned code lists with source URL and date; generated from the pinned BIS commit and checked for reproducibility in CI; 16 tests |
| P1-D2 Synthetic partner generator | done (merged #10) | 22 layout templates (CSV with 4 delimiters and 4 encodings, XLSX, XML, JSON; flat, header/line records, wide, nested; decimal comma and dot, 6 date formats; VAT as category, rate or partner code; credit notes as negative amounts or a type column; reverse charge), Danish/English headers styled after common ERP exports; every file marked SYNTHETIC; seedable; draft gold mappings proven correct by a round-trip test that reads each layout with only its gold mapping; Danish VAT IDs fail the CVR check so none is real |
| P1-B1 Baseline mapper | done (merged #11) | §6.2 implemented: 0.5 name (rapidfuzz token-set vs term name + Danish/English synonyms written from general vocabulary) + 0.3 type + 0.2 value pattern (code lists, VAT ID, rate); Hungarian assignment per level, threshold 0.5; top-3 candidates per term for the AI context; unit tests per component plus a functional check on two synthetic layouts. Accuracy not measured yet (P1-E1) |
| P1-D4 Dataset splits | done (merged #12) | Split by layout template (13 dev, 5 test, 4 held-out), never by file; test and held-out each hold unseen formats and families; held-out written under git-ignored `data/heldout/p1/` and readable only with an explicit, logged purpose (evalkit); DVC deferred to the data stage (A-0103) |
| P1-E1 P1 evaluation runner | done (merged #12) | `python -m onboarding.eval`: field-mapping accuracy (column plus transform equivalence on sample values), critical-field accuracy, unmapped-mandatory recall, hallucinated-mapping rate; per-layout table, mean and bootstrap CI over layouts, five worst items; an oracle mapper scores 1.0 (plumbing test). File reader (CSV sniffing, encodings, preamble, XLSX, XML, JSON, wide-layout unpivot) is the first slice of P1-3. Runs end to end on synthetic dev data; no metric recorded (draft labels, D-0012). Not yet registered as an `aigate` evaluator |
| P1-D3 Gold-label review | done (merged #13) | API `/api/v1/eval/labels` (reviewer reads, approver decides; tokens need `labels:decide`), append-only decisions pinned to the gold hash + audit event, `python -m onboarding.labels apply`; first Alembic migration; web/onboarding review screens. 16 Postgres tests + 10 Vitest tests; Chromium axe (incl. contrast) clean on list, review and dialog. No gold label approved yet (Vipin) |
| P1-1 Onboarding CRUD | done (merged #14) | `/api/v1/onboardings` list (status filter, partner search, cursor paging, archived hidden), create (ISO 3166 country, doc types, owner, draft), detail, PATCH with If-Match row_version, archive (builder) / restore (admin, back to previous status); audit on every change; Alembic 0002. 13 Postgres tests incl. role and scope boundaries |
| P1-2 Upload + storage | done (merged #15) | Content-sniffed types (CSV comma/semicolon/tab/pipe, UTF-8/BOM/cp1252; XLSX; XML; JSON) with matching extension; 10 MB/file and 10 files/onboarding refused before storage; defusedxml refuses DTD/entities (XXE, billion laughs); XLSX zip-bomb guard (100 MB unpacked, ratio 100); macros never loaded; SHA-256 duplicate → 409; content-addressed storage, soft delete, audit. 45 unit/security + 4 API tests; Caddy caps request bodies at 11 MB |
| P1-3 Profiler | done (merged #16) | §6.1: type, date pattern / number separators, null rate, distinct count, 3 examples; structure flat/records/wide/nested with invoice key, record-type column and per-column level + confidence (ambiguous columns 0.5 = ask the user); computed at upload, `GET /files/{id}/profile`, `PATCH .../profile/structure` (If-Match, audited). Sample data: 13/13 dev layouts correct, 5,116 rows in 0.4 s (METRICS) |
| P1-4 MappingSpec + transforms | done (merged #17) | Pydantic models with `fn`-discriminated transforms (13 allow-listed functions from PRD E9-S1), catalogue and level checks, source xor constant, ≤ 40-word rationale; JSON Schema `domain/spec.schema.json` (test keeps it current); regex guard = static checks (≤ 200 chars, no back-references or nested quantifiers) + 50 ms runtime timeout (`regex` module); `domain/money.py` ROUND_HALF_UP. 47 tests incl. Hypothesis round-trips for parse_decimal/parse_date |
| P1-5 Conversion engine | done (merged #18) | `engine/source.py` groups rows per invoice (rows_per_line by invoice key, record types, repeated columns, nested JSON/XML) with row refs; `engine/convert.py` evaluates header/line terms, derives only what `spec.derived` lists (A-0106), builds UBL Invoice or CreditNote with lxml in the BIS element order (`data/ubl_layout.json`, generated from the pinned BIS syntax for both document types), currencyID on amounts, schemeID on endpoints, issues per term with source row; `engine/canonical.py` C14N 2.0 SHA-256. 31 tests: 100 runs identical hashes, same hashes under two PYTHONHASHSEEDs, all 18 dev+test layouts convert to UBL matching the canonical invoices (sample data, not a performance claim) |
| P1-6 Validators | done (merged #19) | `onboarding.validation`: UBL 2.1 XSD (lxml) + EN 16931 and Peppol BIS Schematron (SchXslt-compiled, saxonche) in one `Validator.validate(xml)` with findings per layer (rule id, severity, message, location) and the pinned versions; artefacts pinned in `validation/artefacts/VERSION.json`, fetched and compiled by `python -m onboarding.validation.fetch` (SHA-256 checked) in CI and in the image build. 369/369 official Peppol unit-test expectations, 10/10 official examples, converted synthetic invoices clean except data the layouts lack |
| P1-7 Reconciliation | done (merged #20) | `validation/reconcile.py`: Decimal checks with tolerance 0.00 (line net = qty x price / base qty + line charges - allowances; BT-106; BT-109 with document allowances/charges; VAT breakdown groups, taxable amounts and rounded VAT per group; BT-110; BT-112; BT-115 with prepaid and rounding). Findings state expected vs actual; runs as the `reconcile` layer of `Validator` and standalone. Hypothesis: 60 balanced generated cases pass, 120 single-amount perturbations fail with the right rule; all 10 official BIS examples reconcile |
| P1-8 Conversion jobs + results API | done | Alembic 0005 (`mapping`, `conversion_run`, `converted_invoice`, `validation_issue`) and 0006 (procrastinate 3.12.0 queue); minimal mapping drafts (`POST/GET /onboardings/{id}/mappings`, `GET/PATCH /mappings/{id}` with If-Match, audited; A-0108); `POST /mappings/{id}:convert` → 202, `GET /jobs/{id}`, `GET /conversion-runs/{id}`, `GET /converted-invoices/{id}?format=json|xml`; job states queued → running → succeeded / partial / failed, with unreadable files, invalid invoices, fatal counts per layer and top rules in the summary; issues carry the source row. Worker `onboarding-worker` runs by default in Compose. 8 integration tests incl. a real Postgres queue + worker run |
| P1-9 Context builder + PII filter | done | `ai/pii.py`: e-mails, phones, IBANs (ISO 13616 mod-97) and personal names (given-name lists + person-column headers, skipping company legal forms and invoice words) become placeholders; `ai/context.py`: about 70 catalogue terms, redacted profiles (≤5 examples per column) and baseline top-3 candidates, untrusted parts in one escaped `<data>` block with a data-is-not-instructions notice; budget 12,000 estimated tokens, trimmed by fewer examples, then optional terms, else `ContextTooLargeError` (A-0109). 48-case synthetic PII set, 25 context tests |
| P1-10 Draft agent | done | Core (PR 23): versioned prompt `apps/onboarding/prompts/draft_mapping.md` (`p1.draft_mapping@1.0.0`), `ai/draft.py` (model picks term/column/transforms with confidence and rationale; source block, derivations and unmapped list deterministic; no constants from the model; one retry, then baseline fallback with the reason), `draft_provider` (replay by default, live mode records responses), A-0110. Job + API: Alembic 0007 `draft_run`; `POST /onboardings/{id}/mappings:draft` → 202, `GET /jobs/{id}` (conversion or draft, with stage), `GET /draft-runs/{id}`; the draft is stored as a `draft` mapping with model, prompt version, input hashes, tokens, cost, critical terms needing confirmation; worker queue `drafts`. 39 unit + 5 integration tests with scripted answers |
| P1-16 UI: list, new, samples (S1–S3) | done (pending merge) | `web/onboarding`: hash routes `#/onboardings` and `#/onboardings/{id}` (gold labels stay at `#/labels`); S1 table with status filter, partner search, archive with confirmation, empty/8-row loading/error-with-request-id states, sign-in on 401/403, write actions hidden from viewers; S2 dialog (`FormDialog` added to `@portfolio/ui`) with ISO country check, document types, ERP suggestions, notes; S3 dropzone with inline rejections and XHR upload progress, files table, profile panel (columns, formats, examples, level correction), structure banner with Correct / Looks right (PATCH with If-Match), Draft mapping button enabled once every file's structure is confirmed, job polling with stage and an honest fallback message. A-0111. 16 new component tests (axe), Playwright run in CI (14 steps, light + dark, axe 0 serious) |
| Shareable demo (D-0015) | done (merged #26; own-data panels and reviews pending merge) | `showcase/site` static page: overview + P1 (real pipeline snapshot on 4 synthetic dev layouts, validator verdicts, tamper check), P2 (real p1-mapping policy, 6 scenarios, JS gate matches Python on all 6 via `check_p2_parity.mjs`), P3 prototype (simulated fleet, greedy plan, labelled); GitHub Pages workflow; README with screenshots. Checked at 1280 and 400 px, light and dark, no console errors |
| Sample data runs for P2 and P3 (D-0016) | done (pending merge) | `showcase/site/p3-model.js`: synthetic engines, ridge baseline, boosted trees, split-conformal intervals, PSI drift, plan verifier, all in the browser. P3 page: one-click train → score on answer key → plan → approve. P2 page: three sample release candidates scored and gated with the real `p3-rul` policy (pass / pass with warnings / fail). `check_release_parity.py` 6/6 identical to the Python gate, now run in CI with `check_p2_parity.mjs`. Playwright: both flows and both tours, 0 console errors |
| Portfolio v4 design + blog | done (pending merge, stacked on PR 31) | One-line hero with animated gate run, marquee, problem/what-you-get product rows, inline try-its (real baseline mapper, real p1-mapping policy), animated flow diagram, code samples, Blog (`#blog`, 3 seed posts in `showcase/site/blog/posts.js`). axe 0 violations on 7 routes, light/dark, reduced motion on/off |
| Portfolio v6: stories, sideways products, training steps | done (pending merge, new PR) | Home products scroll sideways on desktop (vertical on mobile and with reduced motion), section rail; each product page opens with a 4-scene animated story (problem, cost, what it does, result); one travelling dot in flows (arrows on Release Gate); typed code; P1 sample-file cards; P3 training shown step by step plus chart and number explainers; Network Desk Try opens the tool; blog art; hidden Certifications band. axe 0 violations on 5 routes light/dark; parity 6/6 both |
| F0-S2 LiteLLM + Langfuse spike | done | `spikes/f0-s2-gateway/`, CI run 48810315308: keyless 401, allow-list 403, budget 422, traces visible with Langfuse v3 only; D-0007, Q-004 |

## Next
1. P1-11 draft evaluation on dev (needs a provider key for real model runs; the harness can be built and run on the baseline and replay first).
2. P1-12 confidence calibration (after P1-11 data exists).
3. F0-10 staging once Q-001 (hosting + domain) is answered.

## Phase exit criteria status
| Criterion | Status | Evidence |
|-----------|--------|----------|
| CI green | done | main green after PRs 3 to 11 (python, web, infra, images, gate jobs) |
| Staging reachable over HTTPS | blocked | Q-001 |
| LLM calls only via gateway | done | Gateway controls proven in F0-S2; `packages/llm` merged (#3) |
| ≥ 5 interviews logged | moved to data stage (D-0012) | F0-D1 (Vipin), needed before public claims |

## Blockers
- F0-10 waits on Q-001 (hosting provider and domain).
- F0-S3 download needs a host the build environment cannot reach (data.nasa.gov). The UBL XSD now comes from Maven Central (A-0107).

## Debt
- The demo's P1 snapshot and baseline data are generated files: regenerate with `showcase/tools` scripts when the pipeline, catalogue or synonyms change (parity checks catch drift only when run).
- Web UI strings are inline English; the UX spec asks for i18n keys (`react-i18next`) from day one. Not set up yet (P1-16 and the gold-label screens); add before P1-17 grows the string count.
- Playwright tests use a fake API in the browser; a full-stack browser run against the real API and Postgres is not in CI yet.
- Draft answer schema has optional fields (pydantic defaults); OpenAI-style `strict: true` JSON schema needs every property required. Untested until a provider key exists; the gateway may need `strict: false` or a stricter schema for P1-10 live runs.
- No recorded LLM responses exist yet (no provider key), so replay mode always falls back to the baseline for drafts.
- Without Caddy (local `uvicorn`), multipart request bodies are not size-capped before parsing; the API still refuses files over 10 MB. Add an ASGI body-size limit if the API is ever exposed without the proxy.
- `deploy.yml` is switched off until F0-10 (D-0005).
- `starlette.testclient` warns that `httpx` is deprecated in favour of `httpx2`; switch when FastAPI's TestClient does.
- web/ui: DiffViewer, JSONViewer, FileDropzone, Toasts, Stepper and chart wrappers not built yet; DataTable has no filtering, column visibility or row selection yet. Build with the first screen that needs them (P1-16..18).
- `infra/compose.base.yml` still uses `langfuse/langfuse:2` and moving image tags; move to Langfuse v3 and pinned digests in F0-9 (D-0007).
- Gate and planner workers (`--profile workers`) and the web front end (`--profile web`) are off in Compose until those apps define jobs and the first screen exists; `web/Dockerfile` does not exist yet (P1-16). The onboarding worker runs by default since P1-8.
- The full stack has not been started with `make up` yet (no Docker in the build environment); first full run is part of F0-10 or a CI smoke job.
- Converter: document-level allowances and charges (BG-20/21), prepaid amount input and invoice period are not modelled yet, so BT-109 derives as the line sum. A credit note's due date (BT-9) is dropped with a warning unless BT-81 payment means is mapped, because BIS puts it under `cac:PaymentMeans`.
- Synthetic layouts carry no buyer electronic address (BT-49), so converted samples fail PEPPOL-EN16931-R010/R219 until a layout or the onboarding form supplies it; layouts without buyer or order reference also fail R003. Decide in P1-16 whether the onboarding form collects these.
- Procrastinate's schema is created from the pinned package in Alembic 0006; on a procrastinate upgrade, add a migration with its versioned migration scripts.
- Conversion runs process files sequentially in one job; no progress percentage yet (the UI shows queued/running). Add progress if runs get long (P1-18).

