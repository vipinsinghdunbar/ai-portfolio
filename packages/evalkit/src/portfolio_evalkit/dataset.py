"""Evaluation dataset format (JSONL) with label status and split guards.

One JSON object per line::

    {"id": "...", "input": {...}, "expected": {...}, "split": "dev|test|heldout",
     "labels_status": "draft|approved", "labeller": "vipin", "labelled_at": "2026-...Z",
     "synthetic": true}
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

from portfolio_core.errors import PolicyDenied, ValidationFailed
from portfolio_core.logging import get_logger
from pydantic import BaseModel, ConfigDict, model_validator


class Split(StrEnum):
    """Dataset split. ``heldout`` is never used for tuning (evaluation integrity rule 3)."""

    DEV = "dev"
    TEST = "test"
    HELDOUT = "heldout"


class LabelStatus(StrEnum):
    """Only ``approved`` labels count in headline metrics (evaluation integrity rule 2)."""

    DRAFT = "draft"
    APPROVED = "approved"


class EvalItem(BaseModel):
    """One evaluation item with its expected output and label provenance."""

    model_config = ConfigDict(frozen=True)

    id: str
    input: Any
    expected: Any
    split: Split
    labels_status: LabelStatus = LabelStatus.DRAFT
    labeller: str | None = None
    labelled_at: datetime | None = None
    synthetic: bool = False

    @model_validator(mode="after")
    def _approved_needs_provenance(self) -> EvalItem:
        if self.labels_status is LabelStatus.APPROVED and not (self.labeller and self.labelled_at):
            raise ValueError("approved labels need labeller and labelled_at")
        return self


def load_jsonl(
    path: Path,
    splits: Iterable[Split] = (Split.DEV,),
    *,
    allow_heldout: bool = False,
    purpose: str = "",
) -> list[EvalItem]:
    """Load items of the requested ``splits`` from a JSONL file.

    Reading ``heldout`` requires ``allow_heldout=True`` and a ``purpose``; every such read is
    logged as ``heldout_access`` so the access trail can be reviewed.
    """
    wanted = set(splits)
    if Split.HELDOUT in wanted:
        if not allow_heldout or not purpose:
            raise PolicyDenied("held-out split requires allow_heldout=True and a purpose")
        get_logger("evalkit.dataset").warning("heldout_access", path=str(path), purpose=purpose)
    items: list[EvalItem] = []
    seen: set[str] = set()
    with path.open(encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, start=1):
            if not line.strip():
                continue
            try:
                item = EvalItem.model_validate(json.loads(line))
            except (json.JSONDecodeError, ValueError) as exc:
                raise ValidationFailed(f"{path.name}:{lineno}: {exc}") from exc
            if item.id in seen:
                raise ValidationFailed(f"{path.name}:{lineno}: duplicate id {item.id!r}")
            seen.add(item.id)
            if item.split in wanted:
                items.append(item)
    return items


def dataset_sha256(path: Path) -> str:
    """Content hash of a dataset file, recorded in results bundles for reproducibility."""
    return hashlib.sha256(path.read_bytes()).hexdigest()
