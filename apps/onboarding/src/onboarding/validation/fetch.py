"""Fetch and compile the pinned validation artefacts (P1-6).

    python -m onboarding.validation.fetch data/validation

Checks out the Peppol BIS repository at the pinned commit, SchXslt and the UBL 2.1 XSD (from the
ph-ubl21 jar on Maven Central, SHA-256 checked), then compiles both Schematron files to XSLT
with saxonche. The result is a self-contained directory the validator loads at start-up; the
app never fetches anything at run time.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import shutil
import subprocess
import time
import zipfile
from pathlib import Path

import httpx

from onboarding.validation.manifest import MANIFEST_PATH, manifest


def _download(url: str, sha256: str) -> bytes:
    if not url.startswith("https://repo1.maven.org/"):
        raise ValueError(f"unexpected artefact host: {url}")
    for attempt in range(6):  # Maven Central rate-limits bursts with 429
        resp = httpx.get(url, timeout=60, follow_redirects=False)
        if resp.status_code != 429:
            break
        time.sleep(min(30.0, 2.0**attempt))
    resp.raise_for_status()
    data = resp.content
    digest = hashlib.sha256(data).hexdigest()
    if digest != sha256:
        raise ValueError(f"{url}: sha256 {digest} does not match the pinned {sha256}")
    return data


def _extract(data: bytes, prefix: str, dest: Path) -> int:
    count = 0
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        for info in zf.infolist():
            if info.is_dir() or not info.filename.startswith(prefix):
                continue
            rel = Path(info.filename[len(prefix) :])
            if rel.is_absolute() or ".." in rel.parts:
                raise ValueError(f"unsafe path in archive: {info.filename}")
            target = dest / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(zf.read(info))
            count += 1
    return count


def _git(repo: str, commit: str, dest: Path) -> None:
    """A shallow checkout of ``repo`` at ``commit`` (needs ``git`` on PATH)."""
    if (dest / ".git").exists():
        head = subprocess.run(  # noqa: S603 - fixed git arguments
            ["git", "-C", str(dest), "rev-parse", "HEAD"],  # noqa: S607
            capture_output=True, text=True, check=True,
        ).stdout.strip()  # fmt: skip
        if head == commit:
            return
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    for args in (
        ["init", "-q"],
        ["fetch", "-q", "--depth", "1", repo, commit],
        ["checkout", "-q", "FETCH_HEAD"],
    ):
        subprocess.run(["git", "-C", str(dest), *args], check=True)  # noqa: S603, S607


DRIVERS = {
    "Invoice": "maindoc/UBL-Invoice-2.1.xsd",
    "CreditNote": "maindoc/UBL-CreditNote-2.1.xsd",
}


def write_drivers(xsd_dir: Path, preload: dict[str, str]) -> None:
    """One small schema per document type that imports the namespaces the packaged UBL files
    reference without a schemaLocation, then the UBL main schema."""
    for doc, main in DRIVERS.items():
        imports = [
            *preload.items(),
            (f"urn:oasis:names:specification:ubl:schema:xsd:{doc}-2", main),
        ]
        lines = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<xsd:schema xmlns:xsd="http://www.w3.org/2001/XMLSchema">',
            *(f'  <xsd:import namespace="{ns}" schemaLocation="{loc}"/>' for ns, loc in imports),
            "</xsd:schema>",
        ]
        (xsd_dir / f"driver-{doc}.xsd").write_text("\n".join(lines) + "\n", encoding="utf-8")


def compile_schematron(dest: Path) -> None:
    """Compile both Schematron files to XSLT (SchXslt pipeline-for-svrl, run by saxonche)."""
    from saxonche import PySaxonProcessor

    m = manifest()
    out = dest / "compiled"
    out.mkdir(parents=True, exist_ok=True)
    with PySaxonProcessor(license=False) as proc:
        x30 = proc.new_xslt30_processor()
        pipeline = x30.compile_stylesheet(
            stylesheet_file=str(dest / "schxslt/xslt/2.0/pipeline-for-svrl.xsl")
        )
        for layer, rel in m["peppol_bis"]["schematron"].items():
            xslt = pipeline.transform_to_string(source_file=str(dest / "bis" / rel))
            if not xslt:
                raise RuntimeError(f"SchXslt produced no XSLT for {rel}")
            (out / f"{layer}.xslt").write_text(xslt, encoding="utf-8")


def fetch(dest: Path) -> None:
    m = manifest()
    dest.mkdir(parents=True, exist_ok=True)
    _git(m["peppol_bis"]["repo"], m["peppol_bis"]["commit"], dest / "bis")
    schx = m["schxslt"]
    shutil.rmtree(dest / "schxslt", ignore_errors=True)
    _extract(_download(schx["url"], schx["sha256"]), "xslt/", dest / "schxslt/xslt")
    xsd = m["ubl_xsd"]
    shutil.rmtree(dest / "xsd", ignore_errors=True)
    for archive in xsd["archives"]:
        data = _download(archive["url"], archive["sha256"])
        if _extract(data, archive["prefix"], dest / "xsd" / archive["dest"]) == 0:
            raise RuntimeError(f"no XSD files found in {archive['url']}")
    write_drivers(dest / "xsd", xsd["preload"])
    compile_schematron(dest)
    (dest / "VERSION.json").write_text(MANIFEST_PATH.read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("dest", type=Path)
    args = parser.parse_args(argv)
    fetch(args.dest)
    print(f"validation artefacts ready in {args.dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
