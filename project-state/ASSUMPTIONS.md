# Assumptions register

## A-0001 · P1 · Peppol BIS Billing 3.0 validation artefacts can run from Python (saxonche + lxml)
Status: confirmed for Schematron (2026-12-11); XSD part open
Evidence: F0-S1 spike, `spikes/f0-s1-peppol-validation/README.md`: 369/369 official Peppol unit-test expectations matched, 10/10 examples clean, CEN firings identical to the official CEN XSLT. UBL XSD not yet run (OASIS host unreachable from the build environment).
Impact if wrong: need a Java sidecar for Schematron; +1 container, +1–2 days.
Check by: F0-S1.

## A-0002 · P1 · Mid-size companies and service providers spend days per new e-invoicing connection on mapping and validation
Status: open
Evidence: none yet; to be checked in five practitioner conversations (P1 discovery gate).
Impact if wrong: reposition P1 toward logistics or order formats (fallback in critical review P1.7).
Check by: end of Phase 1 week 6.

## A-0003 · P3 · NASA C-MAPSS licence permits public demo use with attribution
Status: open (escalated as Q-003)
Evidence: catalogue lists the dataset as public but states no licence; see `spikes/f0-s3-cmapss/README.md`.
Impact if wrong: switch to another public run-to-failure dataset.
Check by: F0-S3.

## A-0004 · All · Monthly running cost stays within €35–90
Status: open
Evidence: none yet; measure from month 2.
Impact if wrong: scale down staging, use cheaper models, or replay-only demos.
Check by: end of Phase 1.
