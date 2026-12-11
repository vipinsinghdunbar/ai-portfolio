# P2 Release Gate — 03 Technical design document

## 1. Stack
Same platform stack as all products (FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, PostgreSQL 16, procrastinate, React). Specific choices:

| Concern | Choice | Why | Rejected |
|--------|--------|-----|----------|
| Policy engine | Own small evaluator over YAML (in `packages/evidence`) | AI metrics are simple comparisons; easy to read; offline; no extra runtime | OPA/Rego (powerful but adds a language; kept as future backend) |
| CLI | Typer, distributed as `aigate` Python package (PyPI-ready) and container image | Works in any CI | Node CLI (would split codebase) |
| GitHub Action | Composite action wrapping the container image | Language-agnostic for users | JavaScript action |
| Gateway integration | LiteLLM admin REST API (`/key/generate`, `/key/update`, `/key/delete`, `/spend/logs`, `/global/spend/report`) | Reuse, not rebuild | Own proxy |
| Evidence packs | Jinja2 HTML report + JSON; ZIP with manifest of SHA-256 hashes; optional PDF via WeasyPrint | Reproducible, human-readable | — |
| Agreement statistics | scikit-learn `cohen_kappa_score`, own bootstrap | Standard | — |
| Charts | Recharts in UI | Shared | — |

## 2. Module structure
```
packages/evidence/
  src/evidence/
    models.py            # EvidenceRecord, ResultsBundle, Policy, Rule, Decision
    policy_schema.json
    policy.py            # load, validate, evaluate (pure)
    bundle.py            # results bundle read/write, hashing
    client.py            # HTTP client to gate-api (optional)
    report.py            # Markdown summary for PRs
    cli.py               # `aigate` entry: eval, check, record, pack, policy lint
  action/
    action.yml           # composite GitHub Action
    Dockerfile
apps/gate/
  src/gate/
    main.py
    api/                 # use_cases, artefacts, results, decisions, overrides, keys, spend, denials, judge, packs, events, incidents, retention
    service/
    repository/
    domain/
      lifecycle.py       # use-case state machine
      hashchain.py       # per-use-case evidence hash chain
      value.py           # measured/estimated/simulated aggregation rules
    judge/
      runner.py          # judge prompt execution via packages/llm
      calibration.py     # kappa, position bias, verbosity correlation
      prompts/judge.v1.md
    gateway/
      litellm_admin.py   # typed client for LiteLLM admin API
      sync.py            # spend + denial sync job
    packs/
      builder.py
      templates/report.html.j2
    jobs.py
    seed.py
```

## 3. Policy model and evaluation semantics
```yaml
use_case_id: p1-mapping
version: 1
mode: enforcing | advisory
requires: [evaluation_report, data_card, ...]
labels: { min_approved_share: 1.0 }
budget: { monthly_eur: 25 }
rules:
  - id: P1-R1
    metric: invoice_validation_pass_rate
    op: ">=" | "<=" | "==" | "delta_vs_baseline>=" | "delta_vs_previous>="
    threshold: 0.95
    split: test
    severity: blocking | warning
    mode: enforcing | advisory      # optional; overrides policy mode
    override: allowed | never        # default allowed
    description: ...
```
Evaluation (`policy.evaluate(policy, bundle, previous=None) -> Decision`):
1. Validate policy against schema; unknown keys are errors.
2. Check `requires`: each artefact type present in bundle `artefacts` with a hash.
3. Check `labels.min_approved_share` against `bundle.labels.approved_share[split]`.
4. For each rule: locate `bundle.metrics[split][metric]`; missing → `fail(missing)`. For `delta_vs_baseline`, compute `metric − baseline_metric` (bundle must contain `baseline.metrics`); for `delta_vs_previous`, use `previous` decision's metric (server) or `--previous` file (CLI); missing previous → rule `skipped` with reason (first release).
5. Status per rule: pass / fail / skipped. Decision:
   - `fail` if any blocking rule in enforcing mode fails or requirements fail.
   - `advisory_fail` if only advisory or warning rules fail.
   - `pass` otherwise.
6. Additional server-side rules: `no_open_incidents` (S1/S2), `judge_calibration_current` for rules whose metric name starts with `judge_`.
Floating-point comparisons use a tolerance of 1e-9; metrics are reported with 4 decimals.

## 4. Results bundle (produced by evalkit, consumed by aigate)
```json
{
  "bundle_version": "1.0",
  "use_case_id": "p1-mapping",
  "commit": "abc123",
  "created_at": "2026-12-20T10:00:00Z",
  "artefacts": [
    {"type": "prompt_version", "name": "draft_mapping", "version": "v3", "sha256": "..."},
    {"type": "model_alias", "name": "reasoning-primary", "resolved": "provider-a/<model>", "sha256": null},
    {"type": "dataset", "name": "p1-layouts", "version": "v1", "sha256": "..."},
    {"type": "evaluation_report", "path": "eval-out/report.md", "sha256": "..."}
  ],
  "labels": {"approved_share": {"test": 1.0, "dev": 0.8}},
  "metrics": {"test": {"field_mapping_accuracy": 0.912, "critical_field_accuracy": 0.995}},
  "intervals": {"test": {"field_mapping_accuracy": [0.88, 0.94]}},
  "baseline": {"metrics": {"test": {"field_mapping_accuracy": 0.801}}},
  "runs": 3,
  "items_path": "eval-out/items.jsonl"
}
```

## 5. Data model (database `gate`)
| Table | Key columns |
|------|-------------|
| `use_case` | `slug` unique, `name`, `purpose`, `users`, `owner_id`, `autonomy_level`, `data_categories` text[], `model_aliases` text[], `repo_paths` text[], `policy_path`, `status`, `ai_act` JSONB (role, intended_purpose, risk_notes, risk_reasoning, transparency, oversight, reviewed_by, reviewed_at) |
| `use_case_document` | `use_case_id`, `kind`, `url` or `storage_key`, `sha256` |
| `artefact` | `use_case_id`, `type`, `name`, `version`, `sha256`, `resolved`, `first_seen_at` (unique on type,name,version,sha256) |
| `evaluation_result` | `use_case_id`, `commit`, `bundle` JSONB, `bundle_sha256`, `items_storage_key`, `submitted_by` |
| `policy_version` | `use_case_id`, `version`, `sha256`, `content` |
| `decision` | `use_case_id`, `evaluation_result_id`, `policy_version_id`, `status` (pass, fail, advisory_fail), `rules` JSONB, `commit`, `pr_url`, `prev_hash`, `hash` (hash chain), `recorded_at` |
| `override` | `decision_id`, `approver_id`, `reason`, `expires_at`, `hash` |
| `gateway_key` | `use_case_id`, `litellm_key_alias`, `models` text[], `budget_eur`, `rpm`, `status`, `created_by`, `rotated_at` (no secret stored) |
| `spend_daily` | `use_case_id`, `date`, `model`, `cost_eur`, `requests`, `tokens_in`, `tokens_out`, `synced_at` |
| `denial` | `use_case_id` nullable, `ts`, `category`, `model`, `detail` |
| `judge_calibration` | `use_case_id`, `judge_prompt_version`, `model_alias`, `resolved_model`, `n_items`, `kappa`, `position_bias_rate`, `verbosity_corr`, `inter_rater_kappa`, `report_storage_key`, `status` |
| `calibration_rating` | `calibration_set_id`, `item_id`, `rater_id`, `rating` |
| `outcome_event` | `use_case_id`, `event_id` unique, `type`, `ts_event`, `ts_received`, `payload` |
| `value_assumption` | `use_case_id`, `name`, `value`, `unit`, `source`, `kind` (estimated, simulated) |
| `incident` | `use_case_id`, `severity`, `status`, `title`, `description`, `detected_by`, `dedupe_key`, `root_cause`, `actions`, `closed_at` |
| `retention_policy` | `record_type`, `days` |
| `audit_event`, `api_token`, `user_role` | shared packages |
Grants: app role has INSERT/SELECT only on `decision`, `override`, `evaluation_result`, `audit_event`.

## 6. API (`/api/v1`)
| Method & path | Role | Purpose |
|---------------|------|---------|
| `GET/POST /use-cases`, `GET/PATCH /use-cases/{slug}`, `POST /use-cases/{slug}:transition` | viewer / builder / approver for production transitions | register |
| `GET /use-cases/{slug}/artefacts?diff=a..b` | viewer | artefact versions |
| `POST /results` (token scope `results:write:<slug>`) | CI | submit bundle (+ items upload URL) |
| `POST /decisions` (token) | CI | record decision computed by CLI; server re-evaluates and rejects mismatch |
| `GET /use-cases/{slug}/decisions`, `GET /decisions/{id}` | viewer | history |
| `POST /decisions/{id}/override` | approver | override |
| `GET /decisions/{id}/pack` | reviewer | evidence pack ZIP |
| `GET/POST /use-cases/{slug}/keys`, `POST /keys/{id}:rotate`, `DELETE /keys/{id}` | admin | gateway keys |
| `GET /spend?use_case=&from=&to=&group=model|day` | viewer | spend |
| `GET /denials?...` | viewer | denials |
| `POST /calibration-sets`, `POST /calibration-sets/{id}/ratings`, `POST /calibration-sets/{id}:run-judge` | reviewer | judge calibration |
| `POST /events` (token `events:write:<slug>`) | products | outcome events |
| `GET/PUT /use-cases/{slug}/value-assumptions`, `GET /use-cases/{slug}/value` | owner | value view |
| `GET/POST /incidents`, `PATCH /incidents/{id}` | builder / products via token | incidents |
| `GET /register/export?format=csv|json` | reviewer | register export |

**Server re-evaluation:** the server never trusts a client-computed decision. It re-runs `policy.evaluate` with the stored bundle and the policy content at the given commit (sent in the request, hash-checked); mismatch → 409.

## 7. Hash chain for evidence integrity
`hash = sha256(prev_hash || canonical_json(decision_without_hash))`, per use case. `GET /use-cases/{slug}/verify-chain` recomputes and reports breaks. Overrides chain from their decision. This detects tampering by anyone with database write access but is not a substitute for external timestamping (future: Sigstore/Rekor).

## 8. Judge design
- Judge prompt versioned; output schema `{verdict: pass|fail, score: 1-5, reasons: [..], cited_spans: [..]}`.
- Position-bias test: for pairwise judgements, evaluate both orders; inconsistent verdicts counted.
- Verbosity check: Spearman correlation between answer length and score on calibration set.
- Calibration validity key: (judge prompt version, model alias, resolved model). Any change invalidates.
- In this portfolio, the judge is used for P1 explanation quality (plain-language rule summaries and repair explanations), not for correctness, which is measured deterministically.

## 9. Gateway sync
Every 15 minutes: pull spend logs since last cursor from LiteLLM, aggregate by key alias → use case, upsert `spend_daily`; pull failed requests (status 401/403/429/budget errors) into `denial` with category mapping. Sync failures recorded and shown as "stale since".

## 10. Value aggregation rules (`domain/value.py`)
- `measured`: from gateway spend and outcome events.
- `estimated`: from value assumptions × measured counts → shown separately, with formula.
- `simulated`: imported from P3 backtest evidence; never combined with measured.
Functions refuse to add values of different kinds (type-level: `Measured`, `Estimated`, `Simulated` wrapper classes; adding different kinds raises).

## 11. Observability
Metrics: `p2_decisions_total{use_case,status}`, `p2_overrides_total`, `p2_sync_lag_seconds`, `p2_denials_total{category}`, `p2_pack_build_seconds`. Logs with decision IDs. Alerts: sync lag > 1 h, budget 80%/100%, S1 incident opened.
