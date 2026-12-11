---
description: Run the release checklist before tagging a production release
---
1. Confirm CI is green on the commit to be tagged.
2. Run `make gate-<product>` and confirm the evidence pack is generated and the gate decision is `pass` (an `override` requires an approved question in `QUESTIONS.md`).
3. Walk through `docs/products/<product>/13-production-readiness-checklist.md`; tick only items with evidence.
4. Confirm the database migration is reversible or has a documented restore path, and that a backup ran in the last 24 hours.
5. Draft release notes (user-facing changes, AI changes with evaluation deltas, known limitations).
6. Production deploys need Vipin's approval: write the request in `QUESTIONS.md` with the checklist result and release notes, then wait.
