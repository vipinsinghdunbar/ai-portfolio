"""The pinned validation artefact versions (``artefacts/VERSION.json``)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

MANIFEST_PATH = Path(__file__).parent / "artefacts" / "VERSION.json"


def manifest() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    return data
