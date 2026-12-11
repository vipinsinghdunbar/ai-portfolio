"""Skeleton smoke test: the package imports and exposes a version (F0-1)."""

import portfolio_evidence


def test_package_has_version() -> None:
    assert portfolio_evidence.__version__ == "0.0.0"
