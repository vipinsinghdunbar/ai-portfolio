# F0-S1 spike: Peppol BIS Billing 3.0 validation from Python

**Date:** 2026-12-11 · **Backlog:** F0-S1 · **Assumption:** A-0001 · **Risk:** R-03 · **Decision:** D-0006

## Question
Can the official Peppol BIS 3.0 and EN 16931 validation rules (UBL syntax) run from Python, or do we need a Java sidecar?

## Method
| Engine | What runs |
|--------|-----------|
| A (candidate) | `PEPPOL-EN16931-UBL.sch` and `CEN-EN16931-UBL.sch` compiled to XSLT with SchXslt 1.10.1 (`pipeline-for-svrl.xsl`) and executed by **saxonche 13.1.1** (Saxon-HE, Python bindings, no JVM) |
| B (reference) | The official CEN preprocessed XSLT `ubl/xslt/EN16931-UBL-validation.xslt`, executed by saxonche |
| Rejected | **pyschematron 1.2.5** (pure Python, elementpath): fails to load the Peppol rules because they call XSLT functions defined in the schema (`u:slack`, `u:gln`, `u:mod11`, …), error `XPST0017` |

Pinned artefacts (see `fetch_artefacts.sh`): OpenPEPPOL/peppol-bis-invoice-3 @ `35f81df`, ConnectingEurope/eInvoicing-EN16931 @ `b17b269`, SchXslt 1.10.1 (SHA-1 checked).

Checks:
1. All 10 official example files in `rules/examples` (Invoice and CreditNote) must produce no fatal findings.
2. The 68 official Peppol unit-test files in `rules/unit-UBL-PEPPOL` state, per test, which rule must pass, error or warn. Engine A must match every expectation.
3. Engine A and engine B must report identical CEN rule firings on the examples and on three deliberately broken invoices (missing currency, wrong payable amount, invalid VAT category).

## Results (measured 2026-12-11, full numbers in `results/report-summary.json`)
| Check | Result |
|-------|--------|
| Official examples without fatal findings | **10 / 10** |
| Peppol unit-test expectations matched | **369 / 369** (0 mismatches) |
| CEN rule firings, engine A = engine B (examples) | **10 / 10** identical |
| CEN rule firings, engine A = engine B (broken invoices) | **3 / 3** identical, each with ≥ 1 fatal (`BR-05`; `BR-CO-16`; `BR-CL-17` + `BR-S-08`) |
| Compile time per schema | ≈ 0.3–0.5 s (once, can be cached) |
| Validation time per invoice | ≈ 0.01–0.2 s |

## Not covered
- **UBL 2.1 XSD validation.** The schema files are published by OASIS (`docs.oasis-open.org`), which this build environment cannot reach. lxml's XSD validator is standard, so the risk is low, but it is not yet measured. Run when the XSD is available (CI or local).
- National rule sets (`unit-UBL-DK`, …) and the CII syntax: out of scope for the MVP.
- Agreement with the reference Java validator (phive / Peppol testbed) beyond the official unit tests.

## Conclusion
Schematron validation of Peppol BIS 3.0 runs in-process from Python with saxonche + SchXslt. **No Java sidecar is needed.** A-0001 is confirmed for Schematron; XSD remains to be confirmed.

## Reproduce
```
./fetch_artefacts.sh .artefacts
uv run --no-project --python 3.12 --with saxonche==13.1.1 --with lxml \
  python -I run_spike.py .artefacts/bis .artefacts/cen .artefacts/schxslt .artefacts/out
uv run --no-project --python 3.12 --with saxonche==13.1.1 --with lxml \
  python -I negatives.py .artefacts/out .artefacts/cen .artefacts/bis
```
