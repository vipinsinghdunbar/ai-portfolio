"""Test support: a throwaway Postgres schema migrated to head with Alembic."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from alembic import command
from alembic.config import Config
from portfolio_core.ids import new_id
from sqlalchemy import Engine, create_engine, text

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"


def alembic_config() -> Config:
    return Config(str(ALEMBIC_INI))


@contextmanager
def migrated_schema(url: str) -> Iterator[Engine]:
    """Yield an engine whose search_path is a new schema at Alembic head; drop it afterwards."""
    admin = create_engine(url)
    schema = f"onb_test_{new_id().lower()}"
    with admin.begin() as conn:
        conn.execute(text(f'create schema "{schema}"'))
    engine = create_engine(url, connect_args={"options": f"-csearch_path={schema}"})
    try:
        cfg = alembic_config()
        with engine.begin() as conn:
            cfg.attributes["connection"] = conn
            command.upgrade(cfg, "head")
        yield engine
    finally:
        engine.dispose()
        with admin.begin() as conn:
            conn.execute(text(f'drop schema "{schema}" cascade'))
        admin.dispose()
