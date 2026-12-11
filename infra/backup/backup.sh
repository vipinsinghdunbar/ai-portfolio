#!/usr/bin/env bash
# Nightly backup: pg_dump each database, encrypt and push with restic. Run by cron on the host.
set -euo pipefail
: "${RESTIC_REPOSITORY:?}" "${RESTIC_PASSWORD:?}"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
OUT=/var/backups/portfolio/$STAMP
mkdir -p "$OUT"
for db in onboarding gate planner litellm langfuse; do
  docker compose -f /opt/portfolio/infra/compose.base.yml exec -T postgres \
    pg_dump -U "$POSTGRES_USER" -Fc "$db" > "$OUT/$db.dump"
done
restic backup "$OUT" --tag nightly
restic forget --keep-daily 7 --keep-weekly 4 --keep-monthly 6 --prune
rm -rf "$OUT"
echo "backup ok $STAMP"
