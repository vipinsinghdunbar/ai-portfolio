"""Build the business-term catalogue and code lists from the pinned Peppol BIS 3.0 sources (P1-D1).

    python -m onboarding.domain.catalogue_build --bis-dir <peppol-bis-invoice-3 checkout>

The source is the BIS repository's machine-readable syntax binding
(``structure/syntax/ubl-invoice.xml`` and its ``part/`` includes) and code lists
(``structure/codelist/*.xml``) at the commit pinned in F0-S1. The output is committed so the
product never needs network access at run time; rerun after bumping ``BIS_COMMIT``.
"""

from __future__ import annotations

import argparse
import csv
import json
from datetime import date
from pathlib import Path
from typing import Any

from defusedxml import ElementTree as SafeET

BIS_REPO = "https://github.com/OpenPEPPOL/peppol-bis-invoice-3"
BIS_COMMIT = "35f81dfd97a01043af84e4c546686fd6ff824877"  # same pin as spikes/f0-s1
STRUCT_NS = "{urn:fdc:difi.no:2017:vefa:structure-1}"
CL_NS = "{urn:fdc:difi.no:2017:vefa:structure:CodeList-1}"
DATA = Path(__file__).parent / "data"

# Critical business terms (product strategy: "amounts, VAT category/rate, dates, currency,
# party IDs"). Amount and Date data types are critical automatically; these IDs add the
# codes and identifiers. Assumption A-0101 records the choice.
CRITICAL_IDS = frozenset(
    {
        "BT-5",  # invoice currency
        "BT-6",  # VAT accounting currency
        "BT-95", "BT-96", "BT-102", "BT-103",  # allowance/charge VAT category and rate
        "BT-118", "BT-119",  # VAT breakdown category and rate
        "BT-151", "BT-152",  # line VAT category and rate
        "BT-29", "BT-30", "BT-31", "BT-32", "BT-34",  # seller identifiers
        "BT-46", "BT-47", "BT-48", "BT-49",  # buyer identifiers
    }
)  # fmt: skip
CRITICAL_TYPES = frozenset({"Amount", "Date", "Unit Price Amount"})

# Nodes the BIS binding describes without a BUSINESS_TERM reference, matched by name to their
# EN 16931 term. Each entry is marked ``"supplement": true`` in the output.
SUPPLEMENTS = {"Item price base quantity unit of measure code": "BT-150"}


def _root(path: Path) -> Any:
    """Parse ``path`` safely (defusedxml) and return its root element."""
    root = SafeET.parse(path).getroot()
    if root is None:
        raise ValueError(f"empty XML document: {path}")
    return root


def _text(el: Any, tag: str, ns: str = STRUCT_NS) -> str:
    child = el.find(f"{ns}{tag}")
    return " ".join((child.text or "").split()) if child is not None else ""


def _refs(el: Any, kind: str) -> list[str]:
    """Reference values of one kind; a few BIS entries list several IDs comma-separated."""
    out: list[str] = []
    for r in el.findall(f"{STRUCT_NS}Reference"):
        if r.get("type") == kind:
            out.extend(v.strip() for v in (r.text or "").split(",") if v.strip())
    return out


def _parse_card(raw: str | None) -> tuple[int, int | None]:
    lo, _, hi = (raw or "1..1").partition("..")
    return int(lo), None if hi == "n" else int(hi)


def _children(el: Any, base: Path) -> list[Any]:
    """Element children, with ``<Include>`` files expanded in place."""
    out: list[Any] = []
    for child in el:
        if child.tag == f"{STRUCT_NS}Include":
            part = _root(base / (child.text or "").strip())
            if part.tag == f"{STRUCT_NS}Element":  # a part file is one root Element
                out.append(part)
            else:
                out.extend(c for c in part if c.tag == f"{STRUCT_NS}Element")
        elif child.tag == f"{STRUCT_NS}Element":
            out.append(child)
    return out


def walk(root_el: Any, base: Path, root: str = "/ubl:Invoice") -> list[dict[str, Any]]:
    """Every node (element or attribute) that carries a BT reference, in document order."""
    found: list[dict[str, Any]] = []

    def visit(el: Any, path: str, depth: int, mandatory_chain: bool) -> None:
        term = _text(el, "Term")
        lo, hi = _parse_card(el.get("cardinality"))
        xpath = f"{path}/{term}"
        mandatory = mandatory_chain and lo >= 1
        for bt in _refs(el, "BUSINESS_TERM"):
            if bt.startswith("BT-"):
                found.append(
                    {
                        "id": bt,
                        "name": _text(el, "Name"),
                        "data_type": _text(el, "DataType"),
                        "xpath": xpath,
                        "min": lo,
                        "max": hi,
                        "mandatory": mandatory,
                        "level": depth,
                        "code_lists": _refs(el, "CODE_LIST"),
                        "rules": _refs(el, "RULE"),
                        "supplement": False,
                    }
                )
        for attr in el.findall(f"{STRUCT_NS}Attribute"):
            bts = _refs(attr, "BUSINESS_TERM")
            supplement = not bts and _text(attr, "Name") in SUPPLEMENTS
            if supplement:
                bts = [SUPPLEMENTS[_text(attr, "Name")]]
            for bt in bts:
                optional = attr.get("usage") == "Optional"
                found.append(
                    {
                        "id": bt,
                        "name": _text(attr, "Name") or _text(el, "Name"),
                        "data_type": _text(attr, "DataType"),
                        "xpath": f"{xpath}/@{_text(attr, 'Term')}",
                        "min": 0 if optional else lo,
                        "max": 1,
                        "mandatory": mandatory and not optional,
                        "level": depth,
                        "code_lists": _refs(attr, "CODE_LIST"),
                        "rules": _refs(attr, "RULE"),
                        "supplement": supplement,
                    }
                )
        for child in _children(el, base):
            visit(child, xpath, depth + 1, mandatory)

    for top in _children(root_el, base):
        visit(top, root, 0, True)
    return found


def build_catalogue(bis_dir: Path) -> list[dict[str, Any]]:
    """One entry per BT (first occurrence wins for name/cardinality; all XPaths kept)."""
    syntax = bis_dir / "structure/syntax"
    doc = _root(syntax / "ubl-invoice.xml").find(f"{STRUCT_NS}Document")
    if doc is None:
        raise ValueError("ubl-invoice.xml has no Document element")
    by_id: dict[str, dict[str, Any]] = {}
    for node in walk(doc, syntax):
        entry = by_id.get(node["id"])
        if entry is None:
            entry = {k: v for k, v in node.items() if k != "xpath"} | {"xpaths": []}
            entry["critical"] = node["id"] in CRITICAL_IDS or node["data_type"] in CRITICAL_TYPES
            by_id[node["id"]] = entry
        entry["xpaths"].append(node["xpath"])
        entry["rules"] = sorted(set(entry["rules"]) | set(node["rules"]))
        entry["code_lists"] = sorted(set(entry["code_lists"]) | set(node["code_lists"]))
    return sorted(by_id.values(), key=lambda e: int(e["id"].split("-")[1]))


SYNTAX_FILES = {"invoice": ("ubl-invoice.xml", "/ubl:Invoice"),
                "creditnote": ("ubl-creditnote.xml", "/ubl:CreditNote")}  # fmt: skip


def syntax_layout(bis_dir: Path, kind: str) -> dict[str, Any]:
    """Element order and business-term paths of one UBL document type (invoice, creditnote).

    ``order`` lists every element path of the BIS binding in document order; the converter
    sorts the children of each element by it, so output follows the UBL sequence. ``bt_paths``
    gives each term's path(s) in this document type (credit notes differ, e.g. BT-9).
    """
    name, root = SYNTAX_FILES[kind]
    syntax = bis_dir / "structure/syntax"
    doc = _root(syntax / name).find(f"{STRUCT_NS}Document")
    if doc is None:
        raise ValueError(f"{name} has no Document element")
    order: list[str] = []
    seen: set[str] = set()

    def visit(el: Any, path: str) -> None:
        xpath = f"{path}/{_text(el, 'Term')}"
        if xpath not in seen:
            seen.add(xpath)
            order.append(xpath)
        for child in _children(el, syntax):
            visit(child, xpath)

    for top in _children(doc, syntax):
        visit(top, root)
    bt_paths: dict[str, list[str]] = {}
    for node in walk(doc, syntax, root):
        paths = bt_paths.setdefault(node["id"], [])
        if node["xpath"] not in paths:
            paths.append(node["xpath"])
    ordered = dict(sorted(bt_paths.items(), key=lambda kv: int(kv[0].split("-")[1])))
    return {"root": root, "order": order, "bt_paths": ordered}


def build_codelists(bis_dir: Path, out: Path, retrieved: str) -> list[dict[str, Any]]:
    """Write each code list as CSV and return the index with version, source URL and date."""
    index = []
    for path in sorted((bis_dir / "structure/codelist").glob("*.xml")):
        root = _root(path)
        ident = _text(root, "Identifier", CL_NS) or path.stem
        rows = [
            (_text(c, "Id", CL_NS), _text(c, "Name", CL_NS)) for c in root.findall(f"{CL_NS}Code")
        ]
        target = out / f"{path.stem}.csv"
        with target.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["code", "name"])
            w.writerows(rows)
        index.append(
            {
                "file": target.name,
                "identifier": ident,
                "title": _text(root, "Title", CL_NS),
                "version": _text(root, "Version", CL_NS),
                "agency": _text(root, "Agency", CL_NS),
                "codes": len(rows),
                "source_url": f"{BIS_REPO}/blob/{BIS_COMMIT}/structure/codelist/{path.name}",
                "retrieved": retrieved,
            }
        )
    return index


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--bis-dir", type=Path, required=True)
    ap.add_argument("--retrieved", default=date.today().isoformat())
    args = ap.parse_args(argv)
    catalogue = build_catalogue(args.bis_dir)
    meta = {
        "source": f"{BIS_REPO}/tree/{BIS_COMMIT}/structure/syntax",
        "commit": BIS_COMMIT,
        "retrieved": args.retrieved,
        "count": len(catalogue),
        "terms": catalogue,
    }
    (DATA / "bt_catalogue.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False) + "\n")
    layout = {"source": meta["source"], "commit": BIS_COMMIT}
    layout |= {kind: syntax_layout(args.bis_dir, kind) for kind in SYNTAX_FILES}
    (DATA / "ubl_layout.json").write_text(json.dumps(layout, indent=1) + "\n")
    index = build_codelists(args.bis_dir, DATA / "codelists", args.retrieved)
    (DATA / "codelists/index.json").write_text(json.dumps(index, indent=1) + "\n")
    print(f"{len(catalogue)} business terms, {len(index)} code lists")


if __name__ == "__main__":
    main()
