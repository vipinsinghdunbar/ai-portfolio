"""F0-2: settings read from the environment and refuse unsafe defaults when deployed."""

import pytest
from portfolio_core.settings import BaseServiceSettings, DemoMode, Environment, get_settings


def test_defaults_are_local_and_replay(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.delenv("DEMO_MODE", raising=False)
    s = BaseServiceSettings(_env_file=None)
    assert s.environment is Environment.LOCAL
    assert s.demo_mode is DemoMode.REPLAY
    assert not s.is_deployed
    s.check_deployable()  # local: weak defaults allowed


def test_reads_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENVIRONMENT", "staging")
    monkeypatch.setenv("LOG_LEVEL", "debug")
    s = BaseServiceSettings(_env_file=None)
    assert s.environment is Environment.STAGING
    assert s.log_level == "DEBUG"


def test_rejects_unknown_log_level(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOG_LEVEL", "loud")
    with pytest.raises(ValueError, match="log level"):
        BaseServiceSettings(_env_file=None)


def test_deployed_rejects_example_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.delenv("APP_SECRET_KEY", raising=False)
    s = BaseServiceSettings(_env_file=None)
    with pytest.raises(ValueError, match="APP_SECRET_KEY"):
        s.check_deployable()


def test_deployed_rejects_example_db_password(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("APP_SECRET_KEY", "x" * 40)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    s = BaseServiceSettings(_env_file=None)
    with pytest.raises(ValueError, match="DATABASE_URL"):
        s.check_deployable()


def test_deployed_accepts_real_values(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("APP_SECRET_KEY", "x" * 40)
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://app:s3cret@db:5432/app")
    BaseServiceSettings(_env_file=None).check_deployable()


def test_get_settings_is_cached() -> None:
    assert get_settings() is get_settings()
