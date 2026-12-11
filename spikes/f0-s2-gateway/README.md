# F0-S2 spike: LiteLLM gateway + Langfuse on Docker Compose

**Date:** 2026-12-11 · **Backlog:** F0-S2 · **Decision:** D-0007 · **Question:** Q-004
**Where it ran:** GitHub Actions (`.github/workflows/spike-f0-s2.yml`), run [48810315308](https://github.com/vipinsinghdunbar/ai-portfolio/actions/runs/48810315308).

## Method
`compose.yml` starts Postgres, the LiteLLM proxy (`ghcr.io/berriai/litellm:main-stable`) and Langfuse. LiteLLM serves one **mock model** (`mock_response`, no provider key, no spend) with an artificial price, so budgets can be exhausted. `check.sh` then runs the acceptance checks against the live stack.

## Results (run 48810315308)
| Acceptance check (backlog F0-S2) | Result | Evidence |
|-----------------------------------|--------|----------|
| Call without a key is refused | **pass** | HTTP 401 `auth_error` |
| Use-case virtual key with a budget works | **pass** | HTTP 200 on first call |
| Model outside the key's allow-list is refused | **pass** | HTTP 403 `key_model_access_denied` |
| Budget exhaustion blocks the key | **pass** | HTTP 422 `budget_exceeded` on the next call (cost 0.028 vs budget 0.01) |
| Trace visible in Langfuse | **pass with Langfuse v3 only** | 4 traces via the Langfuse public API |

Memory in use at the end of the run (`docker stats`): LiteLLM ≈ 0.9 GiB, Langfuse web ≈ 1.35 GiB, Langfuse worker ≈ 0.5 GiB, ClickHouse ≈ 0.27 GiB, Postgres ≈ 0.1 GiB, MinIO ≈ 0.09 GiB, Redis ≈ 0.01 GiB. **Total ≈ 3.2 GiB** before any product service.

## Findings
1. **Langfuse v2 (as planned in `infra/compose.base.yml`) does not work with current LiteLLM.** In run 48809345601 LiteLLM logged that Langfuse rejected its export to `/api/public/otel/v1/traces` with HTTP 404, because the OTLP route needs a self-hosted Langfuse server 3.63.0 or newer. No traces arrived.
2. **Langfuse v3 works but needs four extra services:** a separate worker, ClickHouse, Redis and S3-compatible storage (MinIO). That is about 2.2 GiB of the 3.2 GiB above.
3. The `minio/minio` image is no longer published on Docker Hub. The spike uses `cgr.dev/chainguard/minio`.
4. Budget enforcement is immediate (next call after the spend), not delayed by batch writes.
5. `main-stable` is a moving tag (the image used was built 15 hours before the run). Production must pin an image digest.

## Consequence for the plan
The observability stack is heavier than the cost envelope assumed. See Q-004 in `project-state/QUESTIONS.md`.

## Reproduce
Push a change under `spikes/f0-s2-gateway/`, or run the workflow manually once it is on `main`. Locally: `docker compose up -d && ./check.sh out` in this folder.
