# Definition of Ready and Definition of Done

## Definition of Ready (a backlog item may start when)
- [ ] It has an ID, a user story or technical goal, and testable acceptance criteria.
- [ ] Dependencies are done or mocked with an agreed interface.
- [ ] Data needed for tests exists or the item includes creating it.
- [ ] For AI items: the evaluation method and metric are named; the dataset and labels status are known.
- [ ] For UI items: the screen spec exists in the product's UX document, including empty, loading, error and success states.
- [ ] Open questions are either answered or recorded as assumptions in `project-state/ASSUMPTIONS.md`.

## Definition of Done (an item is done when)
- [ ] Acceptance criteria demonstrably pass (test names listed in the PR description).
- [ ] Unit and integration tests added; coverage thresholds met; CI green.
- [ ] Audit events written for state changes; authorisation enforced and tested (including a negative test).
- [ ] For AI items: evaluation run recorded, results pushed to the evidence API, no regression beyond policy thresholds.
- [ ] For UI items: keyboard navigation and screen-reader labels checked; all four states implemented; responsive at 360 px, 768 px, 1280 px.
- [ ] Docs updated (API, README, ADR if a design choice was made).
- [ ] `project-state/PROGRESS.md` updated; decisions and assumptions logged.
- [ ] Deployed to staging and smoke-tested.
- [ ] No known defects of severity high or critical left open.

## Phase exit
A phase is complete only when every item in its scope meets the Definition of Done **and** the phase exit criteria in the product roadmap are met, with evidence linked in `project-state/PROGRESS.md`.
