# P1 Onboarding Copilot — app rules

Read `docs/products/p1-onboarding-copilot/` (especially 03, 07, 08, 11) before changing this app.

- The LLM may only produce a `MappingSpec` (JSON validated by `onboarding.domain.spec.MappingSpec`). It must never produce executable code, XPath with functions outside the allow-list, or write to any external system.
- All money arithmetic uses `decimal.Decimal` with explicit rounding (ROUND_HALF_UP, 2 dp) in `onboarding.domain.money`. No floats for amounts.
- Validators (`onboarding.validation`) are the authority. A mapping is never `approved` unless the latest validation run passed and a user with role `approver` approved it.
- Uploaded files are untrusted: size ≤ 10 MB, types CSV/XLSX/XML/JSON, parsed with defused XML, never executed.
- Prompts live in `apps/onboarding/prompts/` with a version header; changing one triggers the eval gate.
- Test fixtures: `apps/onboarding/tests/fixtures/` — synthetic only, each file carries a `SYNTHETIC` marker.
