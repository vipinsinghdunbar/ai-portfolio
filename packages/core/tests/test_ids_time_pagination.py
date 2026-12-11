"""F0-2: ULIDs, UTC time helpers and pagination."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone

import pytest
from portfolio_core.ids import is_valid_id, new_id
from portfolio_core.pagination import PageParams, paginate
from portfolio_core.timeutil import parse_iso, to_iso, utcnow


def test_new_id_is_valid_unique_and_sortable() -> None:
    ids = [new_id() for _ in range(200)]
    assert all(is_valid_id(i) for i in ids)
    assert len(set(ids)) == 200
    assert ids[0][:10] <= ids[-1][:10]  # timestamp prefix is monotonic


@pytest.mark.parametrize("value", ["", "short", "U" * 26, "0" * 27])
def test_is_valid_id_rejects_garbage(value: str) -> None:
    assert not is_valid_id(value)


def test_utcnow_is_aware_utc() -> None:
    assert utcnow().tzinfo is UTC


def test_iso_round_trip_normalises_to_utc() -> None:
    cet = timezone(timedelta(hours=1))
    value = datetime(2026, 12, 11, 15, 0, tzinfo=cet)
    text = to_iso(value)
    assert text == "2026-12-11T14:00:00Z"
    assert parse_iso(text) == value


def test_naive_datetimes_rejected() -> None:
    with pytest.raises(ValueError, match="naive"):
        to_iso(datetime(2026, 1, 1))
    with pytest.raises(ValueError, match="timezone"):
        parse_iso("2026-01-01T00:00:00")


@dataclass
class Row:
    id: str


def test_paginate_signals_next_page_with_extra_row() -> None:
    rows = [Row(id=f"r{i}") for i in range(4)]
    page = paginate(rows, PageParams(limit=3))
    assert [r.id for r in page.items] == ["r0", "r1", "r2"]
    assert page.next_cursor == "r2"


def test_paginate_last_page_and_dict_rows() -> None:
    page = paginate([{"id": "a"}, {"id": "b"}], PageParams(limit=5))
    assert page.next_cursor is None
    assert len(page.items) == 2
    assert paginate([{"id": "a"}, {"id": "b"}], PageParams(limit=1)).next_cursor == "a"


def test_page_params_limits() -> None:
    with pytest.raises(ValueError, match="greater than or equal"):
        PageParams(limit=0)
    with pytest.raises(ValueError, match="less than or equal"):
        PageParams(limit=1000)
