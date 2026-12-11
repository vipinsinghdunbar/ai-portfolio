# P2 Release Gate — 10 Deployment and operations guide

Shares environments, server baseline, CI/CD, backup and rollback with P1 (see `../p1-onboarding-copilot/10-deployment-operations.md`). Only P2-specific items are listed here.

## 1. Components
`gate-api`, `gate-worker` (sync every 15 min, judge runs, pack builds, retention daily 03:00 UTC), console routes in `web`, LiteLLM (platform), the `aigate` package and `aigate-action` image.

## 2. Releases
| Artefact | Versioning | Release path |
|---------|-----------|--------------|
| Console + API | `p2-vX.Y.Z` tags | Same as P1 (staging on main, production on tag with approval) |
| `aigate` CLI | SemVer, independent | GitHub release; PyPI publish after Vipin approves (publishing is an escalation) |
| `aigate-action` | `v1`, `v1.x.y` tags; image digest pinned | GitHub release; marketplace listing optional (escalation) |
Breaking changes to policy schema require a major version and a migration note.

## 3. Configuration
`LITELLM_URL`, `LITELLM_MASTER_KEY` (gate only), `GATE_SYNC_INTERVAL_MIN=15`, `GATE_RETENTION_DEFAULT_DAYS`, `GATE_PACK_STORAGE`, `GATE_JUDGE_ENABLED=false` until calibrated.

## 4. Monitoring and alerts
| Signal | Alert |
|-------|-------|
| `p2_sync_lag_seconds` | > 3600 |
| Budget usage per key | 80% (warning), 100% (critical) |
| Chain verification (daily job) | any break → critical |
| Decision recording failures from CI | > 3 per day |
| Overrides | each override emails Vipin (information) |

## 5. Runbooks
| Situation | Steps |
|----------|-------|
| Chain break detected | Freeze overrides (flag), export affected records, compare with backups to locate change, restore from backup if tampering, write incident |
| LiteLLM upgrade | Read release notes; run admin-client contract tests against new version in staging; update pinned version |
| CI cannot reach server | Gate still decides offline; re-record later with `aigate record --from eval-out/` |
| Budget raise request | Admin raises in console; audit event; decision log entry if above portfolio cost envelope |

## 6. Costs
No dedicated infrastructure; judge calls ≈ €0–10/month (budgeted key `p2-judge`).

## 7. Handover
Include: policy authoring guide (`docs/products/p2-release-gate/policy-guide.md`, to be written with G5), Action README, evaluator contract fixtures, runbooks.
