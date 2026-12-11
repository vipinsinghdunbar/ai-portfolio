# ADR 0001 — Declarative mapping spec instead of generated code

**Status:** accepted · 2026-12-11

## Context
LLMs can write conversion scripts. Scripts are hard to review, can contain unsafe operations, and drift from approved behaviour.

## Decision
The LLM produces a JSON `MappingSpec` using only allow-listed transformation functions. A deterministic engine executes it.

## Consequences
- Reviewable as a table; diffable between versions; portable to other tools.
- Some exotic layouts need new transformation functions, added by developers with tests.
- Removes a class of security risk (code execution from model output).

## Alternatives
Generated Python with sandboxing (rejected: review burden, residual risk); XSLT generation (rejected: same issue, harder to read).
