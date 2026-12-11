# ADR 0002 — Offline-first gate CLI

**Status:** accepted · 2026-12-11

## Context
A gate that depends on a server fails when the server is down and is harder for other teams to adopt.

## Decision
`aigate check` evaluates policies entirely offline from a results bundle and policy file. Recording to the P2 server is optional and retried; the server re-evaluates independently.

## Consequences
- Usable in any repository with no infrastructure.
- Two evaluation paths must stay identical: the same `packages/evidence` code is used by CLI and server; a contract test runs both on shared fixtures.

## Alternatives
Server-side only gate (rejected: availability, adoption); GitHub App (rejected for now: more setup).
