"""UTC time helpers. Timestamps are timezone-aware UTC and serialised as ISO 8601."""

from __future__ import annotations

from datetime import UTC, datetime


def utcnow() -> datetime:
    """Return the current time as a timezone-aware UTC datetime."""
    return datetime.now(UTC)


def to_iso(value: datetime) -> str:
    """Serialise a datetime as ISO 8601 UTC with a ``Z`` suffix.

    Naive datetimes are rejected rather than guessed.
    """
    if value.tzinfo is None:
        raise ValueError("naive datetime; use timezone-aware UTC values")
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def parse_iso(text: str) -> datetime:
    """Parse an ISO 8601 timestamp that carries a timezone and return it in UTC."""
    value = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if value.tzinfo is None:
        raise ValueError("timestamp has no timezone")
    return value.astimezone(UTC)
