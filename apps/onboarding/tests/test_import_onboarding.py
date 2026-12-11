"""Skeleton smoke test: the package imports and exposes a version (F0-1)."""

import onboarding


def test_package_has_version() -> None:
    assert onboarding.__version__ == "0.0.0"
