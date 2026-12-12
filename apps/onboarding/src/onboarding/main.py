"""ASGI entry point for the P1 Onboarding Copilot API (`uvicorn onboarding.main:app`)."""

from portfolio_core.http import create_app

from onboarding import __version__

app = create_app("Onboarding Copilot", version=__version__)
