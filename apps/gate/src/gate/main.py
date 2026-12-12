"""ASGI entry point for the P2 Release Gate API (`uvicorn gate.main:app`)."""

from portfolio_core.http import create_app

from gate import __version__

app = create_app("Release Gate", version=__version__)
