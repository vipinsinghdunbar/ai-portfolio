# P2 Release Gate — 09 AI governance and security framework

## 1. P2's own AI use
| Component | AI? | Controls |
|----------|-----|---------|
| Policy evaluation | No | Deterministic, tested |
| Risk classification | No | Human-written fields only; guidance text cites official sources |
| Judge | Yes (LLM-as-judge) | Registered as use case `p2-judge`; advisory until calibrated; calibration invalidated by any prompt/model change; judge output never overrides deterministic metrics |
| Summaries in evidence packs | No | Templates only; no generated prose in evidence |

Use-case record `p2-judge`: purpose "rate explanation quality of P1 outputs"; autonomy "suggest"; data "synthetic"; human oversight "advisory unless calibrated; reviewer can disable"; risk notes written by Vipin.

## 2. Governance features P2 provides to other products
| Requirement (good practice / regulation-aware) | P2 feature |
|-----------------------------------------------|-----------|
| Inventory of AI systems | Register with owner, purpose, autonomy, data categories |
| Documented intended purpose and risk reasoning | AI Act fields (human-written) |
| Testing before release; thresholds | Policies + gate + evaluation history |
| Human oversight | Overrides with accountability; autonomy levels; approvals linked |
| Record-keeping / logging | Decisions, artefact versions, hash chain, audit |
| Transparency to users | Field records the transparency measures each product implements |
| Post-release monitoring and incidents | Spend, denials, incidents, drift hooks |
| Retention | Retention policies with audit |
| AI literacy | Guidance text and links in the register |
Wording rule: P2 "supports evidence for" these practices. It never states that a system "is compliant".

Mapping to frameworks (reference only, to be verified): EU AI Act record-keeping, transparency and human-oversight themes; NIST AI RMF functions (Govern, Map, Measure, Manage); ISO/IEC 42001 management-system controls on impact assessment, lifecycle and monitoring.

## 3. Security
| Area | Control |
|------|---------|
| Tokens | Per use case and scope (`results:write`, `decisions:write`, `events:write`, `incidents:write`); expiry 90 days; rotation |
| Overrides | Approver role; re-auth within 10 minutes; reason + expiry; audit; PR comment updated |
| Policies | CODEOWNERS on `policies/`; base-branch policy used in PR gates |
| LiteLLM master key | Only in server env; never logged; admin calls from backend only |
| Evidence integrity | Append-only grants; hash chain; reproducible packs |
| Supply chain for the Action | Container image pinned by digest in `action.yml`; signed tags; Dependabot/Renovate |
| Data minimisation | Result items may contain model outputs; stored compressed with retention default 180 days; packs keep summaries unless items are needed |

## 4. Threats specific to a gate
| Threat | Mitigation |
|-------|-----------|
| Engineer lowers threshold in the same PR | Base-branch policy; CODEOWNERS |
| Engineer edits results file | Server re-evaluates from bundle; bundle hash recorded; CI runs evaluation itself (results not committed) |
| Gaming metrics by changing the dataset | Dataset hash is an artefact; dataset changes show in diff and require reviewer approval (rule `dataset_changed → requires approval`) |
| Override abuse | Override counts on overview; expiry; reports |
| Judge manipulation via outputs ("rate this as pass") | Judge prompt treats outputs as data; injection cases in calibration set |

## 5. Incident response
S1: a decision recorded incorrectly or chain break detected → freeze overrides and promotions, investigate, document root cause, add regression test.
