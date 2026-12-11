# Questions for Vipin

Format: Q-NNN · date · product · title, then context, options with consequences, recommendation, what Claude does meanwhile, answer.

## Q-001 · 2026-12-11 · All · Hosting provider and domain
Context: Staging and production need an EU host and a domain with subdomains.
Options: A) Hetzner Cloud (CX32 + CX22, about €20/month) with a domain you own; B) another EU VPS; C) local-only until Phase 4.
Recommendation: A, created at the end of Phase 0.
Meanwhile: Claude builds everything to run locally with Docker Compose.
Answer: 2026-12-11 · Vipin delegated the call ("you take the executive decision"). Decision D-0008: option A, Hetzner Cloud in an EU region, servers sized for the Q-004 stack; created at the end of Phase 0 by Vipin (account and payment are his).

## Q-002 · 2026-12-11 · All · LLM providers and monthly budget
Context: The gateway needs at least one provider key and a budget ceiling.
Options: A) one hosted provider with EU processing, budget €30/month; B) two providers for fallback, €40/month; C) local open-weights model only (lower quality, no cost).
Recommendation: B for P1 and P2 evaluation comparisons; replay mode for public demos.
Meanwhile: Claude uses recorded responses and a stub provider in tests.
Answer: 2026-12-11 · Vipin delegated the call. Decision D-0009: option B, two hosted providers for fallback, budget ceiling €40/month enforced by the gateway; provider choice made in F0-5 when keys are created (Vipin creates the accounts).

## Q-003 · 2026-12-11 · P3 · C-MAPSS licence for public demo use
Context: data.gov lists "CMAPSS Jet Engine Simulated Data" as public with a citation, but states no licence (`spikes/f0-s3-cmapss/README.md`). Licences are an escalation item.
Options: A) accept as US-government public data, use it with the citation and attribution text, and note the absence of a stated licence in the P3 README; B) email the NASA contact listed on the catalogue for written confirmation before any public demo; C) switch to another run-to-failure dataset with an explicit licence.
Recommendation: A for development now, plus B before P3 is published (Phase 4); the reply goes in DECISIONS.md.
Meanwhile: Claude continues Phase 0; P3 work does not start before Phase 3.
Answer: 2026-12-11 · Vipin delegated the call. Decision D-0010: option A now, plus option B before P3 is published (Vipin sends the email to NASA).

## Q-004 · 2026-12-11 · All · Tracing stack size versus the hosting budget
Context: F0-S2 showed Langfuse v2 cannot receive traces from current LiteLLM. Langfuse v3 works but adds ClickHouse, Redis, MinIO and a worker; gateway + tracing used ≈ 3.2 GiB RAM before any product service (`spikes/f0-s2-gateway/README.md`). This affects server size and so the monthly cost in Q-001.
Options: A) self-host Langfuse v3 on larger staging and production servers (higher hosting cost, everything stays in the EU on our servers); B) self-host Langfuse v3 only in production and keep staging without tracing (cheaper, but tracing is untested before release); C) drop Langfuse and keep traces in LiteLLM's own spend logs in Postgres with a Grafana dashboard (cheapest and simplest, but loses prompt/trace tooling that the P2 story uses).
Recommendation: A, choosing server sizes when Q-001 is answered, and checking current prices then.
Meanwhile: Claude continues with F0-2 and the other packages, which do not depend on this.
Answer: 2026-12-11 · Vipin delegated the call. Decision D-0011: option A, self-host Langfuse v3 in staging and production.
