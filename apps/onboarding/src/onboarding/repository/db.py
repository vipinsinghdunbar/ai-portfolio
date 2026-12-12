"""Engine creation for the onboarding database."""

from __future__ import annotations

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError


def make_engine(url: str) -> Engine:
    """Create the SQLAlchemy engine (pool pre-ping on, so restarts of Postgres are survived)."""
    return create_engine(url, pool_pre_ping=True)


def ping(engine: Engine) -> bool:
    """Readiness check: True when ``SELECT 1`` succeeds."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except (SQLAlchemyError, OSError):
        return False
    return True
