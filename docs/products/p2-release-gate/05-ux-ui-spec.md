# P2 Release Gate — 05 UX/UI specification

Shared design system applies. Console at `gate.<domain>`. The CLI and PR comment are first-class interfaces and are specified here too.

## 1. Information architecture
```
Overview (dashboard)
Use cases (register)
└── Use case detail (/use-cases/:slug)
    ├── Summary        (record, AI Act fields, status, owner)
    ├── Releases       (decisions, overrides, packs)
    ├── Evaluations    (history, trends)
    ├── Access & cost  (keys, spend, denials, budget)
    ├── Value          (measured / estimated / simulated)
    ├── Judge          (calibration)
    └── Incidents
Decisions (all)
Incidents (all)
Settings (retention, tokens, users)
```

## 2. Key journeys
- **J1 Engineer sees a blocked PR:** PR comment shows which rule failed and why → link to decision page → compares with previous release → fixes and re-pushes.
- **J2 Approver overrides:** decision page → "Override" → reason + expiry → confirm → PR comment updated.
- **J3 Reviewer prepares for an audit:** register → filter `in production` → export CSV → open use case → download latest evidence pack.
- **J4 Platform lead controls spend:** Access & cost → budget at 82% → reduce RPM or raise budget (raising budget requires admin and creates audit event).
- **J5 Reviewer calibrates the judge:** Judge tab → rate 100 items blind → run judge → κ result → enable or keep advisory.

## 3. Screens
### S1 Overview
MetricCards: use cases by status; releases this month (pass / fail / overridden); open incidents by severity; LLM spend this month vs total budget (measured). Tables: "Recent decisions" (use case, commit, status badge, rules failed, time), "Needs attention" (expiring overrides, stale calibrations, budgets > 80%, S1/S2 incidents).

### S2 Register (use cases)
DataTable: Name, Status, Owner, Autonomy, Data categories, Last decision (badge + date), Open incidents, Spend MTD. Filters on all categorical columns; export button. Empty state explains what a use case is with a "Register first use case" action.

### S3 Use case — Summary
Two-column form layout. Left: core record. Right: "EU AI Act notes" panel with each field, guidance text (collapsible, with links to official sources) and a prominent note: "Classification is your judgement; this tool records it and does not compute it." Last reviewed by/at. Status with allowed transitions as buttons; blocked transitions show why (e.g. "No passing release for current artefacts").

### S4 Use case — Releases
Timeline/table of decisions: date, commit (link), PR, policy version, status, failed rules count, override badge, pack download. Decision detail page:
- Header: status badge (Pass / Fail / Advisory fail / Overridden), commit, policy version hash, chain verification badge ("Chain verified" / "Chain break detected").
- Rules table: ID, description, metric, op, threshold, actual (with CI if present), baseline, previous, severity, mode, result (icon + text).
- Requirements checklist; labels approved share.
- Artefacts list with versions and diff link vs previous decision.
- Actions: Download pack; Override (approver; disabled with reason if not allowed).

### S5 Override dialog
Fields: reason (textarea, min 30 chars, counter), expiry (date picker, max 90 days), acknowledgement checkbox "I accept responsibility for releasing despite failed rules: P1-R2". Rules with `override: never` listed as not overridable.

### S6 Evaluations
Metric selector; line chart across releases with baseline line and threshold line; points coloured by decision status with shape differences (accessibility); table below with exact values and CIs. "Measured" label on axis title.

### S7 Access & cost
Keys table (alias, models, budget, used %, RPM, status, created, rotated) with Create/Rotate/Revoke. Key creation result dialog shows the key once with copy button and warning. Spend chart by day stacked by model (with table alternative). Denials table with category filter. Sync status "Last synced 4 min ago" or "Stale since 10:42".

### S8 Value
Three clearly separated panels, never one total:
1. **Measured:** LLM cost MTD, outcome events MTD, cost per successful outcome.
2. **Estimated:** assumptions table (editable by owner) and formula display ("outcomes × minutes saved × hourly cost"), result labelled "Estimated — based on assumptions above".
3. **Simulated:** imported from evidence (e.g. P3 backtest) with link to method.
Each panel has a badge (Measured / Estimated / Simulated) in text and icon.

### S9 Judge calibration
Step flow: create set (select items from an evaluation run) → rate (one item per screen, rubric visible, judge output hidden, keyboard 1–5 / P/F) → results (κ with CI, inter-rater κ, position bias, verbosity correlation, confusion matrix) → enable for gating (only if thresholds met; otherwise disabled with reason).

### S10 Incidents
Table and detail with status workflow; linked decisions and use case; "blocks promotion" indicator.

## 4. PR comment format (from `aigate`)
```
### AI release gate — p1-mapping — ❌ FAIL (enforcing)
Policy v1 (sha 3f2a…) · commit abc123 · labels approved: test 100%

| Rule | Metric | Threshold | Actual | Result |
|------|--------|-----------|--------|--------|
| P1-R1 | invoice_validation_pass_rate | ≥ 0.95 | 0.97 | ✅ pass |
| P1-R2 | critical_field_accuracy | ≥ 0.99 | 0.981 | ❌ fail |
| P1-R7 | cost_per_onboarding_eur | ≤ 0.50 | 0.31 | ✅ pass (warning rule) |

Requirements: evaluation_report ✅ data_card ✅ prompt_version ✅ risk_assessment ✅
Recorded: https://gate.example/decisions/01J… · Evidence pack available after recording.
```
Status words always accompany icons. Values here are an illustration of format only.

## 5. CLI UX
- `aigate policy lint policies/*.yaml` — schema errors with line numbers.
- `aigate check --use-case X --policy P --results DIR [--previous FILE] [--json] [--comment-pr]` — table to stdout, exit 0/1/2.
- `aigate record ...` — push to server; `aigate pack --decision ID` — download pack.
- Colours off when not a TTY; `--json` for machines; errors on stderr.

## 6. Accessibility and responsive
As per design system. Charts always with data table toggle. Override and calibration flows fully keyboard operable. Mobile: overview, decision detail and override usable; calibration rating usable on tablet and up.
