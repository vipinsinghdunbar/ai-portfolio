# P1 Onboarding Copilot — 10 Deployment and operations guide

## 1. Environments
| Environment | Purpose | Host | Data | LLM | Deploy trigger |
|------------|---------|------|------|-----|----------------|
| local | Development | Developer machine, `make up` | Seeded synthetic | Stub or replay; live optional with personal key | manual |
| ci | Tests | GitHub Actions | Fixtures | Stub/replay; live only in `eval-gate` with CI key | every PR |
| staging | Integration, demos to reviewers | EU VPS #1 | Seeded synthetic | Live with low budget; replay for public routes | merge to `main` |
| production | Public portfolio demo | EU VPS #2 | Seeded synthetic + visitor sessions in replay | Replay for anonymous; live for signed-in allow-listed users | tag `p1-vX.Y.Z` + manual approval |

## 2. Server baseline (both VPS)
Ubuntu LTS, SSH keys only, root login disabled, `ufw` (22 from admin IP, 80, 443), `fail2ban`, unattended security upgrades, Docker Engine + Compose plugin, user `deploy` in `docker` group, `/opt/portfolio` checkout, `.env` mode 0600, cron for `infra/backup/backup.sh` at 02:30 UTC, Node exporter for host metrics.

## 3. CI/CD pipeline
1. PR → `ci.yml` (lint, types, tests, security) and `eval-gate.yml` (if AI paths changed).
2. Merge to `main` → `deploy.yml`: build images (tag = commit SHA), Trivy scan, deploy to staging via `infra/deploy.sh` (backup → pull → migrate → up → health check → automatic rollback on failure), run smoke suite.
3. Tag `p1-vX.Y.Z` → same images promoted to production after GitHub environment approval by Vipin (`/release-check` output attached to the approval request).

## 4. Database migrations
Alembic, one migration per change, reviewed in PR. Rules: additive first (expand), backfill, then remove in a later release (contract). Every migration has a downgrade or a documented restore path. `deploy.sh` takes a backup before migrating.

## 5. Configuration and secrets
All configuration via environment variables (`.env.example` is the reference). Secrets only in server `.env` and GitHub environment secrets. Rotation: LLM keys and `APP_SECRET_KEY` every 6 months or on suspicion; spec-signing key rotation supports two active keys (key ID in signature).

## 6. Observability
| Signal | Where | Alert |
|-------|-------|-------|
| API errors 5xx rate | Prometheus → Grafana | > 2% over 10 min |
| Job failures | `p1_jobs_total{status="failed"}` | > 5 in 30 min |
| Job duration p95 | histogram | draft > 120 s |
| LLM cost | LiteLLM spend + `p1_ai_cost_eur_total` | 80% of monthly budget |
| Schema retry rate | `p1_ai_schema_retry_total` | > 20% of drafts in a day |
| Disk usage | node exporter | > 80% |
| Backups | backup script exit status pushed to Prometheus pushgateway or cron mail | missing for 26 h |
| Exceptions | GlitchTip | new issue |
Alerts route to Vipin's email (Grafana contact point). Dashboards provisioned from `infra/observability/grafana/`.

## 7. Logging
structlog JSON to stdout → Docker → Loki (promtail). Retention 14 days. Fields: ts, level, service, request_id, user_id, route, status, duration_ms, onboarding_id, job_id. No file contents or prompts.

## 8. Backup and recovery
Nightly pg_dump of `onboarding` DB and tar of the file volume, encrypted with restic to EU object storage; retention 7 daily, 4 weekly, 6 monthly. RPO 24 h, RTO 1 h. Monthly restore drill (`infra/backup/restore-drill.md`).

## 9. Rollback
- Application: redeploy previous SHA (`deploy.sh <prev_sha>`), automatic on failed health checks.
- Database: forward-fix preferred; if needed, restore from pre-deploy backup.
- AI behaviour: revert prompt version or model alias (config) and redeploy; feature flag `p1.live_llm=false` forces replay/baseline.

## 10. Runbooks
| Situation | Steps |
|----------|-------|
| LLM provider down | Check LiteLLM logs; fallback alias should engage; if both down, set `p1.live_llm=false`; users get baseline drafts; post status note |
| Budget exhausted | Gateway returns 429/budget errors; jobs move to `waiting_retry`; decide in `QUESTIONS.md` whether to raise budget |
| Validator artefact update | New OpenPeppol release: add as new pinned version, run validator agreement tests, re-run evaluation, release as minor version; never replace in place |
| Suspected data leak | Revoke tokens, rotate keys, snapshot logs, open S1 incident in P2 |
| Disk full | Prune Docker images, check file volume retention job, expand volume |

## 11. Operating costs (estimate, verify prices)
| Item | Monthly |
|------|---------|
| Share of staging VPS | €4–7 |
| Share of production VPS | €4–7 |
| LLM (budget cap) | ≤ €25 |
| Object storage for backups | ≤ €2 |
| **P1 share** | **≈ €10–40** |

## 12. Handover
`README.md` in `apps/onboarding/` must let a new engineer run, test and deploy P1 within one hour. Handover pack: this guide, architecture, ADRs, runbooks, `project-state/` files, access list (who has which secrets), and a 20-minute recorded walkthrough.
