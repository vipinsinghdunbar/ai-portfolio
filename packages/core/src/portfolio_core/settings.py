"""Environment-driven settings shared by every service.

Configuration comes only from environment variables (and a local ``.env``), never from code.
Products subclass :class:`BaseServiceSettings` to add their own fields.
"""

from __future__ import annotations

from enum import StrEnum
from functools import lru_cache

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Environment(StrEnum):
    """Deployment environment of the running process."""

    LOCAL = "local"
    CI = "ci"
    STAGING = "staging"
    PRODUCTION = "production"


class DemoMode(StrEnum):
    """Whether live LLM calls are allowed (``live``) or only recorded responses (``replay``)."""

    REPLAY = "replay"
    LIVE = "live"


class BaseServiceSettings(BaseSettings):
    """Settings every service needs. Values are read from the environment or ``.env``."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", frozen=True)

    environment: Environment = Environment.LOCAL
    service_name: str = "portfolio"
    base_domain: str = "localhost"
    app_secret_key: SecretStr = Field(default=SecretStr("change-me-32-bytes-min-change-me!"))
    demo_mode: DemoMode = DemoMode.REPLAY
    database_url: str = "postgresql+psycopg://portfolio:change-me@localhost:5432/portfolio"
    log_level: str = "INFO"
    log_json: bool = True

    @field_validator("log_level")
    @classmethod
    def _upper_level(cls, value: str) -> str:
        level = value.upper()
        if level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError(f"unknown log level {value!r}")
        return level

    @property
    def is_deployed(self) -> bool:
        """True in staging and production, where weak defaults are not acceptable."""
        return self.environment in (Environment.STAGING, Environment.PRODUCTION)

    def check_deployable(self) -> None:
        """Raise ``ValueError`` if a deployed environment still uses unsafe defaults."""
        if not self.is_deployed:
            return
        secret = self.app_secret_key.get_secret_value()
        if len(secret) < 32 or secret.startswith("change-me"):
            raise ValueError("APP_SECRET_KEY must be set to a random value of at least 32 bytes")
        if "change-me" in self.database_url:
            raise ValueError("DATABASE_URL still contains the example password")


@lru_cache
def get_settings() -> BaseServiceSettings:
    """Return the process-wide base settings (cached)."""
    return BaseServiceSettings()
