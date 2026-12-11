# P2 Release Gate — 04 System architecture

## 1. Context
```mermaid
flowchart LR
  ENG[Engineer / CI] -->|aigate check, results| GATE[P2 Release Gate]
  OWN[AI product owner] --> GATE
  REV[Risk reviewer] -->|register, packs| GATE
  PLAT[Platform lead] -->|keys, budgets| GATE
  GATE -->|admin API: keys, spend| GW[LiteLLM gateway]
  P1[P1 Onboarding] -->|LLM traffic| GW
  P1 -->|results, events| GATE
  P3[P3 Planner] -->|results, drift incidents| GATE
  EXT[External repo] -->|aigate-action| GATE
```

## 2. Containers
```mermaid
flowchart TB
  subgraph CI[GitHub Actions]
    EK[evalkit run] --> AG[aigate check - offline]
  end
  subgraph VPS
    API[gate-api]
    WK[gate-worker: sync, judge, packs, retention]
    PG[(PostgreSQL gate DB)]
    FS[(Files: result items, packs)]
    GW[LiteLLM]
  end
  AG -->|POST results + decision| API
  API --> PG
  API --> FS
  WK --> PG
  WK -->|spend logs, keys| GW
  WK -->|judge calls| GW
  UI[React console] --> API
```

## 3. Gate sequence in CI
```mermaid
sequenceDiagram
  participant PR as Pull request
  participant CI as eval-gate.yml
  participant EK as evalkit
  participant AG as aigate
  participant API as gate-api
  PR->>CI: AI path changed
  CI->>EK: run evaluation (test split)
  EK-->>CI: results bundle
  CI->>AG: check --policy (base-branch policy)
  AG->>AG: evaluate rules offline
  AG-->>PR: comment with rule table
  AG->>API: POST results + decision
  API->>API: re-evaluate, hash-chain, store
  API-->>AG: decision id or 409 mismatch
  AG-->>CI: exit 0 (pass) or 1 (fail)
```

## 4. Trust boundaries and controls
| Boundary | Threat | Control |
|---------|--------|---------|
| CI → API | Forged results or decisions | Scoped tokens per use case; server re-evaluation; base-branch policy; CODEOWNERS on `policies/` |
| Console → API | Unauthorised overrides | Approver role, re-auth, reason + expiry, audit |
| API → LiteLLM admin | Master key exposure | Master key only in gate-worker/gate-api env; never sent to browser; keys displayed once |
| DB tampering | Altered decisions | Append-only grants + hash chain verification |
| Evidence packs | Misleading packs | Generated from stored records only; manifest hashes |

## 5. ADRs
| ADR | Decision |
|-----|----------|
| 0001 | Own YAML policy evaluator, OPA as future backend |
| 0002 | Offline-first CLI; server optional |
| 0003 | Server re-evaluates every decision |
| 0004 | Hash chain per use case for evidence integrity |
| 0005 | Value kinds are distinct types and never summed |
| 0006 | Judge gating requires current calibration |
