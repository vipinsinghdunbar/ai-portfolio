# Session log

## 2026-12-11 · Planning
Goal: produce the documentation package.
Done: portfolio roadmap, critical review, shared components, standards, product documents, repository scaffold.
Evidence: files in `docs/` and repository root.
Problems: none.
Next: `/kickoff` to start Phase 0.

## 2026-12-11 · Kickoff
Goal: create the repository, plan Phase 0, complete F0-1.
Done: private repo `vipinsinghdunbar/ai-portfolio` created; Phase 0 plan in `PROGRESS.md`; F0-1 skeleton (uv workspace with 6 packages + 3 apps, pnpm workspace with `web/ui`); pre-commit check-yaml allows Compose tags; deploy workflow gated (D-0005).
Evidence: `make lint`, `make test`, `pip-audit`, `pre-commit run --all-files` all pass locally.
Also: F0-S1 spike done for Schematron (D-0006); F0-S3 findings recorded, licence escalated (Q-003).
Problems: TypeScript 7 unsupported by typescript-eslint → pinned TS 6 (D-0004). Build environment cannot reach data.nasa.gov, docs.oasis-open.org or pull container images, so F0-S2, the C-MAPSS download and the XSD check are deferred.
Next: F0-S2 on a capable machine; F0-2, F0-4.

## 2026-12-11 · F0-S2 in CI
Goal: run the gateway spike in GitHub Actions (Vipin chose CI over his machine).
Done: spike stack + checks + workflow; all five checks pass with Langfuse v3 (run 48810315308).
Evidence: `spikes/f0-s2-gateway/README.md`.
Problems: Langfuse v2 incompatible with current LiteLLM tracing; minio/minio image gone from Docker Hub; tracing stack ≈ 3.2 GiB RAM → Q-004.
Next: F0-2, F0-4, F0-7.

## 2026-12-11 · Shared packages
Goal: F0-2, F0-4, F0-7 on `feat/f0-shared-packages`, aimed at plug-and-play (D-0012).
Done: core (settings, structlog, problem+json, request IDs, health/readiness, ULIDs, UTC, pagination); audit (append-only via grants + triggers); evalkit (JSONL format, split and label guards, bootstrap CIs, results bundle 1.0, report with sample-data notice).
Evidence: 63 tests pass against Postgres 16 (CI mode), 100% line coverage; `make lint` clean.
Problems: loggers bound at import time ignored later structlog config → loggers now created at call time.
Next: F0-5 llm, F0-6 evidence + aigate check, F0-3 auth.

## 2026-12-12 · Merge Phase 0 and P1 M1 stack
Goal: merge PRs 3 to 12 in order once CI is green (Vipin approved merging own PRs when green).
Done: squash-merged #3 llm, #4 evidence/aigate, #5 auth, #6 web/ui, #7 infra, #8 evalkit judge, #9 BT catalogue, #10 synthetic generator, #11 baseline; #12 splits + eval runner carries this entry. Each branch was updated from main, re-checked locally (ruff, mypy, pytest against Postgres 16) and green in CI before merge.
Evidence: GitHub PR history; gate jobs skip cleanly (exit 3, no evaluator registered yet) now that aigate is on main.
Problems: stacked squash merges conflict on PROGRESS.md, uv.lock and onboarding dependencies; resolved by taking main's state rows and the union of dependencies, then `uv lock`.
Next: P1-D3 labelling UI, P1-1 CRUD; F0-10 waits on Q-001.

## 2026-12-12 · P1-D3 gold-label review
Goal: let Vipin approve draft gold mappings so they can count in headline metrics.
Done: onboarding DB foundation (settings, engine, first Alembic migration with audit/auth/decision tables), labels service + API + `/api/v1/me`, `python -m onboarding.labels status|apply`, web/onboarding app (queue, review, approve with confirmation, reject with note, token sign-in).
Evidence: 16 Postgres-backed tests incl. migration down/up and append-only decisions; 10 Vitest tests with axe; local Chromium run approved one layout through the UI and wrote one audit row. Screenshots in project files.
Problems: none open. Approvals themselves are Vipin's step; no gold label is approved yet.
Next: P1-1 onboarding CRUD.

## 2026-12-12 · P1-1 onboarding CRUD
Goal: PRD E1 (create, list, archive/restore) with authz and audit.
Done: `onboarding` table (Alembic 0002), service with optimistic locking, `/api/v1/onboardings` routes, shared `onboarding.testing.migrated_schema` for Postgres tests.
Evidence: 13 integration tests (validation, roles/scopes, search with literal wildcards, paging, stale If-Match 409, archive/restore audit trail); full suite 328 passed, `make lint` clean.
Problems: none.
Next: P1-2 upload + storage.

## 2026-12-12 · P1-2 upload + storage
Goal: PRD E2-S1 with the backlog's security tests.
Done: `ingest/upload.py` checks, `LocalFileStorage`, `sample_file` (Alembic 0003), files API (upload/list/delete), uploads volume in compose, Caddy body cap.
Evidence: 45 unit/security tests (all 22 synthetic layouts accepted; XXE, billion laughs, zip bomb, oversize, disguised types, path tricks refused) + 4 Postgres API tests; full suite 377 passed; `make lint` clean.
Problems: Starlette parses the whole multipart body before the handler, so the hard limit on request size is the proxy's (Caddy 11 MB); logged as debt for local runs without Caddy.
Next: P1-3 profiler.

## 2026-12-12 · P1-3 profiler
Goal: PRD E2-S2 and technical design §6.1.
Done: `ingest/profile.py`, readers expose rows/records, `file_profile` (Alembic 0004), profile computed at upload, GET profile and PATCH structure correction.
Evidence: 24 unit tests (structure on dev+test layouts, 5,000-row timing) + 1 API test; full suite 402 passed; dev-split figures in METRICS.md, labelled sample data.
Problems: integrity note — while developing, one ad-hoc script printed profiler results for all 22 layouts, held-out included, before a confidence rule was added (constant low-cardinality columns → 0.5). The rule was motivated by the same pattern on dev layouts (VAT columns), and tests and metrics use dev/test only. Recorded so held-out results for the profiler can be read with that in mind.
Next: P1-4 MappingSpec.

## 2026-12-13 · P1-4 MappingSpec + transforms
Goal: backlog P1-4 (allow-list enforced, property tests, regex guard).
Done: `domain/spec.py`, `domain/transforms.py`, `domain/money.py`, generated `spec.schema.json`; added `regex` (timeouts) and `types-regex`.
Evidence: 47 tests (Hypothesis: 300 decimal round-trips over 7 separator pairs, 300 "never guesses" cases, 200 date round-trips, bounded regex runtime); full suite 449 passed; `make lint` clean.
Problems: Python's `re` has no timeout, so the guard uses the `regex` package for evaluation; patterns are still compiled with both.
Next: P1-5 conversion engine.

## 2026-12-13 · P1-5 conversion engine
Goal: backlog P1-5 (determinism test with 100 identical hashes; UBL element order per BIS).
Done: `engine/source.py`, `engine/convert.py`, `engine/canonical.py`; spec gains `derived`, `credit_note_sign` and `scheme_id` (A-0106); catalogue build also writes `ubl_layout.json` (element order and BT paths for Invoice and CreditNote from the pinned BIS syntax); added `lxml` and `lxml-stubs`.
Evidence: 31 tests; full suite 481 passed, coverage 97%; `make lint` clean. End-to-end tests use dev and test layouts only, through specs built from the draft gold mappings.
Problems: output is not yet schema- or Schematron-checked; that is P1-6. The local Postgres was stopped by removing its pid file while running; restarted.
Next: P1-6 validators.

## 2026-12-13 · P1-6 validators
Goal: backlog P1-6 (pinned versions; results match reference on official examples).
Done: `onboarding.validation` (validator, fetch, manifest, VERSION.json); CI fetches the artefacts before tests; the image build fetches and compiles them; `spec_from_gold` moved to `onboarding.synthetic.gold_spec`; `scheme_id` also allowed for BT-30/BT-47 (ICD), as DK-R-014 requires.
Evidence: full suite 509 passed; official Peppol unit tests 369/369, examples 10/10 (METRICS.md).
Problems: the synthetic generator used unit code `ROL`, which is not in UN/ECE Rec 20/21 (BR-CL-23); changed to `XRO` (roll). This changes rendered files and the gold mapping of the Danish/English unit layouts; no gold label was approved yet, so no approval is invalidated. Maven Central answers Python's default client with 429, so fetch uses httpx with retries.
Next: P1-7 reconciliation.

## 2026-12-13 · P1-7 reconciliation
Goal: backlog P1-7 (property tests: balanced invoices pass, perturbed ones fail with the correct rule).
Done: `validation/reconcile.py` (nine REC-* rules, PRD E4-S2) as the `reconcile` layer of `Validator`; findings types moved to `validation/findings.py`.
Evidence: 8 new tests incl. two Hypothesis properties; the 10 official BIS examples reconcile (allowances, charges, credit note); full suite 516 passed; `make lint` clean.
Problems: Hypothesis found that a unit-price change smaller than the rounding step can leave the rounded line net unchanged, which is correct behaviour; the test now expects no finding in that case. Integrity note: one ad-hoc check ran converter + reconciliation over all 22 layouts, held-out included (0 findings); nothing was changed because of it, and tests use dev layouts only.
Next: P1-8 conversion jobs + results API.

## 2026-12-13 · P1-8 conversion jobs + results API
Goal: backlog P1-8 (job states; partial failures surfaced).
Done: Alembic 0005/0006, `service/mappings.py`, `service/conversions.py`, `jobs.py` (procrastinate app, task `onboarding.convert`, sync deferrer), `api/conversions.py`; onboarding worker on by default in Compose (A-0108).
Evidence: 8 integration tests (success, partial with an unreadable file and invalid invoices, reconciliation issue mapped to its source row, no files, missing artefacts, spec changed after queueing, duplicate refused, roles and locking, real Postgres queue + worker); full suite 524 passed, coverage 96%; `make lint` clean.
Problems: procrastinate's async connector cannot defer from sync request handlers, so the API defers through a separate opened app with `SyncPsycopgConnector`, by task name.
Next: P1-9 context builder + PII filter.


## 2026-12-13 · P1-9 context builder + PII filter
Goal: backlog P1-9 (PII test set: emails/phones/names redacted; token budget respected).
Done: `onboarding.ai.pii` (redact, is_person_column) and `onboarding.ai.context` (build_context, baseline_columns, escape_data, estimate_tokens); A-0109.
Evidence: 48-case synthetic PII set: 25/25 PII items redacted, 42/42 non-PII values kept (METRICS.md, sample data); 25 context tests on dev and test layouts (fit the default budget, one escaped `<data>` block, injection text escaped, trimming order, too-small budget raises, deterministic); full suite 599 passed; `make lint` clean.
Problems: a first check on synthetic layouts showed "Line Amount" redacted as a name (Line is a Danish given name). Ambiguous given names (line, per, mark, frank, grace, bo) were removed and phrases containing invoice words are skipped; regression cases added to the set. The PII set was written by me together with the filter, so its result shows the filter meets its own cases, not real-world recall.
Next: P1-10 draft agent.

## 2026-12-13 · P1-10 draft agent (core)
Goal: backlog P1-10 (schema-valid output or baseline fallback; prompt versioned; recorded responses saved for replay).
Done: prompt file + loader (`ai/prompts.py`), `ai/draft.py` (draft, assemble, baseline_answer, draft_provider), `REPLAY_ROOT` setting, `portfolio-llm` dependency for the app; A-0110. The draft job and API follow in a second PR.
Evidence: 39 tests using scripted answers built from dev/test draft gold mappings (plumbing, checks, retry, fallback, PII kept out of requests, record then replay); full suite 638 passed; `make lint` clean. No model was called: there is no provider key, so model quality is TBD (not yet measured) until P1-11.
Problems: a first smoke run built scripted answers for all 22 layouts, held-out included, which showed that some exports carry seller columns; the same holds for three dev layouts (da-records, dynamics-like-csv, generic-xml-en), and the agent now allows mapping seller terms from columns. Nothing was tuned on held-out data; the tests use dev/test layouts only.
Next: P1-10 draft job + API.

## 2026-12-13 · P1-10 draft job + API
Goal: finish P1-10 (PRD E3-S1 AC1 background job with progress, AC6 audit fields).
Done: Alembic 0007 `draft_run`, `service/drafts.py`, task `onboarding.draft` on queue `drafts`, `mappings:draft` route (as in technical design §5), draft jobs in `GET /jobs/{id}` with a `stage`, `GET /draft-runs/{id}`; Compose worker serves both queues and keeps recordings in a volume (`REPLAY_ROOT`).
Evidence: 5 integration tests (AI draft becomes a mapping with prompt version, input hash and audit; gateway down → baseline; replay without recordings → baseline; 409 without samples and for a second queued draft; roles and 404); full suite 643 passed; `make lint` clean.
Problems: none open. The first route name (`/drafts`) did not match the design's `mappings:draft`; renamed before the PR.
Next: P1-11 draft evaluation on dev.

## 2026-12-13 · P1-16 onboarding screens (S1–S3)
Goal: backlog P1-16 (states implemented; Playwright tests).
Done: onboarding list, new-onboarding dialog and samples step in `web/onboarding`; `FormDialog` in `@portfolio/ui`; label review moved to `LabelsApp` under `#/labels`; `pnpm e2e` (Playwright, fake API) added to CI; A-0111.
Evidence: web tests 26 (onboarding) + 66 (ui) passed; `pnpm lint` and `pnpm typecheck` clean; Playwright 14/14 steps in light and dark with 0 serious/critical axe findings (local Chromium 1.63).
Problems: P1-11 (draft evaluation) is waiting on an LLM provider key from Vipin, so P1-16 came first. i18n keys are not set up yet (logged as debt).
Next: P1-15 library matching or P1-17 workbench (P1-17 depends on the S4 prototype review in the UX spec §8).

## 2026-12-14 · Shareable demos of the three products
Goal: a link Vipin can send to recruiters: live demo per product plus a polished GitHub README (D-0015).
Done: `demos/site` page with overview, Onboarding Copilot, Release Gate and Risk Planner views; snapshot scripts `demos/build/p1_snapshot.py` and `p2_snapshot.py`; `check_p2_parity.mjs`; `.github/workflows/pages.yml` (actions pinned to SHAs); README rewritten with status table and screenshots in `docs/images/`.
Evidence: JS gate equals Python gate on 6/6 presets (outcome, status, blocking, reason); P1 snapshot uses dev layouts only (asserted); Playwright at 1280 and 400 px in light and dark: no horizontal overflow, no console errors. Secrets scan of all history with gitleaks 8.28.0: one false positive (empty variable names in `.env.example`).
Problems: 25 squash-merge commits carry Vipin's personal e-mail as author; asked Vipin before the repository goes public. Gate CI job still skips until evaluators are registered, so the page says so.
Next: make the repository public and enable Pages once Vipin answers; then P1-11 when a provider key exists.

## 2026-12-14 · Demo: try with your own data, reviews
Goal: Vipin wants visitors to read what each tool does and why, run it on sample data or their own file, and leave a review.
Done: repo public and Pages live (Vipin changed the settings; this session's proxy refuses settings writes); history rewritten so no commit carries his personal e-mail. Each tool view has What / Why / Who, a "Try it with your own file" panel and a review band. P1: `site/p1-baseline.js`, a browser port of the baseline mapper (CSV reader, unpivot, type inference, rapidfuzz token-set ratio, scipy's shortest-augmenting-path assignment). P2: paste a bundle and a policy (YAML via vendored js-yaml 4.1.0). P3: upload a fleet CSV with p10/p50/p90. Reviews go to the GitHub issue form `review.yml` (Vipin's choice). `.gitignore` no longer hides `demos/build` (PR 26 shipped without its scripts).
Evidence: `check_p1_parity.mjs` 9/9 dev CSV layouts identical (columns, kinds, pairs, scores); `check_p2_parity.mjs` 6/6; Playwright at 1280 and 400 px: own-data flows work, no overflow, no console errors.
Next: P1-11 when a provider key exists.

## 2026-12-15 · Sample data that runs for every tool
Goal: Vipin asked for sample data in each tool that a visitor can load, run and follow step by step.
Done: P3 now trains a baseline and a model on synthetic engines in the browser, scores them against the true remaining life, calibrates intervals and plans the fleet from them (D-0016, A-0112). P2 opens with "Check a model release on sample data": three candidates, real scores, hashed evidence, the real `p3-rul` policy. Tours for both rewritten to follow the run. P1 already ran real pipeline output with one-click samples; unchanged.
Evidence: `check_release_parity.py` 6/6 and `check_p2_parity.mjs` 6/6; both added to the CI python job. Playwright at 1280 and 400 px: train, plan, approve, own CSV, three gate candidates, risk-assessment toggle, tours: no console errors. Measured values describe synthetic data only (no METRICS entry).
Problems: the first drift measure (PSI on wear features) flagged drift on every fleet because in-service engines have shorter histories than run-to-failure ones; moved to healthy-state sensor readings. In-sample intervals with depth-3 trees still covered ~93%, so the flawed candidate uses deep trees, which memorise training engines (coverage 33%).
Next: P1-11 when a provider key exists.

## 2026-12-16 · Portfolio v4 design and blog
Goal: Vipin asked for a redesign that borrows one pattern each from Linear, Stripe, Vercel, Raycast, Framer, Notion, Resend, Clerk and Anthropic, plus a Blog section.
Done: new home (one-line hero over an animated gate run that tilts flat on scroll, marquee, problem-then-what-you-get product rows with framed in-use shots, inline try-its using the real baseline mapper and the real `p1-mapping` policy, animated flow diagram, policy-as-code samples, latest posts), glass header, product-page heads restyled, `#blog` list and `#blog/<slug>` posts from `showcase/site/blog/posts.js` (3 seed posts on how P1, P2 and P3 were built). Original markup and CSS; no assets or code taken from the reference sites.
Evidence: axe-core 4 (WCAG 2 A/AA) on home, blog, a post and all four product pages, light and dark, with and without reduced motion: 0 violations after fixing two (stamp text contrast, marquee scroll region). Playwright at 1440 and 390 px: no console errors. Screenshots in project files `screenshots/portfolio-v4/`.
Problems: the reference sites were not studied live (the build environment's network allows only package and code hosts); patterns were applied from general knowledge of those sites.
Next: Vipin reviews the post wording (published under his name), then merge after PR 31.

## 2026-12-17 · Portfolio v5: clearer products, motion that explains
Goal: Vipin's review of v4: drop the corner badge, explain the "PASS" window, put Network Desk in Try our products, cut text on product pages (Onboarding Copilot and Release Gate first), arrows off the How I build diagram, a nav that shows the section in view, smoother transitions, a flowchart per product, try-its that explain themselves, animated charts and numbers, a filled gap in the Risk Planner's step 2, a clear "you are in Release Gate" signal, a LinkedIn link.
Done: hero name pill removed; the gate window has a caption and a plain stamp ("safe to ship"). Try our products has one tab per product: Risk Planner (illustrative sample engines, life range, 14-day risk, risk in euros, plan strip) and Network Desk (fictional sample network drawn as warm paths to a company, plus this week's action; also on the Network Desk page). Flow diagrams have no arrowheads; the fail label sits clear of the loop. Each product page: sticky product bar in the product's colour, product icon, an animated "How it works" flowchart in place of the problem/how text, a numbered stepper that jumps and lights up on scroll, shorter copy. Count-up numbers, animated bars, sparklines, plan chips and a new predicted-vs-true chart with hover tooltips. Scroll-spy nav with a sliding indicator, smooth in-page jumps, view fade-ins. LinkedIn button in Contact, hidden until Vipin sends the URL. Card images for P1 and the gate retaken.
Evidence: axe-core 4 on home (every tab) and all four product pages, light and dark: 0 violations (after fixing one: stepper items had role=button on li, now buttons inside). `check_p2_parity.mjs` 6/6 and `check_release_parity.py` 6/6. Playwright at 1440 and 390 px, light and dark: no console errors. Lighthouse not re-run.
Problems: the LinkedIn URL is not in the repository; asked Vipin.
Next: Vipin reviews; then the about-me text he will send.

## 2026-12-17 · Portfolio v6: product stories and motion
Goal: Vipin's review of v5: smoother home flow with a clear break per product, fewer boxes in Try our products, an animated CEO-level story per product in place of the unclear output images, one travelling dot in flows, typed code, a product page that shows only that product, several sample partner files, Risk Planner training made visible with its chart and numbers explained, Network Desk Try going straight to the tool, blog visuals, a Certifications section.
Done: products on the home page scroll sideways on desktop with a 01/04 counter (vertical on mobile and under reduced motion); right-side section rail. Each product hero is a 4-scene story (problem, what it costs, what it does, result) with progress bars, auto-advance and pause on hover; values in stories are labelled illustrative, synthetic or fictional. Flows: one dot lights each step in turn; Release Gate keeps arrows. Code windows type out. Product bar shows only the current product plus Try it. P1: six sample-file cards (four pipeline layouts, two own-CSV samples), scores count up. P3: training runs as visible steps and panels unblur as each finishes; RMSE and the 90% range explained; clicking a chart point or table row explains that engine. Network Desk Try opens `network-desk/` directly. Blog cards and posts have per-product art. Certifications band is hidden with data-fill slots until Vipin sends the list.
Evidence: axe-core 4 on home and four product pages, light and dark: 0 violations. `check_p2_parity.mjs` 6/6, `check_release_parity.py` 6/6. Playwright 1440 px and iPhone 13: no page errors, no horizontal overflow. Screenshots in project files `screenshots/portfolio-v6/`. Lighthouse not re-run.
Next: Vipin sends LinkedIn URL, about-me text and certifications.

## 2026-12-17 · Portfolio v7: motion that tells the story
Goal: Vipin's review of v6: show the best transition examples from research; in flows only the highlighted step should move and the light should move with the motion; bars and numbers at the same speed; page and product changes as one fluid transition; a simulated review by five expert critics plus users; a story film in each product snap on the home page; a home page that says where the visitor has landed.
Done: flowSVG/runFlow rewritten (one light, glow hand-over, orbit and ring only on the lit step, no dashed-line animation on other steps, colour follows the next step). countUp animates the paired bar on the same clock and curve, no scramble. navTo wraps route() in document.startViewTransition with shared names for the product title and story (vt-title, vt-vis), direction-aware root slides, header held still, Back to products lands on the same sideways card (hsGo). Next product band on each product page. Home cards show the story instead of screenshots; stories gained a pause button, scene slide and push-in. Hero: name pill with role, new sub line, "On this site" index of four products plus How I build, Blog, About, Contact. Research note and simulated reviews in a Claude Doc (all reviews labelled simulated).
Evidence: axe-core 4 on home and four product pages, light and dark: 0 violations. Playwright 1440 px and iPhone 13: no page errors; bar width vs number sampled at 5 points during the count (0.218/0.22, 0.485/0.49, 0.669/0.67, 0.784/0.78, 0.800/0.80). `check_p2_parity.mjs` ok. Walkthrough video and screenshots in project files `screenshots/portfolio-v7/`. Lighthouse not re-run.
Problems: `check_p1_parity.mjs` needs VALIDATION_ROOT and `check_release_parity.py` needs the uv env here; both left to CI (index.html release logic unchanged).
Next: Vipin reviews; LinkedIn URL, about-me text and certifications still outstanding.

## 2026-12-17 · Portfolio v8: colour schemes and stacked products
Goal: Vipin liked v7 and asked for different colour schemes to compare, and said the products do not move smoothly on the home page.
Done: brand gradients, mesh and base colours moved to variables; four schemes (Indigo current, Ember, Forest, Graphite) selectable with `?scheme=`, with a preview picker under `?schemes`. The sideways scroll-jacked showcase is replaced by sticky stacking cards on native scroll. v6/v7 merged earlier today (main 90b4770, 93f4cff); the first Pages run failed on artifact fetch, a rerun made duplicate artifacts, a fresh dispatch deployed.
Evidence: axe-core 4 on home and four product pages, light and dark, motion on and off: 0 violations (two Risk Planner findings during training were pre-existing on main and are fixed). Headless frame timing during a scripted scroll: no frames over 25 ms for old or new, so the gain is the feel of native scroll, not a measured frame-rate change. Screenshots and videos in project files `screenshots/portfolio-v8/`.
Then: Vipin picked Graphite; it is now the only scheme and the picker is gone. Dark hero mesh dimmed for contrast (axe flagged 2.96:1 behind the headline).

## 2026-12-17 · Faster story films and test walkthroughs
Goal: Vipin asked for a walkthrough of how to test each product, and said the story films are too slow.
Done: each story scene now lasts 2.2 to 3.6 s depending on caption length (was a flat 4.6 s); scene entrances and transitions about 40% shorter. Each product page has a collapsed "How to test it, in 4 steps" box at its Try section. Full walkthroughs for Vipin in a Claude Doc.
Evidence: measured scene changes on the Release Gate film: 2.95 s, 2.95 s, 2.62 s (was 4.6 s each). axe-core 4 on home and four product pages, light and dark: 0 violations. Playwright: no page errors.

## 2026-12-17 · Portfolio v11: pitch, playable stories, new blog voice
Goal: Vipin's round: no dates on the blog and posts on relevant AI and innovation topics in a simple, funny, critical voice; arrows on the Network Desk build flow; each product page should explain the idea like a pitch to a CEO; his contact email; a fresh storytelling idea for the product images that makes people want to try; a look at right-to-left scrolling.
Done: a "The pitch" block on each product page (the problem as a headline, then why it matters now, how I solve it, what changes). Regulatory facts used: ViDA makes structured e-invoicing mandatory for intra-EU B2B from 1 July 2030 (adopted March 2025); the EU AI Act high-risk rules moved to December 2027 by the digital omnibus. The 4-scene story films are replaced by playable stories: the problem as scattered pieces, a cursor shows the button, pressing it sorts each piece into its answer, then "Your turn: try it" (values labelled illustrative or fictional). Network Desk build flow uses arrowheads. Email in Contact and About. Blog: dates removed, three build posts replaced by four short opinion posts (Release Gate, Onboarding Copilot, Risk Planner, Network Desk), blog header "AI, minus the hype." Sideways products prototype under `?scroll=side` (scroll-driven animation off the main thread where supported, scroll handler elsewhere); the default stays the stacked cards.
Evidence: axe-core 4 on home and four product pages, light and dark, plus `?scroll=side`, the blog list and a post: 0 violations. Playwright 1440 px and 390 px: no page errors. Videos and screenshots in project files `screenshots/portfolio-v11/`.
Next: Vipin reviews post wording (they publish under his name), picks a blog cadence, and decides whether sideways scrolling replaces the stacked cards.
