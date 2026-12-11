.PHONY: setup up down logs lint test test-p1 test-p2 test-p3 eval-p1 eval-p2 eval-p3 gate-p1 gate-p2 gate-p3 migrate seed security

COMPOSE = docker compose -f infra/compose.base.yml -f infra/compose.apps.yml --env-file .env

setup:
	uv sync --all-packages
	cd web && pnpm install
	uv run pre-commit install

up:
	$(COMPOSE) up -d --build

down:
	$(COMPOSE) down

logs:
	$(COMPOSE) logs -f --tail=100

lint:
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy packages apps
	cd web && pnpm lint && pnpm typecheck

test:
	uv run pytest -m "not e2e and not eval" --cov --cov-report=term-missing
	cd web && pnpm test

test-p1:
	uv run pytest apps/onboarding packages -m "not e2e and not eval"
test-p2:
	uv run pytest apps/gate packages -m "not e2e and not eval"
test-p3:
	uv run pytest apps/planner packages -m "not e2e and not eval"

migrate:
	$(COMPOSE) run --rm onboarding-api alembic upgrade head
	$(COMPOSE) run --rm gate-api alembic upgrade head
	$(COMPOSE) run --rm planner-api alembic upgrade head

seed:
	$(COMPOSE) run --rm onboarding-api python -m onboarding.seed
	$(COMPOSE) run --rm gate-api python -m gate.seed
	$(COMPOSE) run --rm planner-api python -m planner.seed

eval-p1:
	uv run aigate eval --use-case p1-mapping --split dev
eval-p2:
	uv run aigate eval --use-case p2-judge --split dev
eval-p3:
	uv run aigate eval --use-case p3-rul --split test

gate-p1:
	uv run aigate check --use-case p1-mapping --policy policies/p1-mapping.yaml
gate-p2:
	uv run aigate check --use-case p2-judge --policy policies/p2-judge.yaml
gate-p3:
	uv run aigate check --use-case p3-rul --policy policies/p3-rul.yaml

security:
	uv run pip-audit
	cd web && pnpm audit --prod
	gitleaks detect --no-banner
