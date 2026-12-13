# Metrics

Only measured values. Anything not measured is `TBD (not yet measured)`. Simulated values are labelled `simulated`.

| Product | Metric | Value | Baseline | Dataset / version | Report | Date |
|---------|--------|-------|----------|-------------------|--------|------|
| P1 | Field-mapping accuracy (held-out) | TBD (not yet measured) | TBD | — | — | — |
| P1 | Profiler structure + invoice key correct (sample data — not a performance claim) | 13/13 dev layouts | — | synthetic generator, seed 21, 6 invoices/file, dev split | `apps/onboarding/tests/test_profile.py` | 2026-12-12 |
| P1 | Profiler confident column levels correct (sample data — not a performance claim) | 219/219; 35/254 columns flagged "please confirm" | — | same | same | 2026-12-12 |
| P1 | Profiling time, 5,116-row CSV (container, single run) | 0.4 s (limit 10 s) | — | synthetic `da-flat-semicolon` | same | 2026-12-12 |
| P1 | First-pass Peppol validation rate | TBD (not yet measured) | TBD | — | — | — |
| P1 | Validator agreement with official Peppol unit tests (`rules/unit-UBL-PEPPOL`) | 369/369 expectations | — | Peppol BIS @ 35f81df | `apps/onboarding/tests/test_validation.py` | 2026-12-13 |
| P1 | Official BIS examples without fatal findings (XSD + EN 16931 + Peppol) | 10/10 | — | same | same | 2026-12-13 |
| P1 | Converted synthetic invoices with no fatal finding other than data the layout lacks (sample data — not a performance claim) | 18/18 dev+test layouts, 12 invoices each | — | synthetic generator, seed 4242; specs from draft gold mappings | same | 2026-12-13 |
| P1 | PII filter on the synthetic PII test set (sample data — not a performance claim; set written alongside the filter) | 25/25 PII items redacted, 42/42 non-PII values kept | — | `apps/onboarding/tests/fixtures/pii/SYNTHETIC_pii_cases.json` (48 cases) | `apps/onboarding/tests/test_pii.py` | 2026-12-13 |
| P2 | Gate decisions with complete evidence | TBD (not yet measured) | — | — | — | — |
| P3 | RMSE / NASA score on FD001 test | TBD (not yet measured) | TBD | — | — | — |
| P3 | Interval coverage at 90% nominal | TBD (not yet measured) | — | — | — | — |
