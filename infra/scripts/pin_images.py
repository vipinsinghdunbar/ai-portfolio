#!/usr/bin/env python3
"""Pin third-party container images in the Compose files to digests (F0-9, D-0011).

    python infra/scripts/pin_images.py --check   # exit 1 if an image is not tag@sha256-pinned
    python infra/scripts/pin_images.py --write   # resolve tags and rewrite image lines

Each image keeps its human-readable tag next to the digest: ``repo:1.2.3@sha256:...``.
Images built from this repo (``${...}`` placeholders) are skipped. Standard library only,
anonymous registry tokens only (Docker Hub, GHCR, cgr.dev).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FILES = [
    ROOT / "infra/compose.base.yml",
    ROOT / "infra/compose.apps.yml",
    *sorted(ROOT.glob("apps/*/Dockerfile")),
]
# Compose ``image:`` lines and Dockerfile ``FROM`` / ``COPY --from=`` references.
IMAGE_LINE = re.compile(
    r"^(?P<pre>\s*image:\s*|FROM\s+|COPY\s+--from=)(?P<ref>[^\s#]+:[^\s#]+)(?P<post>.*)$"
)
PINNED = re.compile(r"^[^@\s]+:[^@\s]+@sha256:[0-9a-f]{64}$")
ACCEPT = ",".join(
    [
        "application/vnd.oci.image.index.v1+json",
        "application/vnd.docker.distribution.manifest.list.v2+json",
        "application/vnd.docker.distribution.manifest.v2+json",
        "application/vnd.oci.image.manifest.v1+json",
    ]
)
TOKEN_URL = {
    "registry-1.docker.io": "https://auth.docker.io/token?service=registry.docker.io&scope=repository:{repo}:pull",
    "ghcr.io": "https://ghcr.io/token?scope=repository:{repo}:pull",
    "cgr.dev": "https://cgr.dev/token?scope=repository:{repo}:pull",
}


def split(ref: str) -> tuple[str, str, str]:
    """``name:tag[@digest]`` → (registry, repository, tag)."""
    name_tag = ref.split("@", 1)[0]
    name, tag = name_tag.rsplit(":", 1)
    first = name.split("/", 1)[0]
    if "/" in name and ("." in first or ":" in first):
        registry, repo = name.split("/", 1)
    else:
        registry, repo = "registry-1.docker.io", name if "/" in name else f"library/{name}"
    return registry, repo, tag


def resolve(ref: str, attempts: int = 5) -> str:
    """Return the current digest of the tag in ``ref`` (retries on HTTP 429)."""
    for i in range(attempts):
        try:
            return _resolve_once(ref)
        except urllib.error.HTTPError as exc:
            if exc.code != 429 or i == attempts - 1:
                raise
            time.sleep(int(exc.headers.get("Retry-After") or 2 ** (i + 2)))
    raise AssertionError("unreachable")


def _resolve_once(ref: str) -> str:
    registry, repo, tag = split(ref)
    with urllib.request.urlopen(TOKEN_URL[registry].format(repo=repo), timeout=30) as r:  # noqa: S310
        token = json.load(r)["token"]
    req = urllib.request.Request(
        f"https://{registry}/v2/{repo}/manifests/{tag}",
        headers={"Authorization": f"Bearer {token}", "Accept": ACCEPT},
    )
    with urllib.request.urlopen(req, timeout=30) as r:  # noqa: S310
        return str(r.headers["Docker-Content-Digest"])


def image_lines(path: Path) -> list[tuple[int, re.Match[str]]]:
    out = []
    for i, line in enumerate(path.read_text().splitlines()):
        m = IMAGE_LINE.match(line)
        if m and "${" not in m["ref"]:
            out.append((i, m))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--write", action="store_true")
    args = ap.parse_args()
    problems = 0
    for path in FILES:
        lines = path.read_text().splitlines()
        for i, m in image_lines(path):
            ref = m["ref"]
            if args.check:
                if not PINNED.match(ref):
                    problems += 1
                    hint = ""
                    try:
                        hint = f" → {ref.split('@')[0]}@{resolve(ref)}"
                    except Exception as exc:  # report, still fail
                        hint = f" (could not resolve: {exc})"
                    print(f"{path.relative_to(ROOT)}:{i + 1}: not pinned: {ref}{hint}")
                continue
            try:
                pinned = f"{ref.split('@')[0]}@{resolve(ref)}"
            except Exception as exc:  # leave the line as is, report, fail at the end
                problems += 1
                print(f"{path.relative_to(ROOT)}:{i + 1}: could not resolve {ref}: {exc}")
                continue
            if pinned != ref:
                lines[i] = f"{m['pre']}{pinned}{m['post']}"
                print(f"{path.relative_to(ROOT)}:{i + 1}: {pinned}")
        if args.write:
            path.write_text("\n".join(lines) + "\n")
    if args.check:
        print("all images pinned" if problems == 0 else f"{problems} image(s) not pinned")
    elif problems:
        print(f"{problems} image(s) could not be resolved")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
