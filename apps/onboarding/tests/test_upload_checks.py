"""Upload checks (P1-2): accepted formats, limits, and the security cases (XXE, billion laughs,
zip bomb, oversize, disguised types, path tricks). No database needed."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pytest
from onboarding.ingest.upload import (
    MAX_BYTES,
    FileTooLarge,
    UnsupportedFile,
    check_upload,
    safe_filename,
)
from onboarding.repository.storage import LocalFileStorage
from onboarding.synthetic.model import generate_invoices
from onboarding.synthetic.templates import TEMPLATES, render
from portfolio_core.errors import ValidationFailed

EXT = {"csv": "csv", "xlsx": "xlsx", "xml": "xml", "json": "json"}


@pytest.mark.parametrize("template", TEMPLATES, ids=lambda t: t.id)
def test_every_synthetic_layout_is_accepted(template) -> None:  # type: ignore[no-untyped-def]
    data = render(template, generate_invoices(11, 2))
    checked = check_upload(f"SYNTHETIC_{template.id}.{EXT[template.fmt]}", data)
    assert checked.kind == template.fmt
    assert checked.columns > 0
    assert len(checked.sha256) == 64
    if template.fmt == "csv":
        assert checked.delimiter in {"semicolon", "comma", "tab", "pipe"}
        assert checked.encoding in {"utf-8", "utf-8-sig", "cp1252"}
    if template.fmt == "xlsx":
        assert checked.sheet


def test_csv_encodings_and_delimiters() -> None:
    rows = "Fakturanr{d}Beløb\n1{d}10\n2{d}20\n"
    for delim, name in ((";", "semicolon"), (",", "comma"), ("\t", "tab")):
        for enc, label in (("utf-8", "utf-8"), ("utf-8-sig", "utf-8-sig"), ("cp1252", "cp1252")):
            data = rows.format(d=delim).encode(enc)
            checked = check_upload("x.csv", data)
            assert (checked.delimiter, checked.encoding) == (name, label)


XXE = b"""<?xml version="1.0"?>
<!DOCTYPE r [<!ENTITY x SYSTEM "file:///etc/passwd">]>
<r><doc><a>&x;</a></doc></r>"""

LAUGHS = b"""<?xml version="1.0"?>
<!DOCTYPE l [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;">
<!ENTITY c "&b;&b;&b;&b;&b;&b;&b;&b;&b;&b;">]><r><doc><a>&c;</a></doc></r>"""


@pytest.mark.parametrize("payload", [XXE, LAUGHS], ids=["xxe", "billion-laughs"])
def test_xml_entities_are_refused(payload: bytes) -> None:
    with pytest.raises(ValidationFailed, match="XXE"):
        check_upload("evil.xml", payload)


def _zip(parts: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, body in parts.items():
            z.writestr(name, body)
    return buf.getvalue()


def test_zip_bomb_is_refused_before_parsing() -> None:
    bomb = _zip(
        {
            "[Content_Types].xml": b"<Types/>",
            "xl/workbook.xml": b"<workbook/>",
            "xl/worksheets/sheet1.xml": b"\0" * (50 * 1024 * 1024),
        }
    )
    assert len(bomb) < MAX_BYTES
    with pytest.raises(ValidationFailed, match="zip bomb"):
        check_upload("bomb.xlsx", bomb)


def test_zip_that_is_not_a_workbook_is_refused() -> None:
    with pytest.raises(UnsupportedFile, match="not an XLSX"):
        check_upload("x.xlsx", _zip({"a.txt": b"hello"}))
    with pytest.raises(UnsupportedFile, match="damaged"):
        check_upload("x.xlsx", b"PK\x03\x04" + b"junk" * 10)


def test_oversize_is_refused() -> None:
    with pytest.raises(FileTooLarge):
        check_upload("big.csv", b"a;b\n" + b"1;2\n" * (MAX_BYTES // 4))


@pytest.mark.parametrize(
    ("name", "data", "error"),
    [
        ("invoice.pdf", b"%PDF-1.7 ...", UnsupportedFile),
        ("tool.exe", b"MZ\x90\x00", UnsupportedFile),
        ("noext", b"a;b\n1;2\n", UnsupportedFile),
        ("data.csv", b"MZ\x90\x00\x03\x00\x00\x00", UnsupportedFile),
        ("data.csv", b'{"documents": []}', UnsupportedFile),
        ("data.json", b"a;b\n1;2\n", UnsupportedFile),
        ("data.xml", b"<r><unclosed></r>", ValidationFailed),
        ("data.json", b'{"documents": [', ValidationFailed),
        ("empty.csv", b"   \n", ValidationFailed),
    ],
)
def test_wrong_or_broken_files(name: str, data: bytes, error: type[Exception]) -> None:
    with pytest.raises(error):
        check_upload(name, data)


def test_macro_part_is_never_executed_or_needed() -> None:
    template = next(t for t in TEMPLATES if t.fmt == "xlsx")
    data = render(template, generate_invoices(3, 1))
    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as src, zipfile.ZipFile(buf, "w") as dst:
        for info in src.infolist():
            dst.writestr(info, src.read(info))
        dst.writestr("xl/vbaProject.bin", b"\xd0\xcf\x11\xe0 not run")
    assert check_upload("with-macro.xlsx", buf.getvalue()).kind == "xlsx"


@pytest.mark.parametrize(
    ("raw", "safe"),
    [
        ("../../etc/passwd.csv", "passwd.csv"),
        ("C:\\Users\\x\\f.csv", "f.csv"),
        ("a\x00b\r\n.csv", "ab.csv"),
        ("", "upload"),
        ("..", "upload"),
        ("x" * 300 + ".csv", "x" * 200),
    ],
)
def test_safe_filename(raw: str, safe: str) -> None:
    assert safe_filename(raw) == safe


def test_storage_is_content_addressed_and_rejects_bad_keys(tmp_path: Path) -> None:
    store = LocalFileStorage(tmp_path)
    sha = "ab" + "c" * 62
    key = store.put(sha, b"one")
    assert key == f"ab/{sha}"
    assert store.put(sha, b"one") == key
    assert store.get(key) == b"one"
    for bad in ("../x", f"zz/{sha}", "ab/../../etc"):
        with pytest.raises(ValueError, match="invalid storage key"):
            store.get(bad)
