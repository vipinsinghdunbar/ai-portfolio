"""ULID identifiers. All entity IDs in the portfolio are ULIDs (sortable, 26 characters)."""

from __future__ import annotations

from ulid import ULID


def new_id() -> str:
    """Return a new ULID as a 26-character Crockford base32 string."""
    return str(ULID())


def is_valid_id(value: str) -> bool:
    """Return True if ``value`` is a syntactically valid ULID string."""
    if len(value) != 26:
        return False
    try:
        ULID.from_str(value)
    except ValueError:
        return False
    return True
