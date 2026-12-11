"""Skeleton smoke test: the package imports and exposes a version (F0-1)."""

import gate


def test_package_has_version() -> None:
    assert gate.__version__ == "0.0.0"
