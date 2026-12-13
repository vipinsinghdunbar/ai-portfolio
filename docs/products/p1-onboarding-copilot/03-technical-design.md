# P1 Onboarding Copilot — 03 Technical design document

## 1. Technology stack and justification
| Concern | Choice | Why | Rejected |
|--------|--------|-----|----------|
| API | FastAPI + Pydantic v2 | Typed contracts, OpenAPI for free, async I/O for jobs | Django (heavier; admin not needed), Flask (manual typing) |
| Persistence | PostgreSQL 16, SQLAlchemy 2, Alembic | Transactions for audit + state; JSONB for specs; one DB engine across products | MongoDB (weaker transactional guarantees for audit) |
| Background jobs | procrastinate (Postgres-backed) | No extra broker; jobs in the same DB transaction as state | Celery + Redis (extra service), RQ |
| File parsing | `polars` (CSV/XLSX via `fastexcel`), `defusedxml` + `lxml`, `orjson` | Fast, typed columns; safe XML | pandas (slower, looser types) |
| Validation | XSD via `lxml`; Schematron via `saxonche` (XSLT 2/3 compiled from official `.sch` → XSLT) | Runs official artefacts in-process | Re-implementing rules (unsafe); Java sidecar only as fallback (F0-S1) |
| Money | Python `decimal` | Exact arithmetic | float |
| Similarity baseline | `rapidfuzz`, synonym dictionary, type signature | Strong cheap baseline | none |
| Embeddings | gateway alias `embed`, stored in pgvector | Library matching, header similarity | Separate vector DB |
| LLM | via `packages/llm` → LiteLLM aliases `reasoning-primary` / `reasoning-fallback` | Provider-agnostic, budgets, tracing | Direct SDKs |
| Frontend | React + TypeScript + Vite + TanStack Query + shadcn/ui; Monaco for XML/JSON view | Shared web stack | — |
| Converter CLI | Typer, packaged as `p1-convert` | Simple, testable | — |

## 2. Module structure
```
apps/onboarding/
  Dockerfile
  pyproject.toml
  prompts/
    draft_mapping.v1.md
    repair.v1.md
  src/onboarding/
    main.py              # FastAPI app factory, routers, middleware
    settings.py
    api/                 # routers: onboardings, files, mappings, validation, repairs, versions, export, drift, eval
    service/             # use-case orchestration
    repository/          # SQLAlchemy repositories
    domain/
      spec.py            # MappingSpec model + JSON schema
      transforms.py      # allow-listed transformation functions
      money.py           # Decimal helpers, rounding
      codelists/         # UNCL5305, Rec20/21, ISO4217, ISO3166, EAS, UNCL1001 (versioned CSV)
      bt_catalogue.py    # Peppol BIS business terms: id, name, cardinality, critical flag, UBL XPath
    ingest/
      detect.py          # type, encoding, delimiter detection
      profile.py         # column profiles, header/line structure inference
      unpivot.py
    engine/
      convert.py         # MappingSpec + rows → UBL XML (lxml builder)
      canonical.py       # canonicalisation for determinism tests
    validation/
      xsd.py
      schematron.py      # compiled XSLT runners with pinned versions
      reconcile.py
      artefacts/         # pinned validation artefacts + VERSION manifest
    ai/
      draft.py           # mapping draft agent
      repair.py          # repair suggestion agent
      baseline.py        # non-AI mapper
      context.py         # builds bounded, delimited context from profiles
      confidence.py      # calibration of model scores
    drift/
      compare.py
    jobs.py              # procrastinate app + tasks
    seed.py              # demo data
    cli.py               # p1-convert
  tests/
    unit/ integration/ e2e/ security/ fixtures/
```

## 3. Data model (PostgreSQL, database `onboarding`)
All tables have `id` (ULID text PK), `created_at`, `updated_at` (timestamptz), and `row_version` (int, optimistic locking) unless noted.

| Table | Key columns | Notes |
|------|-------------|-------|
| `onboarding` | `partner_name`, `country` (char2), `doc_types` (text[]), `status` (draft, in_review, approved, archived), `owner_id`, `notes` | |
| `sample_file` | `onboarding_id` FK, `filename`, `media_type`, `size_bytes`, `sha256`, `storage_key`, `encoding`, `delimiter`, `sheet`, `is_reference`, `deleted_at` | raw bytes on disk volume or object storage, not in DB |
| `file_profile` | `sample_file_id` FK, `profile` JSONB (columns, types, formats, examples, structure), `profiler_version` | |
| `mapping` | `onboarding_id` FK, `status` (draft, approved, rejected, superseded), `version_no` (int, null while draft), `spec` JSONB, `spec_hash`, `parent_mapping_id`, `approved_by`, `approved_at`, `signature` | unique (`onboarding_id`, `version_no`) |
| `mapping_row_state` | `mapping_id` FK, `bt_id`, `origin` (ai, baseline, library, human), `confidence`, `confirmed_by`, `confirmed_at` | per business term review state |
| `ai_run` | `kind` (draft, repair), `mapping_id`, `model_alias`, `prompt_version`, `input_hash`, `output` JSONB, `status`, `tokens_in`, `tokens_out`, `cost_eur`, `latency_ms`, `trace_id`, `error` | Langfuse trace link |
| `conversion_run` | `mapping_id`, `spec_hash`, `status`, `started_at`, `finished_at`, `summary` JSONB | |
| `converted_invoice` | `conversion_run_id`, `sample_file_id`, `source_ref` (row keys), `ubl_storage_key`, `ubl_sha256`, `valid` bool | |
| `validation_issue` | `converted_invoice_id`, `layer` (xsd, en16931, peppol, reconcile), `rule_id`, `severity`, `message`, `xpath`, `source_ref` | |
| `repair_suggestion` | `mapping_id`, `rule_id`, `spec_patch` JSONB (RFC 6902), `explanation`, `status` (open, accepted, rejected, did_not_resolve), `ai_run_id`, `decided_by` | |
| `drift_event` | `onboarding_id`, `mapping_id`, `file_sha256`, `changes` JSONB, `severity`, `status` | |
| `library_entry` | `mapping_id`, `tags` text[], `header_signature` vector(…), `type_signature` text | pgvector |
| `api_token` | from `packages/auth` | |
| `audit_event` | from `packages/audit` | append-only, no update/delete grants |

Indexes: `mapping(onboarding_id, status)`, `validation_issue(converted_invoice_id)`, `audit_event(entity_type, entity_id, ts)`, ivfflat on `library_entry.header_signature`.

## 4. MappingSpec (core contract)
JSON, validated by Pydantic and published as JSON Schema `onboarding/spec.schema.json`.

```json
{
  "spec_version": "1.0",
  "source": {
    "format": "csv",
    "encoding": "utf-8",
    "delimiter": ";",
    "decimal_separator": ",",
    "thousands_separator": ".",
    "invoice_key": ["Fakturanr"],
    "line_selector": {"mode": "rows_per_line"},
    "document_type_rule": {"if": {"field": "Beløb total", "lt": 0}, "then": "381", "else": "380"}
  },
  "terms": [
    {
      "bt": "BT-1",
      "source": "Fakturanr",
      "transforms": [{"fn": "trim"}],
      "constant": null,
      "level": "header",
      "confidence": 0.97,
      "rationale": "Column header 'Fakturanr' is Danish for invoice number; values unique per invoice.",
      "evidence": ["10023", "10024", "10025"]
    },
    {
      "bt": "BT-2",
      "source": "Dato",
      "transforms": [{"fn": "parse_date", "args": {"format": "%d.%m.%Y"}}],
      "level": "header",
      "confidence": 0.93
    },
    {
      "bt": "BT-151",
      "source": "Momskode",
      "transforms": [{"fn": "map_code", "args": {"table": {"25": "S", "0": "Z", "EU": "K"}}}],
      "level": "line",
      "confidence": 0.71
    }
  ],
  "constants": {"BT-24": "urn:cen.eu:en16931:2017#compliant#urn:fdc:peppol.eu:2017:poacc:billing:3.0", "BT-23": "urn:fdc:peppol.eu:2017:poacc:billing:01:1.0"},
  "unmapped_mandatory": [{"bt": "BT-49", "reason": "No buyer endpoint in source", "options": ["constant", "lookup by buyer VAT"]}]
}
```
Rules enforced by the schema: `fn` must be in the transformation allow-list; regex patterns compiled with a 50 ms timeout guard and length ≤ 200; no free-form code; `bt` must exist in the BT catalogue; level must match the BT's level.

## 5. API design (REST, JSON, `/api/v1`, OpenAPI at `/api/docs`)
| Method & path | Role | Purpose |
|---------------|------|---------|
| `GET /onboardings` · `POST /onboardings` | viewer · builder | list / create |
| `GET/PATCH /onboardings/{id}` · `POST /onboardings/{id}:archive` | viewer · builder | detail / update / archive |
| `POST /onboardings/{id}/files` (multipart) · `GET /onboardings/{id}/files` · `DELETE /files/{id}` | builder | upload / list / delete |
| `GET /files/{id}/profile` · `PATCH /files/{id}/profile/structure` | viewer · builder | profile / correct structure |
| `POST /onboardings/{id}/mappings:draft` → 202 `{job_id}` | builder | start AI draft (falls back to baseline) |
| `GET /jobs/{job_id}` | viewer | job status, progress, result link |
| `GET /draft-runs/{id}` | viewer | draft origin (AI or baseline), fallback reason, model, prompt version, input hashes, cost; the draft itself is a mapping |
| `GET /mappings/{id}` · `PATCH /mappings/{id}` (If-Match row_version) | viewer · builder | get / edit spec |
| `POST /mappings/{id}/rows/{bt}:confirm` | builder | confirm critical term |
| `POST /mappings/{id}:convert` → 202 | builder | convert + validate all samples |
| `GET /conversion-runs/{id}` · `GET /converted-invoices/{id}` (`?format=xml|json|preview`) | viewer | results |
| `POST /mappings/{id}/repairs` → 202 | builder | request AI repair suggestions |
| `POST /repairs/{id}:accept` · `:reject` | builder | decide suggestion |
| `POST /mappings/{id}:approve` · `:reject` (reason) | approver | approval |
| `POST /mappings/{id}:new-draft` | builder | branch from approved |
| `GET /mappings/{id}/diff?against={id}` | viewer | version diff |
| `GET /mappings/{id}/export` | viewer | signed spec JSON |
| `POST /convert` (token) | api token `convert` scope | reference conversion endpoint |
| `POST /onboardings/{id}/drift-check` | builder | drift detection |
| `POST /eval/runs` · `GET /eval/runs/{id}` | admin | evaluation |
| `GET /healthz` · `GET /readyz` · `GET /metrics` | public/internal | ops |

Errors: RFC 9457 problem+json with `type`, `title`, `detail`, `instance`, `request_id`. Validation 422, conflict 409, forbidden 403, not found 404, rate-limited 429.

## 6. Key algorithms
### 6.1 Profiling
1. Detect encoding (`charset-normalizer`), delimiter (sniffer on first 64 KB), header row (row with most string-typed, unique cells before numeric rows).
2. Per column: type inference (int, decimal with separators, date with candidate formats scored by parse success across all values, code-like low-cardinality strings, free text), null rate, distinct ratio, examples.
3. Structure: group rows by candidate invoice key (columns whose values repeat across consecutive rows and co-vary with header-like columns). Header-level columns are constant within a group; line-level vary. Output `invoice_key` and level per column with confidence.

### 6.2 Baseline mapper (non-AI)
For each BT: score each source column by `0.5 × name similarity` (rapidfuzz token-set ratio against BT name and a bilingual synonym list, e.g. `fakturanummer`, `faktura nr`, `invoice no`) + `0.3 × type compatibility` + `0.2 × value pattern` (e.g. VAT number regex, ISO currency). Hungarian assignment on the score matrix per level. Threshold 0.5; below → unmapped. The baseline is also the fallback when the LLM is unavailable.

### 6.3 AI draft agent
Single-pass structured generation with bounded tool use — not an open-ended agent loop.
1. **Context build** (`ai/context.py`): BT catalogue subset (mandatory + commonly used, ~60 terms with definitions), file profiles (column name, type, format, five redacted example values), baseline candidates per BT (top 3 with scores), library matches if any. Untrusted values wrapped in `<data>` blocks with an explicit instruction that data is never instructions. PII filter replaces emails, phone numbers and personal names (heuristic NER) with placeholders.
2. **Generation**: `reasoning-primary` with JSON-schema-constrained output (`MappingSpec` subset). Temperature 0. Max output tokens bounded.
3. **Validation**: schema → allow-list → BT catalogue → level checks. One retry with the error message; then fail to baseline.
4. **Tool step** (deterministic, not LLM-called): engine converts samples and runs validation; results attached to the draft.
5. **Confidence**: model self-reported confidence is combined with agreement with baseline, type compatibility and validation outcome in a logistic calibration model fitted on the dev split (`ai/confidence.py`); bands shown to users are from the calibrated value. Until enough dev data exists, bands come from rules and are labelled "uncalibrated".

### 6.4 Repair agent
Input: failing rule IDs with official rule text, failing XPath, the relevant spec rows, 3 failing source rows (redacted), and the transformation catalogue. Output: list of `{rule_id, spec_patch (JSON Patch limited to /terms/* and /constants/*), explanation, expected_effect}`. Every patch is applied to a copy of the spec and re-validated in the sandbox *before* it is shown; suggestions that do not reduce failures are dropped or shown as "not verified" (configurable). The user still decides.

### 6.5 Conversion engine
Pure function `convert(spec, rows) -> list[UBLDocument]`. Steps: select rows per invoice key → evaluate header terms → evaluate line terms per row → compute derived totals only where the spec says `derive` (never silently) → build UBL with lxml in the BIS element order → canonicalise (C14N) for hashing. Deterministic: no clock, no randomness, no network.

### 6.6 Reconciliation
Implemented in `validation/reconcile.py` with Decimal; checks listed in PRD E4-S2; reports expected vs actual with the source rows involved.

### 6.7 Drift detection
Compare new file profile with the approved profile: column set (Jaccard), renamed columns (name similarity + value distribution similarity), type/format changes, new code values not in `map_code` tables, null-rate jumps > 20 points. Severity: `breaking` (mandatory source missing or type change on critical term), `warning`, `info`.

## 7. Security design (summary; full in 09)
AuthN via GitHub OIDC session cookie (HttpOnly, Secure, SameSite=Lax) for UI; bearer API tokens (argon2-hashed) for converter. AuthZ via role decorator on each router plus object-level checks (onboarding membership). Uploads streamed to disk with size cap, MIME sniffing, and extension allow-list. Approved specs signed with HMAC-SHA256 using a server key; converter verifies.

## 8. Observability
structlog JSON logs with `request_id`, `user_id`, `onboarding_id`, `job_id`. Prometheus metrics: `p1_jobs_total{kind,status}`, `p1_job_duration_seconds`, `p1_validation_failures_total{layer}`, `p1_ai_cost_eur_total`, `p1_ai_schema_retry_total`. Langfuse trace per AI run. GlitchTip for exceptions.

## 9. Performance considerations
Profiling samples 5,000 rows. Conversion streams per invoice and validates in a process pool (2 workers on staging). Compiled Schematron XSLT cached per process. Large XML outputs stored on disk, not in DB.

## 10. Technical risks and spikes
| Spike | Question | Exit |
|------|----------|------|
| F0-S1 | Can official EN 16931 + Peppol Schematron run via saxonche with identical results to the reference validator on public test files? | 100% agreement on the official example set, or decision to use Java sidecar |
| P1-SP1 | Is single-pass generation accurate enough, or is a two-step (header then lines) approach better? | Dev-split comparison; logged decision |
| P1-SP2 | Is confidence calibration feasible with < 200 labelled terms? | Reliability diagram on dev split |
