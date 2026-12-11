# Risk register

| ID | Risk | Likelihood | Impact | Mitigation | Owner | Status |
|----|------|-----------|--------|-----------|-------|--------|
| R-01 | Scope creep across three products delays all of them | High | High | Strict phase gates; P1 must ship before P2 full build | Vipin | open |
| R-02 | Evaluation numbers look strong but rest on Claude-drafted labels | Medium | High | Evaluation-integrity standard; human-approved labels only | Vipin | open |
| R-03 | Peppol Schematron does not run in Python | Medium | Medium | Spike F0-S1; Java sidecar fallback | Claude | open |
| R-04 | LLM cost overrun in live demos | Medium | Low | Gateway budgets; replay mode for public demos | Claude | open |
| R-05 | P1 problem not confirmed by practitioners | Medium | High | Discovery gate in Phase 1; fallback domain | Vipin | open |
| R-06 | P3 seen as an academic exercise | Medium | Medium | Planning layer, operations constraints, engineer workflow, honest framing | Vipin | open |
| R-07 | Secrets or personal data leak into the public repository | Low | High | gitleaks pre-commit and CI; synthetic data only; review before making repo public | Claude | open |
| R-08 | Single maintainer: work stalls when Vipin is busy | High | Medium | Persistent state files; Claude can progress non-escalated items | Vipin | open |
