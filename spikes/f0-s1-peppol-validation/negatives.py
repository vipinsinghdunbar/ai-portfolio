"""F0-S1 spike: check both engines agree on deliberately broken invoices.

Usage: negatives.py OUT_DIR CEN_DIR BIS_DIR (OUT_DIR holds cen.xslt and peppol.xslt from run_spike).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from lxml import etree
from saxonche import PySaxonProcessor

SVRL = "{http://purl.oclc.org/dsdl/svrl}"
MUTATIONS = {
    "drop_currency": ("<cbc:DocumentCurrencyCode>EUR</cbc:DocumentCurrencyCode>", ""),
    "bad_payable": (
        '<cbc:PayableAmount currencyID="EUR">',
        '<cbc:PayableAmount currencyID="EUR">9',
    ),
    "bad_vatcat": ("<cbc:ID>S</cbc:ID>", "<cbc:ID>Q</cbc:ID>"),
}


def main() -> None:
    out, cen, bis = (Path(a) for a in sys.argv[1:4])
    proc = PySaxonProcessor(license=False)
    x30 = proc.new_xslt30_processor()
    engine_a = x30.compile_stylesheet(stylesheet_file=str(out / "cen.xslt"))
    engine_b = x30.compile_stylesheet(
        stylesheet_file=str(cen / "ubl/xslt/EN16931-UBL-validation.xslt")
    )
    source = (bis / "rules/examples/base-example.xml").read_text(encoding="utf-8")

    def fired(exe: object, text: str) -> list[tuple[str | None, str | None]]:
        node = proc.parse_xml(xml_text=text)
        svrl = etree.fromstring(exe.transform_to_string(xdm_node=node).encode())  # type: ignore[attr-defined]
        return sorted((fa.get("id"), fa.get("flag")) for fa in svrl.iter(f"{SVRL}failed-assert"))

    tally = {"n": 0, "agree": 0, "fired_a": 0, "cases": {}}
    for name, (old, new) in MUTATIONS.items():
        assert old in source, name
        text = source.replace(old, new, 1)
        a, b = fired(engine_a, text), fired(engine_b, text)
        tally["cases"][name] = {"a": a, "b": b}  # type: ignore[index]
        tally["n"] += 1  # type: ignore[operator]
        tally["agree"] += a == b  # type: ignore[operator]
        tally["fired_a"] += bool(a)  # type: ignore[operator]
    print(json.dumps(tally, indent=2))
    (out / "negatives.json").write_text(json.dumps(tally, indent=2))


if __name__ == "__main__":
    main()
