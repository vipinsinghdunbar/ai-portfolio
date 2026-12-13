"""ASGI entry point for the P1 Onboarding Copilot API (`uvicorn onboarding.main:app`)."""

from __future__ import annotations

import asyncio

from fastapi import FastAPI
from portfolio_auth import (
    AuthContext,
    ReplayModeMiddleware,
    Role,
    SqlRoleStore,
    SqlTokenStore,
    StaticRoleStore,
    TokenService,
)
from portfolio_auth.github import auth_router, github_oauth, parse_allowed_logins
from portfolio_core.http import create_app
from portfolio_core.settings import DemoMode
from sqlalchemy import Engine
from starlette.middleware.sessions import SessionMiddleware

from onboarding import __version__, jobs
from onboarding.api import conversions, files, labels, me, onboardings
from onboarding.repository.db import make_engine, ping
from onboarding.repository.schema import api_token, role_assignment
from onboarding.repository.storage import FileStorage, LocalFileStorage
from onboarding.settings import OnboardingSettings, get_settings


class CombinedRoleStore:
    """Roles from ``AUTH_ROLES`` and the ``role_assignment`` table; the higher one wins."""

    def __init__(self, static: StaticRoleStore, sql: SqlRoleStore) -> None:
        self._static, self._sql = static, sql

    def roles_for(self, user_id: str) -> dict[str, Role]:
        out = self._static.roles_for(user_id)
        for product, role in self._sql.roles_for(user_id).items():
            out[product] = max(role, out.get(product, role))
        return out


def build_app(
    settings: OnboardingSettings,
    engine: Engine | None = None,
    storage: FileStorage | None = None,
) -> FastAPI:
    """Create the API: health, auth, and the P1 routers."""
    settings.check_deployable()
    engine = engine or make_engine(settings.database_url)

    async def database() -> bool:
        return await asyncio.to_thread(ping, engine)

    app = create_app("Onboarding Copilot", readiness={"database": database}, version=__version__)
    app.state.engine = engine
    app.state.storage = storage or LocalFileStorage(settings.storage_root)
    app.state.settings = settings
    app.state.auth = AuthContext(
        TokenService(SqlTokenStore(engine, api_token)),
        CombinedRoleStore(
            StaticRoleStore.from_spec(settings.auth_roles), SqlRoleStore(engine, role_assignment)
        ),
        allow_anonymous_demo=settings.allow_anonymous_demo,
    )
    app.add_middleware(
        ReplayModeMiddleware,
        enabled=settings.demo_mode is DemoMode.REPLAY,
        live_llm_prefixes=(),
    )
    app.add_middleware(
        SessionMiddleware,
        secret_key=settings.app_secret_key.get_secret_value(),
        https_only=settings.is_deployed,
        same_site="lax",
    )
    if settings.github_client_id:
        oauth = github_oauth(
            settings.github_client_id, settings.github_client_secret.get_secret_value()
        )
        app.include_router(auth_router(oauth, parse_allowed_logins(settings.allowed_github_logins)))
    app.include_router(me.router)
    app.include_router(onboardings.router)
    app.include_router(files.router)
    app.include_router(labels.router)
    app.include_router(conversions.router)
    jobs.configure(
        jobs.Runtime(
            engine,
            app.state.storage,
            lambda: jobs.validator_for(settings.validation_root),
            replay_root=settings.replay_root,
        )
    )

    def defer_conversion(run_id: str) -> None:
        jobs.deferrer(settings.database_url).configure_task(jobs.convert_run.name).defer(
            run_id=run_id
        )

    def defer_draft(run_id: str) -> None:
        jobs.deferrer(settings.database_url).configure_task(jobs.draft_run.name).defer(
            run_id=run_id
        )

    app.state.defer_conversion = defer_conversion
    app.state.defer_draft = defer_draft
    return app


app = build_app(get_settings())
