"""Skeleton smoke test: the package imports and exposes a version (F0-1)."""

import portfolio_core


def test_package_has_version() -> None:
    assert portfolio_core.__version__ == "0.0.0"
