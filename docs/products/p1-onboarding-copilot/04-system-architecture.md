# P1 Onboarding Copilot — 04 System architecture

## 1. Context (C4 level 1)
```mermaid
flowchart LR
  spec[Onboarding specialist] -->|maps, reviews| P1[Onboarding Copilot]
  appr[Approver] -->|approves| P1
  integ[Integration pipeline] -->|converts files via token API| P1
  P1 -->|LLM calls via aliases| GW[LiteLLM gateway]
  GW --> PROV[(LLM providers, EU processing)]
  P1 -->|evidence, eval results| P2[P2 Release Gate]
  P1 -->|traces| LF[Langfuse]
  P1 -->|metrics, logs| OBS[Prometheus / Loki / Grafana]
  GH[GitHub OIDC] -->|sign-in| P1
```

## 2. Containers (C4 level 2)
```mermaid
flowchart TB
  subgraph Browser
    UI[React SPA - onboarding routes]
  end
  subgraph VPS[EU VPS - Docker Compose]
    CADDY[Caddy - TLS, headers]
    API[onboarding-api - FastAPI]
    WK[onboarding-worker - procrastinate]
    PG[(PostgreSQL 16 + pgvector)]
    FS[(File volume - samples, UBL output)]
    GW[LiteLLM]
    LF[Langfuse]
  end
  UI --> CADDY --> API
  API --> PG
  API --> FS
  API -->|enqueue jobs| PG
  WK -->|dequeue| PG
  WK --> FS
  WK -->|draft, repair| GW
  GW --> LF
  WK -->|evidence| GATE[gate-api]
```

## 3. Components inside the worker
```mermaid
flowchart LR
  J[Job dispatcher] --> PR[Profiler]
  J --> DR[Draft agent]
  J --> CV[Conversion engine]
  J --> VA[Validators: XSD, EN16931, Peppol]
  J --> RC[Reconciler]
  J --> RP[Repair agent]
  DR --> CTX[Context builder + PII filter]
  CTX --> LLM[packages/llm client]
  DR --> BL[Baseline mapper]
  RP --> SB[Sandbox re-validation]
  SB --> CV
  SB --> VA
```

## 4. Main sequence: draft → validate → approve
```mermaid
sequenceDiagram
  actor S as Specialist
  participant UI
  participant API
  participant W as Worker
  participant L as LLM gateway
  participant V as Validators
  actor A as Approver
  S->>UI: Upload samples
  UI->>API: POST /files
  API->>W: enqueue profile
  W-->>API: profiles stored
  S->>UI: Draft mapping
  UI->>API: POST /mappings:draft
  API->>W: enqueue draft
  W->>W: baseline mapping
  W->>L: structured generation (aliases, budget key)
  L-->>W: MappingSpec JSON
  W->>W: schema + allow-list check (retry once)
  W->>V: convert + validate samples
  V-->>W: issues
  W-->>API: draft + results
  S->>UI: review, confirm critical terms, request repairs
  UI->>API: POST /repairs
  API->>W: repair job
  W->>L: repair suggestions
  W->>V: sandbox re-validate each patch
  W-->>API: verified suggestions
  S->>UI: accept patches, re-run
  A->>UI: Approve
  UI->>API: POST /mappings:approve
  API->>API: check gates, sign spec, write version + audit
  API->>GATE: push evidence (async)
```

## 5. Trust boundaries
| Boundary | Threat | Control |
|----------|--------|---------|
| Browser → API | Session theft, CSRF, IDOR | Secure cookies, CSRF token, object-level authz checks |
| Upload → parser | Malicious files (XXE, zip bombs, huge files) | defusedxml, size caps, XLSX unzip limits, timeouts |
| Data → LLM | Prompt injection, PII leakage | Delimited data, PII filter, schema-constrained output, no tools exposed to the model |
| LLM → system | Unsafe or wrong output | Schema + allow-list + validators + human approval |
| Converter API | Abuse, data exfiltration | Scoped tokens, rate limits, signed specs only |
| Worker → gateway | Key misuse, cost runaway | Virtual key per use case, budget, model allow-list |

## 6. Deployment view
Single EU VPS per environment (staging, production) running Compose; shared platform services from `infra/compose.base.yml`. Caddy routes `onboarding.<domain>` to the SPA and `/api/*` to the API. Postgres volume and file volume backed up nightly with restic. See `10-deployment-operations.md`.

## 7. Architectural decisions (ADRs to write in `adr/`)
| ADR | Decision |
|-----|----------|
| 0001 | Declarative mapping spec instead of generated code |
| 0002 | Postgres-backed jobs (procrastinate) instead of Redis/Celery |
| 0003 | Official validation artefacts executed in-process (subject to F0-S1) |
| 0004 | Single-pass constrained generation with deterministic tool steps, not autonomous agent loop |
| 0005 | Signed approved specs; converter refuses unsigned |
| 0006 | Baseline mapper doubles as fallback |

## 8. Scalability path (not built now)
Workers scale horizontally (procrastinate supports concurrency); file storage moves to S3-compatible object storage; validation pool sized by CPU; read replicas unnecessary at portfolio scale.
