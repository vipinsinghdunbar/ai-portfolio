"""Decimal helpers. Amounts never use floats; rounding is explicit ROUND_HALF_UP."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

TWO_PLACES = Decimal("0.01")


def quantize(value: Decimal, places: int = 2) -> Decimal:
    """Round ``value`` to ``places`` decimals, half up (the EN 16931 convention for amounts)."""
    return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def money(value: Decimal) -> Decimal:
    """Round to two decimals, half up."""
    return quantize(value, 2)
