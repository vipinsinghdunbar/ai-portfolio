# Questions for Vipin

Format: Q-NNN · date · product · title, then context, options with consequences, recommendation, what Claude does meanwhile, answer.

## Q-001 · 2026-12-11 · All · Hosting provider and domain
Context: Staging and production need an EU host and a domain with subdomains.
Options: A) Hetzner Cloud (CX32 + CX22, about €20/month) with a domain you own; B) another EU VPS; C) local-only until Phase 4.
Recommendation: A, created at the end of Phase 0.
Meanwhile: Claude builds everything to run locally with Docker Compose.
Answer: _pending_.

## Q-002 · 2026-12-11 · All · LLM providers and monthly budget
Context: The gateway needs at least one provider key and a budget ceiling.
Options: A) one hosted provider with EU processing, budget €30/month; B) two providers for fallback, €40/month; C) local open-weights model only (lower quality, no cost).
Recommendation: B for P1 and P2 evaluation comparisons; replay mode for public demos.
Meanwhile: Claude uses recorded responses and a stub provider in tests.
Answer: _pending_.

## Q-003 · 2026-12-11 · P3 · C-MAPSS licence for public demo use
Context: data.gov lists "CMAPSS Jet Engine Simulated Data" as public with a citation, but states no licence (`spikes/f0-s3-cmapss/README.md`). Licences are an escalation item.
Options: A) accept as US-government public data, use it with the citation and attribution text, and note the absence of a stated licence in the P3 README; B) email the NASA contact listed on the catalogue for written confirmation before any public demo; C) switch to another run-to-failure dataset with an explicit licence.
Recommendation: A for development now, plus B before P3 is published (Phase 4); the reply goes in DECISIONS.md.
Meanwhile: Claude continues Phase 0; P3 work does not start before Phase 3.
Answer: _pending_.
