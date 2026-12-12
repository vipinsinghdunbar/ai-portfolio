"""Content-addressed storage for raw sample files (bytes never go in the database)."""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path
from typing import Protocol

_SHA = re.compile(r"^[0-9a-f]{64}$")


class FileStorage(Protocol):
    """Where raw uploads live. Keys are derived from the SHA-256, so equal files share one."""

    def put(self, sha256: str, data: bytes) -> str: ...

    def get(self, key: str) -> bytes: ...


class LocalFileStorage:
    """Files under ``root`` as ``<sha[:2]>/<sha>``; written atomically (temp file + rename)."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def _path(self, key: str) -> Path:
        prefix, _, sha = key.partition("/")
        if not _SHA.match(sha) or prefix != sha[:2]:
            raise ValueError(f"invalid storage key {key!r}")
        return self.root / prefix / sha

    def put(self, sha256: str, data: bytes) -> str:
        key = f"{sha256[:2]}/{sha256}"
        path = self._path(key)
        if path.exists():
            return key
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".upload-")
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(data)
            os.replace(tmp, path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise
        return key

    def get(self, key: str) -> bytes:
        return self._path(key).read_bytes()
