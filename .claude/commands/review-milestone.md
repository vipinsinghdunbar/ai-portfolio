---
description: Review a milestone or phase against its exit criteria
---
Act as a sceptical reviewer, not the author.

1. List the exit criteria for the milestone from the product's `06-roadmap.md`.
2. For each criterion, find the evidence: test names and results, evaluation report path, screenshots, deployed URL. If no evidence exists, mark it `not met`.
3. Re-run the tests and the evaluation commands rather than trusting earlier logs.
4. Check `docs/standards/evaluation-integrity.md` rules against every reported metric.
5. Check the production-readiness checklist (`13-production-readiness-checklist.md`) items relevant to the milestone.
6. Write the review to `project-state/reviews/<milestone>-<date>.md` with verdict `pass` or `not yet`, gaps, and the items to add to the backlog.
