# P2 Release Gate — app rules

Read `docs/products/p2-release-gate/` (especially 03, 07, 08, 11) before changing this app.

- The policy engine (`gate.policy`) is deterministic and has no LLM dependency. LLM-as-judge results are inputs like any other metric and are advisory until calibrated (policy P2-R1).
- Evidence records are immutable once written; corrections create a new record that references the old one.
- The `aigate` CLI (`packages/evidence/cli`) must work offline against local result files, so products can gate in CI without the P2 server; the server is optional for recording.
- Risk classification fields under the EU AI Act are filled by a human; the UI may show guidance, never a computed classification.
- Cost figures are labelled `measured` (from gateway), `estimated` (from user input) or `simulated`; never mix them in one total without the label.
