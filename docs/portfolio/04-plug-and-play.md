# Plug-and-play first, data later (D-0012)

**Date:** 2026-12-11 · **Decided by:** Vipin · **Status:** binding for Phases 0–3

## The change
Build all three products **ready to use with any compatible data**, and load real data afterwards. Until real data arrives, products run on clearly labelled **synthetic sample data** that exists only to exercise the software. Work that can only be done with real or human-labelled data no longer blocks the build. It moves to a **data stage** that runs once data is uploaded.

## What "plug and play" means for every product
| Requirement | Meaning |
|-------------|---------|
| One-command start | `cp .env.example .env && make up && make seed` gives a working product locally, with sample data loaded and marked SYNTHETIC |
| Data import without code changes | Each product accepts data through an upload screen **and** a CLI/API import, in documented formats, validated on the way in with clear error messages |
| Adapter interface | Data sources sit behind an adapter (P1 file formats and profiles, P2 results bundles, P3 `DataAdapter`), so a new source is a new adapter or a config entry, not a change to the core |
| Configuration, not code | Thresholds, policies, models, budgets, fleet/capacity settings and code lists live in config files or the UI |
| Data-stage commands ready | Evaluation, calibration and backtest commands exist and are tested on sample data, so running them on real data is one command |
| "Bring your own data" guide | Each app README explains the formats, how to import, and how to run the data-stage commands |
| Honesty | Results on sample data are labelled `sample data — not a performance claim`. No headline metric is published until the data stage has run |

## Exit criteria: what still blocks, what moves to the data stage
Engineering criteria (tests, CI, security, UI journeys, gate behaviour, deploy) still block their milestone. The criteria below now go into the **data stage** of each product:

| Product | Moved to the data stage |
|---------|-------------------------|
| All (M0) | ≥ 5 practitioner interviews (still needed before public claims about P1's problem; no longer blocks building) |
| P1 M1 | Human-approved gold mappings for test/held-out; baseline metrics in `METRICS.md` (the generator, labelling UI and evaluation harness are still built and tested) |
| P1 M2 | Discovery gate decision (A-0002) |
| P1 M3 | "AI draft beats baseline" and cost per onboarding as measured claims (the comparison runs on sample data as a functional test only) |
| P1 M4 | Test-split metrics; usability test with practitioners |
| P1 M6 | Held-out evaluation |
| P2 G4 | Judge calibration with ≥ 100 human-rated items (the calibration flow itself is built and tested) |
| P3 R0–R3 | Metrics, coverage and backtest results on C-MAPSS or real fleet data. Pipelines run end to end on a synthetic run-to-failure generator; the C-MAPSS adapter is built and its download is a data-stage step (D-0010 still applies before publishing) |

## What does not change
- Evaluation integrity: draft labels never count as headline metrics; held-out data is never used for tuning.
- Governance: the gate, audit, approvals and the LLM gateway are built as planned.
- Build order: Phase 0, then P1 with the minimal gate, then P2, then P3.
