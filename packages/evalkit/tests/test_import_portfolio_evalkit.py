"""Skeleton smoke test: the package imports and exposes a version (F0-1)."""

import portfolio_evalkit


def test_package_has_version() -> None:
    assert portfolio_evalkit.__version__ == "0.0.0"
