"""F0-S1 spike: Peppol BIS 3.0 Schematron from Python via saxonche + SchXslt.

A: .sch compiled with SchXslt 1.10.1 (pipeline-for-svrl.xsl) and run by saxonche.
B: official CEN preprocessed XSLT run by saxonche (reference for CEN rules).
Checks: examples (no fatal), Peppol unit tests (expected outcomes), A vs B on CEN rules.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from lxml import etree
from saxonche import PySaxonProcessor

BIS, CEN, SCHX, OUT = (Path(a) for a in sys.argv[1:5])
SVRL = "{http://purl.oclc.org/dsdl/svrl}"
VEFA = "{http://difi.no/xsd/vefa/validator/1.0}"

proc = PySaxonProcessor(license=False)
x30 = proc.new_xslt30_processor()


def compile_sch(sch: Path, out: Path):
    t = time.perf_counter()
    pipe = x30.compile_stylesheet(stylesheet_file=str(SCHX / "xslt/2.0/pipeline-for-svrl.xsl"))
    xslt_txt = pipe.transform_to_string(source_file=str(sch))
    out.write_text(xslt_txt)
    exe = x30.compile_stylesheet(stylesheet_file=str(out))
    return exe, time.perf_counter() - t


def fired(exe, xml_text: str) -> dict[str, str]:
    node = proc.parse_xml(xml_text=xml_text)
    svrl = etree.fromstring(exe.transform_to_string(xdm_node=node).encode())
    out: dict[str, str] = {}
    for fa in svrl.iter(f"{SVRL}failed-assert", f"{SVRL}successful-report"):
        out[fa.get("id") or "?"] = fa.get("flag") or ""
    return out


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    peppol, tp = compile_sch(BIS / "rules/sch/PEPPOL-EN16931-UBL.sch", OUT / "peppol.xslt")
    cen_a, tc = compile_sch(BIS / "rules/sch/CEN-EN16931-UBL.sch", OUT / "cen.xslt")
    cen_b = x30.compile_stylesheet(
        stylesheet_file=str(CEN / "ubl/xslt/EN16931-UBL-validation.xslt")
    )
    rep: dict = {"compile_seconds": {"peppol": round(tp, 2), "cen": round(tc, 2)}, "examples": []}

    for ex in sorted((BIS / "rules/examples").glob("*.xml")):
        txt = ex.read_text(encoding="utf-8")
        root = etree.QName(etree.fromstring(txt.encode())).localname
        if root not in ("Invoice", "CreditNote"):
            continue
        t = time.perf_counter()
        a = fired(peppol, txt) | fired(cen_a, txt)
        dt = time.perf_counter() - t
        acen = {k: v for k, v in fired(cen_a, txt).items()}
        bcen = fired(cen_b, txt)
        rep["examples"].append(
            {
                "file": ex.name,
                "fatal": sorted(k for k, v in a.items() if v == "fatal"),
                "warnings": sorted(k for k, v in a.items() if v == "warning"),
                "cen_agree": acen == bcen,
                "cen_a": acen,
                "cen_b": bcen,
                "seconds": round(dt, 3),
            }
        )

    ok, mism = 0, []
    for tf in sorted((BIS / "rules/unit-UBL-PEPPOL").glob("*.xml")):
        ts = etree.parse(str(tf))
        for i, test in enumerate(ts.getroot().iter(f"{VEFA}test")):
            a_el = test.find(f"{VEFA}assert")
            payload = [c for c in test if isinstance(c.tag, str) and not c.tag.startswith(VEFA)]
            if a_el is None or not payload:
                continue
            got = fired(peppol, etree.tostring(payload[0]).decode())
            for exp in a_el:
                if not isinstance(exp.tag, str):
                    continue
                kind = etree.QName(exp).localname
                if kind not in ("success", "error", "warning", "fatal"):
                    continue
                for rid in (exp.text or "").split():
                    if kind == "success":
                        good = rid not in got
                    else:
                        good = got.get(rid) == ("warning" if kind == "warning" else "fatal")
                    if good:
                        ok += 1
                    else:
                        mism.append(
                            {
                                "file": tf.name,
                                "test": i,
                                "expect": kind,
                                "rule": rid,
                                "got": got.get(rid),
                            }
                        )
    rep["unit"] = {
        "expectations": ok + len(mism),
        "matched": ok,
        "mismatched": len(mism),
        "mismatches": mism,
    }
    (OUT / "report.json").write_text(json.dumps(rep, indent=2))
    print("compile", rep["compile_seconds"])
    for e in rep["examples"]:
        print(f"{e['file']:32} fatal={e['fatal']} cen_agree={e['cen_agree']} {e['seconds']}s")
    print("unit", {k: v for k, v in rep["unit"].items() if k != "mismatches"})
    for m in mism[:30]:
        print("  ", m)


if __name__ == "__main__":
    main()
