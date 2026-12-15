# Assumptions register

## A-0001 · P1 · Peppol BIS Billing 3.0 validation artefacts can run from Python (saxonche + lxml)
Status: confirmed for Schematron (2026-12-11); XSD part open
Evidence: F0-S1 spike, `spikes/f0-s1-peppol-validation/README.md`: 369/369 official Peppol unit-test expectations matched, 10/10 examples clean, CEN firings identical to the official CEN XSLT. UBL XSD not yet run (OASIS host unreachable from the build environment).
Impact if wrong: need a Java sidecar for Schematron; +1 container, +1–2 days.
Check by: F0-S1.

## A-0002 · P1 · Mid-size companies and service providers spend days per new e-invoicing connection on mapping and validation
Status: open
Evidence: none yet; to be checked in five practitioner conversations (P1 discovery gate).
Impact if wrong: reposition P1 toward logistics or order formats (fallback in critical review P1.7).
Check by: end of Phase 1 week 6.

## A-0003 · P3 · NASA C-MAPSS licence permits public demo use with attribution
Status: open (escalated as Q-003)
Evidence: catalogue lists the dataset as public but states no licence; see `spikes/f0-s3-cmapss/README.md`.
Impact if wrong: switch to another public run-to-failure dataset.
Check by: F0-S3.

## A-0004 · All · Monthly running cost stays within €35–90
Status: open
Evidence: none yet; measure from month 2.
Impact if wrong: scale down staging, use cheaper models, or replay-only demos.
Check by: end of Phase 1.

## A-0101 · P1 · Which business terms are "critical"
Status: open
Statement: critical = every Amount, Unit Price Amount and Date term, plus currencies (BT-5, BT-6), VAT category and rate (BT-95/96, BT-102/103, BT-118/119, BT-151/152), and seller/buyer identifiers (BT-29..32, BT-34, BT-46..49). This follows the product strategy's "amounts, VAT category/rate, dates, currency, party IDs" (52 of 163 terms).
Evidence: product strategy metric definition; not yet reviewed by a practitioner.
Impact if wrong: too many terms make confirmation tedious; too few let wrong values through approval.
Check by: discovery interviews (F0-D1) or Vipin's review before P1 M4.

## A-0102 · P1 · BIS-derived catalogue and code lists may be committed with attribution
Status: open
Statement: the OpenPEPPOL BIS 3.0 repository has no licence file. We commit only factual identifiers, short names, cardinalities and XPaths derived from it, with source URL and commit, and fetch the full artefacts at build time.
Evidence: none; reuse terms not yet confirmed.
Impact if wrong: replace committed files with a build-time download.
Check by: before the public release (Phase 4).

## A-0103 · P1 · Synthetic datasets are versioned by seed and hash, not DVC, until real data arrives
Status: open
Statement: P1-D4 asks for DVC. Synthetic evaluation sets regenerate byte-for-byte from the generator version and seed, and each file's SHA-256 is recorded, so DVC adds nothing yet. DVC (with a remote) comes in the data stage (D-0012), when real or human-approved data must be stored.
Evidence: seedability tests in `apps/onboarding/tests/test_synthetic.py`.
Impact if wrong: add DVC tracking for `data/eval/` and `data/heldout/`.
Check by: start of the P1 data stage.

## A-0104 · P1 · Gold labels are approved per layout template and pinned to a hash
Status: open
Statement: P1-D3 asks for review of each gold mapping. All files of one synthetic layout share one gold mapping, so a decision is made per template and stores the SHA-256 of the mapping that was shown. Dataset items count as approved only while that hash still matches; any template change resets them to draft. Until a GitHub OAuth app exists, the review screen also accepts an API token with the approver role and the `labels:decide` scope.
Evidence: `apps/onboarding/tests/test_labels.py` (stale detection, apply, roles and scopes).
Impact if wrong: per-file review would need per-item decisions in the same table.
Check by: start of the P1 data stage, when real partner files arrive.

## A-0105 · P1 · A duplicate upload is refused with 409 naming the existing file
Status: open
Statement: PRD E2-S1 AC4 says a duplicate upload is "detected and flagged". Within one onboarding, a file whose SHA-256 matches an active file is refused with a 409 that names the existing file, so it never counts against the 10-file limit. The same bytes in another onboarding are allowed and share one stored copy.
Evidence: `apps/onboarding/tests/test_files.py::test_duplicate_is_flagged_and_not_stored_twice`.
Impact if wrong: store duplicates with a `duplicate_of` flag instead.
Check by: first usability session (data stage).

## A-0106 · P1 · Derived values are listed in the spec, one allow-listed rule per term
Status: open
Statement: the technical design says totals are derived "only where the spec says derive". The spec gets a `derived` list with nine fixed rules (sum_lines for BT-106/109, vat_breakdown for BG-23 with optional VATEX codes, sum_vat_breakdown for BT-110, net_plus_vat for BT-112, payable for BT-115, line_sequence for BT-126, quantity_times_price for BT-131, vat_category_from_rate for BT-151, vat_rate_from_category for BT-152). A derived term may not also be mapped or constant. Exports that write credit notes with negative amounts say so with `source.credit_note_sign: negative`; the converter then negates mapped amounts and quantities of credit notes. Text left in a numeric term is parsed with the source's declared separators; nothing else is converted implicitly.
Evidence: `apps/onboarding/tests/test_convert.py`.
Impact if wrong: add rules or move derivations into the transform list.
Check by: P1-10 draft agent evaluation (can the model fill `derived` reliably?).

## A-0107 · P1 · UBL 2.1 XSD from the ph-ubl packaging on Maven Central
Status: open
Statement: docs.oasis-open.org is not reachable from the build environment. The UBL 2.1 schemas are taken from ph-ubl21 10.3.0 and the CCTS, XML-DSig and XAdES schemas from ph-xsds 4.1.2 (Maven Central, SHA-256 pinned). Those packaged files import three namespaces without a schemaLocation, so generated driver schemas import them first; no third-party file is edited. The official BIS examples validate against them.
Evidence: `apps/onboarding/tests/test_validation.py::test_official_examples_pass`, `test_broken_examples_fail`.
Impact if wrong: swap the archives in `validation/artefacts/VERSION.json` for the OASIS distribution.
Check by: first run with access to docs.oasis-open.org (compare file hashes with the OASIS UBL 2.1 zip).

## A-0108 · P1 · Minimal mapping drafts arrive with conversion jobs; job ids are run ids
Status: open
Statement: P1-8 needs a mapping to convert, but mapping drafts belong to P1-10/P1-17 and approval to P1-19. P1-8 adds only create, read, list and spec replacement (If-Match, audited) for drafts. `GET /jobs/{id}` currently resolves conversion runs only, so a job id is the conversion run id; AI draft jobs (P1-10) will add their kind to the same endpoint. Run status: `succeeded` = every invoice valid; `partial` = some file unreadable for the spec or some invoice invalid; `failed` = nothing converted, artefacts missing, the spec changed after queueing, or a crash.
Evidence: `apps/onboarding/tests/test_conversions.py`.
Impact if wrong: add a generic `job` table and move the status there.
Check by: P1-10 (second job kind).


## A-0109 · P1 · Context contents, budget and trimming order
Status: open
Statement: The catalogue carries no definition text, so each term is given as id, name, data type, cardinality, level and code lists. The subset is the baseline's terms plus 32 commonly exported optional terms (70 in total, design says about 60). Tokens are estimated as characters / 4; the default budget is 12,000; synthetic dev/test layouts need about 3,900 to 4,500. Over budget, examples drop from five to one per column, then optional terms and their candidates go; if the mandatory core still does not fit, the agent falls back to the baseline. Column names, file names and example values are untrusted and sit in one `<data>` block with `&`, `<`, `>` escaped. Names are redacted by given-name lists and person-column headers; free-text names without a listed given name are missed.
Evidence: `apps/onboarding/tests/test_context.py`, `apps/onboarding/tests/test_pii.py`.
Impact if wrong: swap the estimate for the gateway's tokenizer count, change the budget, or add a model-based NER step.
Check by: P1-11 (dev evaluation) and P1-14 (injection suite).

## A-0110 · P1 · What the draft model may choose
Status: open
Statement: The model returns only `DraftAnswer` (term, column, transforms, confidence, rationale; plus reasons for unmapped mandatory terms). The source block comes from the first sample's profile (all samples of one draft share a layout), totals and line fields the converter can compute are derived by fixed rules when no column carries them, and the model never sets constants: seller details missing from the export are listed as coming from the partner record. A non-ISO date column without `parse_date` gets the baseline's format added, and the result lists it. Columns must exist in the profile (redacted names map back). One retry with the error, then baseline fallback with the reason (design §6.3; PRD AC2's "job fails" is read as "falls back to the baseline and says why", as the backlog states). Gateway errors, a missing key and replay misses fall back at once. Confidence is the model's own and labelled uncalibrated until P1-12.
Evidence: `apps/onboarding/tests/test_draft.py`.
Impact if wrong: let the model propose source settings or constants behind extra checks; or fail the job instead of falling back.
Check by: P1-11 (dev evaluation) and P1-14 (injection suite).

## A-0111 · P1 · Screen details that wait for APIs (S1–S3)
Status: open
Statement: S1 omits the "Current step" and "Validation x/y" columns, the owner filter and "awaiting my approval": the list API does not return them yet (they come with P1-18/P1-19). The S2 ERP field is stored in the notes as `ERP: <value>` because the onboarding has no ERP field. In S3 the reference toggle and the encoding/delimiter "change" controls are shown read-only, since no API changes them yet. "Looks right" sends the inferred structure as a correction, so the confirmation is recorded with the user and time (`corrected_by`, audit); "Draft mapping" needs every file confirmed. Upload uses XHR for progress.
Evidence: `web/onboarding/src/onboarding.test.tsx`, `web/onboarding/scripts/e2e.mjs`.
Impact if wrong: add the fields and endpoints, then the columns and controls.
Check by: P1-17 (workbench) and P1-19 (approval).

## A-0112 · P3 · Site model: synthetic engines, features and drift measure
Status: open
Statement: for the public site (not the product), engines are generated with eight sensors (six respond to wear, two are noise), life 130 to 350 cycles and wear that accelerates towards failure; one cycle counts as one day. Features are the 10-cycle mean and 30-cycle slope per sensor plus cycles run; the training target is capped at 130 cycles. Intervals use log-scale residuals so they widen with the prediction. Drift PSI compares each sensor's first 30 cycles (healthy state) between the fleet and the training engines, so wear is not counted as drift.
Evidence: `showcase/site/p3-model.js`, `showcase/tools/check_release_parity.py`.
Impact if wrong: page numbers change; nothing in the product depends on it.
Check by: when P3 is built, replace with the product's own pipeline output (C-MAPSS, LightGBM, MAPIE, CP-SAT per the technical design).
