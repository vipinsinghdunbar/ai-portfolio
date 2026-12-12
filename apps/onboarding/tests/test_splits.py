"""Splits by layout template (P1-D4)."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import pytest
from onboarding.synthetic import TEMPLATES
from onboarding.synthetic.splits import SPLIT_OF, write_eval_datasets
from portfolio_core.errors import PolicyDenied
from portfolio_evalkit import Split, load_jsonl


def test_every_template_has_exactly_one_split() -> None:
    assert set(SPLIT_OF) == {t.id for t in TEMPLATES}
    counts = Counter(SPLIT_OF.values())
    assert counts[Split.DEV] > counts[Split.TEST] >= counts[Split.HELDOUT] >= 3


def test_test_and_heldout_cover_unseen_variety() -> None:
    by_id = {t.id: t for t in TEMPLATES}
    for split in (Split.TEST, Split.HELDOUT):
        ts = [by_id[i] for i, s in SPLIT_OF.items() if s is split]
        assert len({t.fmt for t in ts}) >= 2, split
        assert len({t.family for t in ts}) >= 3, split


def test_written_datasets_split_by_layout(tmp_path: Path) -> None:
    eval_root, heldout_root = tmp_path / "eval", tmp_path / "heldout"
    counts = write_eval_datasets(eval_root, heldout_root, seed=3, files=2, invoices=2)
    assert sum(counts.values()) == 2 * len(TEMPLATES)
    dev = load_jsonl(eval_root / "dev.jsonl", [Split.DEV])
    test = load_jsonl(eval_root / "test.jsonl", [Split.TEST])
    layouts = {Split.DEV: {i.input["template_id"] for i in dev},
               Split.TEST: {i.input["template_id"] for i in test}}  # fmt: skip
    assert not layouts[Split.DEV] & layouts[Split.TEST]  # no layout in two splits
    assert all(i.labels_status.value == "draft" and i.synthetic for i in dev + test)
    for item in dev:
        assert (eval_root / item.input["file"]).exists()
    # held-out lives outside the eval root and needs an explicit, logged purpose
    assert not (eval_root / "heldout.jsonl").exists()
    with pytest.raises(PolicyDenied):
        load_jsonl(heldout_root / "heldout.jsonl", [Split.HELDOUT])
    held = load_jsonl(
        heldout_root / "heldout.jsonl", [Split.HELDOUT], allow_heldout=True, purpose="test"
    )
    assert {i.input["template_id"] for i in held}.isdisjoint(layouts[Split.DEV])
