# P2 Release Gate — 12 Persistent context and decision log

## Fixed context
- Positioning: policy-as-code and evidence glue over open-source components; small by design.
- Offline-first CLI; server optional; server re-evaluates.
- Evidence append-only with hash chain.
- AI Act fields are human-written; wording "supports evidence for", never "compliant".
- Judge advisory until calibrated.

## Seed decisions
| ID | Decision | Rationale |
|----|---------|-----------|
| D-P2-01 | Own YAML evaluator; OPA future | Simplicity, offline, readability |
| D-P2-02 | Offline-first CLI (ADR 0002) | Adoption, availability |
| D-P2-03 | Server re-evaluation | Integrity |
| D-P2-04 | Hash chain per use case | Tamper evidence |
| D-P2-05 | Value kinds as types | Prevents misleading totals |
| D-P2-06 | Base-branch policy in PR gates | Prevents self-approval of threshold changes |

## Seed assumptions
A-0201 (CI-first gating preferred), A-0202 (YAML expressive enough), A-0203 (calibration feasible with ~100 items).

## Tracker
Use the P2 section of `project-state/PROGRESS.md` with milestones G0–G6.
