#!/usr/bin/env bash
# Pull images for a commit, run migrations, restart, health-check; roll back on failure.
set -euo pipefail
SHA="$1"
cd /opt/portfolio
PREV=$(cat .deployed_sha 2>/dev/null || echo "")
export IMAGE_TAG="$SHA"
COMPOSE="docker compose -f infra/compose.base.yml -f infra/compose.apps.yml -f infra/compose.prod.yml --env-file .env"
./infra/backup/backup.sh
$COMPOSE pull
$COMPOSE run --rm onboarding-api alembic upgrade head
$COMPOSE run --rm gate-api alembic upgrade head
$COMPOSE run --rm planner-api alembic upgrade head
$COMPOSE up -d
for svc in onboarding-api gate-api planner-api; do
  for i in $(seq 1 20); do
    if $COMPOSE exec -T "$svc" curl -fsS http://localhost:8000/readyz >/dev/null; then break; fi
    sleep 3
    if [ "$i" = 20 ]; then
      echo "Health check failed for $svc; rolling back to $PREV"
      [ -n "$PREV" ] && IMAGE_TAG="$PREV" $COMPOSE up -d
      exit 1
    fi
  done
done
echo "$SHA" > .deployed_sha
echo "deployed $SHA"
