"""Background jobs (procrastinate, Postgres-backed; technical design §1).

Worker: ``procrastinate --app=onboarding.jobs.app worker --queues=conversions,drafts``.
The API defers jobs through :func:`deferrer`, a synchronous copy of the same app.
Job state that users see lives in the domain tables (``conversion_run``, ``draft_run``); the
procrastinate tables only schedule work.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from portfolio_llm import Provider
from procrastinate import App, PsycopgConnector, SyncPsycopgConnector
from sqlalchemy import Engine
from sqlalchemy.engine import make_url

from onboarding.ai.draft import draft_provider
from onboarding.repository.db import make_engine
from onboarding.repository.storage import FileStorage, LocalFileStorage
from onboarding.settings import get_settings
from onboarding.validation import Validator

CONVERSIONS = "conversions"
DRAFTS = "drafts"


def conninfo(database_url: str) -> str:
    """libpq connection string from the SQLAlchemy URL."""
    return make_url(database_url).set(drivername="postgresql").render_as_string(hide_password=False)


app = App(connector=PsycopgConnector(conninfo=conninfo(get_settings().database_url)))


@dataclass
class Runtime:
    engine: Engine
    storage: FileStorage
    validator: Callable[[], Validator]
    provider: Callable[[], Provider] | None = None
    replay_root: Path | None = None

    def llm(self) -> Provider:
        """The draft model provider (replay by default; see ``draft_provider``)."""
        if self.provider is not None:
            return self.provider()
        return draft_provider(self.replay_root or get_settings().replay_root)


_runtime: Runtime | None = None


@cache
def validator_for(root: Path) -> Validator:
    """One validator per artefact directory and process (loading compiles the XSLT)."""
    return Validator(root)


def configure(runtime: Runtime | None) -> None:
    """Use explicit resources (the API's engine and storage, or test doubles); None resets."""
    global _runtime
    _runtime = runtime


def runtime() -> Runtime:
    global _runtime
    if _runtime is None:
        s = get_settings()
        _runtime = Runtime(
            make_engine(s.database_url),
            LocalFileStorage(s.storage_root),
            lambda: validator_for(s.validation_root),
        )
    return _runtime


@app.task(name="onboarding.convert", queue=CONVERSIONS)
def convert_run(run_id: str) -> None:
    from onboarding.service import conversions

    rt = runtime()
    conversions.execute(rt.engine, rt.storage, rt.validator, run_id)


@app.task(name="onboarding.draft", queue=DRAFTS)
def draft_run(run_id: str) -> None:
    from onboarding.service import drafts

    rt = runtime()
    drafts.execute(rt.engine, rt.llm, run_id)


@cache
def deferrer(database_url: str) -> App:
    """A synchronous, opened app for deferring from request handlers (tasks by name)."""
    sync = App(connector=SyncPsycopgConnector(conninfo=conninfo(database_url)))
    sync.open()
    return sync


def defer_conversion(database_url: str, run_id: str) -> int:
    """Queue the conversion job for ``run_id``; returns the procrastinate job id."""
    task = deferrer(database_url).configure_task(convert_run.name, queue=CONVERSIONS)
    return task.defer(run_id=run_id)


def defer_draft(database_url: str, run_id: str) -> int:
    """Queue the draft job for ``run_id``; returns the procrastinate job id."""
    task = deferrer(database_url).configure_task(draft_run.name, queue=DRAFTS)
    return task.defer(run_id=run_id)


__all__ = [
    "CONVERSIONS",
    "DRAFTS",
    "Runtime",
    "app",
    "configure",
    "convert_run",
    "defer_conversion",
    "defer_draft",
    "deferrer",
    "draft_run",
    "runtime",
]
