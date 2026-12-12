"""Checks every uploaded sample file must pass before it is stored (P1-2, PRD E2-S1).

The type comes from the content, and the extension must agree with it. Limits are enforced on
the raw bytes before anything is parsed. XML goes through defusedxml, so DTDs and entities
(XXE, billion laughs) are refused. XLSX archives are checked for size and compression ratio
(zip bombs) before openpyxl opens them, and macros are never loaded. Finally the file is read
with the same reader the profiler uses, so a stored file is a file the product can read.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import unicodedata
import zipfile
from dataclasses import dataclass
from typing import Literal

from defusedxml import DefusedXmlException
from defusedxml import ElementTree as SafeET
from openpyxl.utils.exceptions import InvalidFileException
from portfolio_core.errors import DomainError, ValidationFailed

from onboarding.ingest.read import SNIFF_BYTES, decode, read_csv, read_json, read_xlsx, read_xml

MAX_BYTES = 10 * 1024 * 1024
MAX_FILES_PER_ONBOARDING = 10
MAX_UNZIPPED_BYTES = 100 * 1024 * 1024
MAX_ZIP_RATIO = 100
MAX_ZIP_ENTRIES = 2000

Kind = Literal["csv", "xlsx", "xml", "json"]
MEDIA_TYPES: dict[Kind, str] = {
    "csv": "text/csv",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "xml": "application/xml",
    "json": "application/json",
}
EXTENSIONS: dict[str, Kind] = {
    ".csv": "csv",
    ".txt": "csv",
    ".tsv": "csv",
    ".xlsx": "xlsx",
    ".xml": "xml",
    ".json": "json",
}
DELIMITER_NAMES = {";": "semicolon", ",": "comma", "\t": "tab", "|": "pipe"}


class FileTooLarge(DomainError):  # noqa: N818 - same naming as portfolio_core.errors
    """Over the per-file size limit."""

    status = 413
    code = "file-too-large"
    title = "File too large"


class UnsupportedFile(DomainError):  # noqa: N818
    """Not one of the accepted types, or the extension does not match the content."""

    status = 415
    code = "unsupported-file"
    title = "Unsupported file"


@dataclass(frozen=True)
class CheckedFile:
    """What the checks learned about an accepted file."""

    filename: str
    kind: Kind
    media_type: str
    size_bytes: int
    sha256: str
    encoding: str | None
    delimiter: str | None
    sheet: str | None
    columns: int


def safe_filename(name: str) -> str:
    """Keep only the base name, drop control and path characters, cap at 200 characters."""
    base = re.split(r"[\\/]", name or "")[-1]
    cleaned = "".join(
        ch for ch in unicodedata.normalize("NFC", base) if unicodedata.category(ch)[0] != "C"
    ).strip(" .")
    return cleaned[:200] or "upload"


def _sniff(data: bytes) -> Kind:
    head = data[:4]
    if head.startswith(b"PK\x03\x04"):
        return "xlsx"
    text = data[:SNIFF_BYTES].lstrip(b"\xef\xbb\xbf").lstrip()
    if text.startswith(b"<"):
        return "xml"
    if text[:1] in (b"{", b"["):
        return "json"
    if b"\x00" in data[:SNIFF_BYTES]:
        raise UnsupportedFile("binary content: accepted types are CSV, XLSX, XML and JSON")
    return "csv"


def _check_zip(data: bytes) -> str:
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise UnsupportedFile("not a valid XLSX file (damaged zip archive)") from exc
    with archive:
        infos = archive.infolist()
        names = {i.filename for i in infos}
        if "[Content_Types].xml" not in names or "xl/workbook.xml" not in names:
            raise UnsupportedFile("zip archive is not an XLSX workbook")
        if len(infos) > MAX_ZIP_ENTRIES:
            raise ValidationFailed("XLSX has too many parts")
        total = sum(i.file_size for i in infos)
        packed = max(1, sum(i.compress_size for i in infos))
        if total > MAX_UNZIPPED_BYTES or total / packed > MAX_ZIP_RATIO:
            raise ValidationFailed("XLSX expands too much when unpacked (possible zip bomb)")
        workbook = archive.read("xl/workbook.xml")
    try:
        root = SafeET.fromstring(workbook)
    except (DefusedXmlException, SafeET.ParseError) as exc:
        raise ValidationFailed("XLSX workbook part is not safe XML") from exc
    sheet = next((el.get("name") for el in root.iter() if el.tag.endswith("}sheet")), None)
    return sheet or "Sheet1"


def _check_xml(data: bytes) -> None:
    try:
        SafeET.fromstring(data)
    except DefusedXmlException as exc:
        raise ValidationFailed(
            "XML with DTDs or entity declarations is not accepted (XXE protection)"
        ) from exc
    except SafeET.ParseError as exc:
        raise ValidationFailed(f"XML is not well formed: {exc}") from exc


def check_upload(filename: str, data: bytes) -> CheckedFile:
    """Validate one upload; raise a problem-mapped error explaining any refusal."""
    if len(data) > MAX_BYTES:
        raise FileTooLarge(f"files are limited to {MAX_BYTES // (1024 * 1024)} MB")
    if not data.strip():
        raise ValidationFailed("the file is empty")
    name = safe_filename(filename)
    ext = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
    expected = EXTENSIONS.get(ext)
    if expected is None:
        raise UnsupportedFile(f"{ext or 'no extension'}: accepted types are CSV, XLSX, XML, JSON")
    kind = _sniff(data)
    if kind != expected:
        raise UnsupportedFile(f"the file extension says {expected} but the content is {kind}")

    encoding = delimiter = sheet = None
    try:
        if kind == "xlsx":
            sheet = _check_zip(data)
            columns = read_xlsx(data)
        elif kind == "xml":
            _check_xml(data)
            columns = read_xml(data)
        elif kind == "json":
            encoding = decode(data)[1]
            columns = read_json(data)
        else:
            text, encoding = decode(data)
            body = "\n".join(ln for ln in text.splitlines() if not ln.startswith("#"))
            delimiter = csv.Sniffer().sniff(body[:SNIFF_BYTES], delimiters=";,\t|").delimiter
            columns = read_csv(data)
    except DomainError:
        raise
    except (csv.Error, json.JSONDecodeError) as exc:
        raise ValidationFailed(f"could not read the {kind.upper()} file: {exc}") from exc
    except (
        ValueError,
        IndexError,
        KeyError,
        TypeError,
        AttributeError,
        OSError,
        zipfile.BadZipFile,
        InvalidFileException,
    ) as exc:
        raise ValidationFailed(f"could not read the {kind.upper()} file") from exc
    if not columns:
        raise ValidationFailed("no columns found in the file")
    return CheckedFile(
        filename=name,
        kind=kind,
        media_type=MEDIA_TYPES[kind],
        size_bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        encoding=encoding,
        delimiter=DELIMITER_NAMES.get(delimiter or "", delimiter),
        sheet=sheet,
        columns=len(columns),
    )
