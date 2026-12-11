# P1 Onboarding Copilot — 05 UX/UI specification

Uses the shared design system (`docs/standards/design-system.md`). Routes are under `onboarding.<domain>`.

## 1. Information architecture
```
Onboardings (list)
└── Onboarding workspace (/onboardings/:id)
    ├── 1 Samples        (upload, profiles, structure)
    ├── 2 Mapping        (field table, confidence, confirm, edit)
    ├── 3 Validation     (results per invoice, issues by rule, repairs)
    ├── 4 Approval       (checklist, approve/reject, version history)
    └── 5 Export & drift (spec, converter instructions, drift checks)
Library (admin)
Evaluation (admin)
Settings (tokens, retention, demo mode)
```
The workspace uses a horizontal **Stepper** with step status (not started, in progress, needs attention, done). Users can jump between steps; the stepper never blocks navigation, only actions.

## 2. User journeys
**J1 First onboarding (specialist):** create → upload 3 files → check profile, fix header/line structure → draft → review table sorted by "needs attention" → confirm critical fields → validate → accept two repair suggestions → re-validate all green → request approval.
**J2 Approval (approver):** open from "awaiting approval" filter → approval checklist all green → scan diff vs previous version → approve (or reject with reason).
**J3 Drift (specialist):** partner sends new file → drift check → breaking change on VAT code → new draft from v1 → update `map_code` table → validate → approval v2.
**J4 Demo visitor:** lands on seeded onboarding in replay mode → guided tour (5 steps) → sees evidence panel and evaluation summary.

## 3. Screen specifications

### S1 Onboardings list
- **Header:** title "Onboardings", primary action "New onboarding".
- **Table columns:** Partner, Country, Status badge, Current step, Validation (x/y invoices valid), Owner, Last activity (relative time), Actions (open, archive).
- **Filters:** status (multi), owner, "awaiting my approval"; search by partner.
- **Empty:** illustration-free text: "No onboardings yet. Create one to upload a partner's sample export." + button.
- **Loading:** 8 skeleton rows. **Error:** ErrorState with retry and request ID.

### S2 New onboarding (dialog)
Fields: Partner name (required, ≤ 120 chars), Country (combobox ISO list, required), Document types (checkboxes Invoice, Credit note; default both), ERP (optional free text with suggestions), Notes. Submit creates and opens S3.

### S3 Samples step
- **Dropzone:** accepted types and limits stated in text; per-file progress; rejection messages inline ("File is 14 MB; the limit is 10 MB.").
- **Files table:** name, type, size, encoding, rows, status (profiling, ready, failed), reference toggle.
- **Profile panel** (select a file): columns table — name, inferred type, format, null %, distinct, examples (3 chips), level (header/line) with a dropdown to correct. Encoding and delimiter shown with "change" controls that re-profile.
- **Structure banner:** "We think each invoice is identified by `Fakturanr` and has 1–14 lines." [Correct] [Looks right].
- **Primary action:** "Draft mapping" (disabled until at least one file is ready and structure confirmed).

### S4 Mapping step (core screen)
Layout: table (70%) + right **EvidencePanel** (30%) for the selected row.
- **Toolbar:** filter chips "Needs attention", "Critical", "Low confidence", "Unmapped mandatory", "Changed since last validation"; search by BT or name; buttons "Validate" (primary), "Ask AI to draft again" (secondary, confirm dialog: "Your edits will be kept as a separate version for comparison").
- **Table columns:** BT (ID + name, tooltip with definition), Level, Source (column/path, editable combobox), Transforms (chips; click to edit in a builder), Example output (computed live from first sample), Origin (AI / Baseline / Library / Human icon + text), Confidence (ConfidenceMeter with band text), Critical (lock icon + "Confirm" button or "Confirmed by X").
- **Row states:** unmapped mandatory (red left border + "Required"), low confidence (amber), confirmed (green tick text), edited by human (pencil icon).
- **Evidence panel:** rationale, sample values in → out, baseline candidate and score, library source if any, model alias and prompt version, "Report problem" link (feedback stored for evaluation).
- **Transform builder:** ordered list of functions with argument forms; live preview on 5 sample values; errors inline (e.g. "Value '31/02/2025' cannot be parsed").
- **Unmapped mandatory section** at top when non-empty: per BT options "Pick a source", "Set constant", "Lookup table".
- **Keyboard:** ↑/↓ row navigation, Enter edit source, C confirm critical, / focus search.

### S5 Validation step
- **Summary bar:** MetricCards — invoices valid x/y, fatal issues, warnings, reconciliation status; validator versions in small text.
- **Two tabs:** "By rule" (default) and "By invoice".
  - By rule: grouped list — rule ID, layer badge (XSD, EN 16931, Peppol, Reconciliation), plain-language summary (AI-assisted, labelled), official rule text (collapsible), affected invoices count, "Suggest fix" button.
  - By invoice: table of invoices with status; open → split view: readable preview (seller, buyer, lines, totals) | XML (Monaco, read-only) with failing nodes highlighted | source rows.
- **Repair suggestions drawer:** each suggestion shows DiffViewer of spec rows, explanation, expected effect, "Verified: fixes 12 of 12 failures in sandbox" or "Not verified", buttons Accept / Reject (reason optional).
- **States:** running (progress with counts), partial (some invoices failed to convert: listed with reasons), all valid (success banner with "Request approval").

### S6 Approval step
- **Checklist** (each with icon + text, linked to evidence): all samples valid; reconciliation passed; critical fields confirmed (n/n); no open blocking suggestions; evaluation snapshot attached; four-eyes satisfied.
- **Version diff** vs last approved (if any): table by BT with changed cells highlighted.
- **Actions:** Approve (approver only; ConfirmDialog: "Approving creates version v2. It will be used by the converter immediately for tokens scoped to this onboarding.") · Reject (reason required).
- **History:** versions list with approver, date, hash (copyable), status.

### S7 Export & drift step
- Download spec (JSON), copy CLI command, endpoint URL and example `curl` with token placeholder, "Create API token" (admin).
- Drift: upload or show last checks; table of changes with severity; action "Create new draft from v1 with these changes".

### S8 Evaluation (admin)
Runs table (date, split, commit, prompt version, dataset hash, metrics vs baseline, labels status), run detail with per-partner breakdown, reliability diagram, error analysis list (worst items). Simulated or unmeasured values show labels.

## 4. Content and tone
Plain English; Danish UI strings planned (i18n keys from day one with `react-i18next`). Never say "the AI decided"; say "suggested by AI" and "validated by Peppol rules". Errors say what happened and what to do.

## 5. AI transparency patterns
- Every AI-originated value carries the origin icon and "AI suggestion" text.
- Confidence bands always visible; "uncalibrated" label until calibration exists.
- Explanations are short and cite evidence (sample values, rule IDs).
- The user can always see and edit the underlying spec as JSON (advanced toggle).

## 6. Accessibility specifics
DataTable rows are focusable; edit controls have labels like "Source for BT-2 Invoice issue date"; ConfidenceMeter has `aria-valuenow` and text; diff colours paired with +/− symbols; Monaco editor has a plain `<pre>` alternative.

## 7. Responsive behaviour
≥ 1280 px: table + evidence panel side by side. 768–1279: evidence panel becomes a drawer. < 768: mapping editing shows "best on a larger screen"; approval (S6) and validation summary fully usable.

## 8. Prototype check
Before building S4 and S5, Claude produces a clickable prototype from these specs (React with seeded data) and Vipin reviews it with at least two practitioners from the interview group. Findings logged as decisions.
