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
