# P3 Risk Planner — 09 AI governance and security framework

## 1. Use-case record
| Field | Value |
|------|-------|
| Use case ID | `p3-rul` (prediction + risk); `p3-summary` (optional LLM summary, disabled) |
| Purpose | Decision support for maintenance planning on simulated data |
| Users | Planners, reliability engineers, managers |
| Autonomy | Suggest; plans require approval |
| Data | Public simulated sensor data (C-MAPSS); no personal data |
| Models | LightGBM + conformal predictive system; CP-SAT optimiser (not ML) |
| Risk notes (human-written) | As a demo with simulated data: minimal risk. If deployed on real assets that are safety components of critical infrastructure, it could fall within high-risk categories of the EU AI Act (Annex III, critical infrastructure); that would require a fresh assessment, conformity obligations, and strict human oversight before any pilot. *To be confirmed by Vipin; not legal advice.* |
| Owner | Vipin |

## 2. Where AI is and is not used
| Step | Technique | Why |
|------|----------|-----|
| RUL prediction | ML (LightGBM) | Pattern recognition over sensor windows |
| Uncertainty | Conformal prediction | Distribution-free guarantees under stated assumptions |
| Risk | Deterministic formula | Transparent trade-off |
| Planning | Operations research (CP-SAT) | Exact constraint satisfaction |
| Explanation | TreeSHAP | Faithful to model |
| Summary | Optional LLM, off | Convenience only; cannot alter plan |
| Approval | Human | Accountability, safety |

## 3. Human oversight
- Plans are drafts until approved by an approver.
- Safety-flagged assets require explicit acknowledgement at approval.
- Overrides require a reason; override patterns reviewed monthly (are engineers consistently moving certain assets? → model or constraint issue).
- Drift banners and promotion blocks prevent silent degradation.
- Model card lists "not for": autonomous scheduling, real asset decisions without validation on real data, sector performance claims.

## 4. Model risk management
| Control | Implementation |
|--------|----------------|
| Validation before use | Gate `p3-rul` with coverage, late-critical and baseline rules |
| Versioning | MLflow versions with data, feature and config hashes |
| Monitoring | PSI, data quality, rolling coverage on realised outcomes |
| Change control | Promotion requires pass; drift incident blocks |
| Documentation | Model card, data card, backtest method, limitations |
| Fallback | If production model is suspended, ranking falls back to ridge baseline with wider conformal intervals, labelled |

## 5. Security
Standard baseline (auth, roles, audit, TLS, scans). Specific: admin-only clock and fleet config endpoints; promotion endpoint requires admin and a valid decision; MLflow UI behind admin IP allow-list; no LLM keys configured unless the summary flag is enabled.

## 6. Data and licensing
NASA C-MAPSS used under its published terms with attribution (recorded in F0-S3). No personal data. If a pilot uses real asset data: data-sharing agreement, confidentiality, EU hosting, and a fresh risk assessment.
