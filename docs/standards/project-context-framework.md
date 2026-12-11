# Persistent project context and decision-log framework

Claude works across many sessions. All context that matters lives in the repository, never only in a chat.

## Files in `project-state/`

| File | Purpose | Updated |
|------|---------|---------|
| `PROGRESS.md` | Current phase, active milestone, item status table, next three items, blockers | End of every session |
| `DECISIONS.md` | Decision log (append-only) | Whenever a non-trivial choice is made |
| `ASSUMPTIONS.md` | Assumptions register with status | When an assumption is made, confirmed or broken |
| `RISKS.md` | Risk register: likelihood, impact, mitigation, owner, status | Weekly and when a risk changes |
| `SESSION_LOG.md` | One entry per session: goal, done, evidence, problems, next | End of every session |
| `QUESTIONS.md` | Items that need Vipin (escalations), with options and a recommendation | When escalation criteria are met |
| `METRICS.md` | Latest measured metrics per product with links to evaluation reports; `TBD` where not measured | After each evaluation run |

## Decision log entry format

```
## D-0007 · 2026-12-20 · P1 · Mapping spec language
Status: accepted | superseded by D-00xx
Context: why a decision was needed.
Options: A) … B) … C) …
Decision: chosen option.
Rationale: why, including trade-offs.
Consequences: what this commits us to; what becomes harder.
Reversibility: easy | moderate | hard.
Escalated: no | yes (QUESTIONS.md Q-003, answered 2026-12-21).
```

## Assumption entry format

```
## A-0004 · P1 · Partners can supply 3–5 sample files per onboarding
Status: open | confirmed | broken
Evidence: interview notes link, or "none yet".
Impact if wrong: …
Check by: date or milestone.
```

## Session protocol
1. **Start:** read `CLAUDE.md`, `project-state/PROGRESS.md`, last three `SESSION_LOG.md` entries, open `QUESTIONS.md`, and the active product's roadmap and backlog.
2. **Plan:** state the session goal and the backlog items in scope (max three).
3. **Work:** implement → test → review → update docs, one item at a time.
4. **End:** update `PROGRESS.md`, `SESSION_LOG.md`, `METRICS.md` if anything was measured, and commit with message `chore(state): session YYYY-MM-DD`.

## Escalation criteria (when Claude must ask Vipin)
Claude proceeds independently except when a decision:
- spends money beyond the configured budgets, or adds a paid service.
- changes security, authentication or data-protection posture.
- has legal or regulatory implications (licences, GDPR, AI Act interpretation, terms of use).
- changes architecture across products or is hard to reverse.
- changes scope, success criteria, thresholds or the meaning of a metric.
- would publish anything externally (deploy to production, public README claims, posts).
- requires real personal or customer data.

Escalation format in `QUESTIONS.md`: context, options with consequences, recommendation, what Claude will do meanwhile (usually: continue with other items).
