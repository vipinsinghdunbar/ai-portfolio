"""Settings for the P1 Onboarding Copilot API (environment only; see `.env.example`)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from portfolio_core.settings import BaseServiceSettings
from pydantic import SecretStr


class OnboardingSettings(BaseServiceSettings):
    """P1 settings on top of the shared service settings."""

    service_name: str = "onboarding"
    auth_roles: str = ""
    allow_anonymous_demo: bool = True
    github_client_id: str = ""
    github_client_secret: SecretStr = SecretStr("")
    allowed_github_logins: str = ""
    eval_root: Path = Path("data/eval/p1")
    heldout_root: Path = Path("data/heldout/p1")
    storage_root: Path = Path("data/uploads")
    validation_root: Path = Path("data/validation")
    replay_root: Path = Path("data/replays")
    """Recorded LLM responses: read in ``DEMO_MODE=replay``, written in live mode."""
    """Pinned validation artefacts (``python -m onboarding.validation.fetch``)."""


@lru_cache
def get_settings() -> OnboardingSettings:
    """Process-wide settings (cached)."""
    return OnboardingSettings()
