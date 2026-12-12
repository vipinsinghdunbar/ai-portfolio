"""Alembic environment: the URL comes from ``DATABASE_URL`` (or an engine passed by tests)."""

from __future__ import annotations

from alembic import context
from onboarding.repository.db import make_engine
from onboarding.repository.schema import metadata
from onboarding.settings import OnboardingSettings
from sqlalchemy import Connection, Engine


def _run(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=metadata)
    with context.begin_transaction():
        context.run_migrations()


given = context.config.attributes.get("connection")
if isinstance(given, Connection):
    _run(given)
else:
    engine: Engine = make_engine(OnboardingSettings().database_url)
    with engine.connect() as conn:
        _run(conn)
