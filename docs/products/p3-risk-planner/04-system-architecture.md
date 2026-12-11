# P3 Risk Planner — 04 System architecture

## 1. Context
```mermaid
flowchart LR
  PL[Maintenance planner] --> P3[P3 Risk Planner]
  RE[Reliability engineer] --> P3
  ML[ML engineer] -->|train, evaluate| P3
  DATA[(NASA C-MAPSS via DataAdapter)] --> P3
  P3 -->|results bundle, incidents| P2[P2 Release Gate]
  P3 -->|optional summary only| GW[LiteLLM gateway]
  P3 --> MLF[MLflow]
  P3 --> OBS[Prometheus / Grafana]
```

## 2. Containers
```mermaid
flowchart TB
  UI[React SPA - planner routes] --> API[planner-api]
  API --> PG[(PostgreSQL planner DB)]
  API -->|enqueue| PG
  WK[planner-worker] --> PG
  WK --> MLF[MLflow server + artefact volume]
  WK -->|decisions, incidents| GATE[gate-api]
  WK -.->|flag p3.llm_summary| GW[LiteLLM]
```
MLflow runs as an extra service in `infra/compose.apps.yml` when P3 starts (add `mlflow` service with Postgres backend `mlflow` database and a file volume).

## 3. Daily cycle
```mermaid
sequenceDiagram
  participant C as Fleet clock (scheduled)
  participant W as Worker
  participant M as Model (production alias)
  participant R as Risk engine
  participant D as Drift monitor
  participant G as P2 gate-api
  C->>W: advance day
  W->>W: ingest cycles via DataAdapter
  W->>D: drift + data quality
  D-->>G: incident if threshold exceeded
  W->>M: predict RUL + CDF for all assets
  W->>R: risk scores
  W-->>W: store predictions, risk, flags
  Note over W: Planner generates and approves plans on demand
```

## 4. Model release flow
```mermaid
flowchart LR
  T[train.py with config] --> E[evaluate.py: test split + baselines]
  E --> B[results bundle]
  B --> AG[aigate check p3-rul policy]
  AG -->|pass| PR[promote: MLflow alias production]
  AG -->|fail| BLK[blocked; decision recorded]
  DRIFT[open drift incident] -->|no_open_incidents rule| AG
```

## 5. Trust boundaries
| Boundary | Threat | Control |
|---------|--------|---------|
| Data adapter | Corrupt or shifted data | Schema checks, data quality flags, drift monitoring |
| Promotion API | Unreviewed model in production | Requires P2 decision ID with status pass/override; audited |
| Planner UI | Unauthorised approval | Approver role; safety-flag acknowledgement |
| Optional LLM | Misleading summary | Off by default; numbers checked against plan JSON; cannot write |

## 6. ADRs
| ADR | Decision |
|-----|----------|
| 0001 | No LLM in prediction, risk or planning (import-linter enforced) |
| 0002 | Conformal predictive distribution as the uncertainty basis |
| 0003 | CP-SAT with assumption-based infeasibility diagnosis |
| 0004 | Backtest with out-of-fold predictions and fair tuning of baseline policies |
| 0005 | DataAdapter interface to decouple from C-MAPSS |
