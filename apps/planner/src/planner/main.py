"""ASGI entry point for the P3 Risk Planner API (`uvicorn planner.main:app`)."""

from portfolio_core.http import create_app

from planner import __version__

app = create_app("Risk Planner", version=__version__)
