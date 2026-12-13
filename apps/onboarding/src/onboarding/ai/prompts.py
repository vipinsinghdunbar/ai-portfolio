"""Versioned prompts from ``apps/onboarding/prompts/`` (front matter + body).

The version travels with every LLM request (gateway metadata, replay key, audit), so a changed
prompt never answers from an old recording and always shows up in the evaluation gate.
"""

from __future__ import annotations

import re
from functools import cache
from importlib import resources
from pathlib import Path

from pydantic import BaseModel

_FRONT = re.compile(r"\A---\n(?P<head>.*?)\n---\n(?P<body>.*)\Z", re.DOTALL)
_SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
_REPO_DIR = Path(__file__).resolve().parents[3] / "prompts"


class Prompt(BaseModel):
    """One prompt file."""

    id: str
    version: str
    use_case: str
    model: str
    text: str

    @property
    def ref(self) -> str:
        """``id@version``, the value recorded as prompt version."""
        return f"{self.id}@{self.version}"


def _read(name: str) -> str:
    path = _REPO_DIR / f"{name}.md"
    if path.is_file():
        return path.read_text(encoding="utf-8")
    return (resources.files("onboarding") / "prompts" / f"{name}.md").read_text(encoding="utf-8")


def parse_prompt(raw: str) -> Prompt:
    """Parse a prompt file; the front matter needs id, version (semver), use_case and model."""
    m = _FRONT.match(raw)
    if m is None:
        raise ValueError("prompt file needs a --- front matter block")
    head: dict[str, str] = {}
    for line in m.group("head").splitlines():
        key, sep, value = line.partition(":")
        if sep:
            head[key.strip()] = value.strip()
    missing = [k for k in ("id", "version", "use_case", "model") if not head.get(k)]
    if missing:
        raise ValueError(f"prompt front matter misses {', '.join(missing)}")
    if not _SEMVER.match(head["version"]):
        raise ValueError(f"prompt version {head['version']!r} is not MAJOR.MINOR.PATCH")
    return Prompt(
        id=head["id"],
        version=head["version"],
        use_case=head["use_case"],
        model=head["model"],
        text=m.group("body").strip() + "\n",
    )


@cache
def load_prompt(name: str) -> Prompt:
    """Load ``prompts/<name>.md``."""
    return parse_prompt(_read(name))


__all__ = ["Prompt", "load_prompt", "parse_prompt"]
