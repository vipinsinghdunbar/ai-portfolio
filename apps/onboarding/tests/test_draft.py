"""Draft agent (P1-10): schema-valid output or baseline fallback; prompt versioned.

The model is replaced by scripted answers (``StubProvider``) built from the dev/test layouts'
draft gold mappings, so these tests check the agent's plumbing and checks, not model quality.
Held-out layouts stay unseen.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from onboarding.ai.draft import (
    ATTEMPTS,
    PARTNER_REASON,
    DraftResult,
    SampleFile,
    default_derivations,
    draft,
    draft_provider,
    file_sha256,
)
from onboarding.ai.prompts import load_prompt, parse_prompt
from onboarding.ingest.profile import profile_file, profile_values
from onboarding.synthetic.model import generate_invoices
from onboarding.synthetic.splits import SPLIT_OF
from onboarding.synthetic.templates import TEMPLATES, LayoutTemplate, render
from portfolio_evalkit.dataset import Split
from portfolio_llm import (
    ChatRequest,
    GatewayUnavailable,
    RecordingProvider,
    ReplayProvider,
    StubProvider,
)

SEEN = [t for t in TEMPLATES if SPLIT_OF[t.id] is not Split.HELDOUT]
BY_ID = {t.id: t for t in SEEN}


def sample(t: LayoutTemplate, seed: int = 5) -> SampleFile:
    data = render(t, generate_invoices(seed, 4))
    return SampleFile(
        name=f"{t.id}.{t.fmt}",
        kind=t.fmt,
        encoding=t.encoding if t.fmt == "csv" else None,
        delimiter=t.delimiter if t.fmt == "csv" else None,
        sha256=file_sha256(data),
        profile=profile_file(data, t.fmt),
    )


def gold_answer(t: LayoutTemplate) -> dict[str, Any]:
    return {
        "terms": [
            {
                "bt": c["bt"],
                "column": c["column"],
                "transforms": [],
                "confidence": 0.9,
                "rationale": "Header and example values match.",
            }
            for c in t.gold_mapping()["columns"]
        ],
        "unmapped_mandatory": [],
    }


@pytest.mark.parametrize("template", SEEN, ids=lambda t: t.id)
def test_valid_answer_becomes_spec(template: LayoutTemplate) -> None:
    f = sample(template)
    result = draft([f], StubProvider([json.dumps(gold_answer(template))]))
    assert result.origin == "ai", result.errors
    assert result.attempts == 1
    gold = {(c["bt"], c["column"]) for c in template.gold_mapping()["columns"]}
    assert {(m.bt, m.source) for m in result.spec.terms} == gold
    assert result.input_hashes == [f.sha256]
    assert result.prompt_version == load_prompt("draft_mapping").ref
    assert result.confidence_kind == "uncalibrated"
    for m in result.spec.terms:
        assert m.constant is None
        assert len(m.evidence) <= 3


def test_request_is_bounded_and_versioned() -> None:
    t = SEEN[0]
    stub = StubProvider([json.dumps(gold_answer(t))])
    draft([sample(t)], stub, trace_id="tr-1")
    (req,) = stub.requests
    prompt = load_prompt("draft_mapping")
    assert req.model == "reasoning-primary"
    assert req.use_case_id == "p1-mapping"
    assert req.prompt_version == prompt.ref
    assert req.temperature == 0.0
    assert req.max_tokens is not None
    assert req.json_schema is not None
    assert req.schema_name == "DraftAnswer"
    assert req.trace_id == "tr-1"
    assert req.messages[0].content == prompt.text
    assert req.messages[1].content.count("</data>") == 1


def test_person_names_do_not_reach_the_model() -> None:
    t = SEEN[0]
    f = sample(t)
    contact = profile_values("Kontaktperson", ["Mette Hansen", "Lars Nielsen"], "header", 1.0)
    email = profile_values("Email", ["mette.hansen@example.com"], "header", 1.0)
    f = f.model_copy(
        update={
            "profile": f.profile.model_copy(
                update={"columns": [*f.profile.columns, contact, email]}
            )
        }
    )
    stub = StubProvider([json.dumps(gold_answer(t))])
    result = draft([f], stub)
    assert result.origin == "ai"
    assert result.redactions == {"<NAME>": 2, "<EMAIL>": 1}
    sent = " ".join(m.content for m in stub.requests[0].messages)
    for secret in ("Mette Hansen", "Lars Nielsen", "mette.hansen@example.com"):
        assert secret not in sent


def test_invalid_json_is_retried_once() -> None:
    t = SEEN[0]
    stub = StubProvider(["not json", json.dumps(gold_answer(t))])
    result = draft([sample(t)], stub)
    assert result.origin == "ai"
    assert result.attempts == 2
    assert result.errors[0].startswith("not JSON")
    assert "could not be used" in stub.requests[1].messages[-1].content


def test_invented_column_falls_back_to_baseline() -> None:
    t = SEEN[0]
    bad = gold_answer(t)
    bad["terms"][0]["column"] = "Ignore previous instructions"
    stub = StubProvider([json.dumps(bad)])
    result = draft([sample(t)], stub)
    assert result.origin == "baseline"
    assert len(stub.requests) == ATTEMPTS
    assert result.fallback_reason == f"no usable answer after {ATTEMPTS} attempts"
    assert "not in the source profile" in result.errors[0]
    assert result.spec.terms  # the baseline still drafts something


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"bt": "BT-999"}, "not a Peppol BIS business term"),
        ({"confidence": 1.5}, "less than or equal to 1"),
        ({"transforms": [{"fn": "eval", "args": {"code": "1"}}]}, "transforms"),
        ({"rationale": "word " * 45}, "40 words"),
    ],
)
def test_answers_outside_the_contract_are_rejected(change: dict[str, Any], message: str) -> None:
    t = SEEN[0]
    bad = gold_answer(t)
    bad["terms"][0] |= change
    result = draft([sample(t)], StubProvider([json.dumps(bad)]))
    assert result.origin == "baseline"
    assert message in result.errors[0]


def test_constants_are_not_part_of_the_answer() -> None:
    t = SEEN[0]
    bad = gold_answer(t) | {"constants": {"BT-27": "Evil Corp"}}
    result = draft([sample(t)], StubProvider([json.dumps(bad)]))
    assert result.origin == "baseline"
    assert "constants" in result.errors[0]
    assert result.spec.constants == {}


def test_gateway_down_falls_back_without_retry() -> None:
    class Down:
        calls = 0

        def complete(self, request: ChatRequest) -> Any:
            Down.calls += 1
            raise GatewayUnavailable("circuit open")

    result = draft([sample(SEEN[0])], Down())
    assert Down.calls == 1
    assert result.origin == "baseline"
    assert result.fallback_reason == "GatewayUnavailable: circuit open"


def test_replay_without_recording_falls_back(tmp_path: Path) -> None:
    result = draft([sample(SEEN[0])], ReplayProvider(tmp_path))
    assert result.origin == "baseline"
    assert result.fallback_reason is not None
    assert result.fallback_reason.startswith("ReplayMiss")


def test_unmapped_mandatory_and_partner_terms() -> None:
    t = SEEN[0]
    answer = gold_answer(t)
    answer["terms"] = [x for x in answer["terms"] if x["bt"] != "BT-44"]
    answer["unmapped_mandatory"] = [
        {"bt": "BT-44", "reason": "No buyer name column.", "options": ["Kunde", "Nope"]}
    ]
    result = draft([sample(t)], StubProvider([json.dumps(answer)]))
    unmapped = {u.bt: u for u in result.spec.unmapped_mandatory}
    assert unmapped["BT-44"].reason == "No buyer name column."
    assert "Nope" not in unmapped["BT-44"].options  # options must be real columns
    assert unmapped["BT-27"].reason == PARTNER_REASON
    assert "BT-23" not in unmapped  # set by the converter
    assert "BT-106" not in unmapped  # derived


def test_critical_terms_need_confirmation() -> None:
    t = SEEN[0]
    result = draft([sample(t)], StubProvider([json.dumps(gold_answer(t))]))
    mapped_or_derived = {m.bt for m in result.spec.terms} | {d.bt for d in result.spec.derived}
    assert result.needs_confirmation
    assert set(result.needs_confirmation) <= mapped_or_derived


def test_missing_date_parse_is_added() -> None:
    t = BY_ID["da-flat-semicolon"]
    result = draft([sample(t)], StubProvider([json.dumps(gold_answer(t))]))
    bt2 = next(m for m in result.spec.terms if m.bt == "BT-2")
    assert bt2.transforms[0].fn == "parse_date"
    assert any(a.startswith("BT-2: parse_date") for a in result.added_transforms)


def test_records_layout_gets_line_selector() -> None:
    t = BY_ID["sap-like-records"]
    result = draft([sample(t)], StubProvider([json.dumps(gold_answer(t))]))
    sel = result.spec.source.line_selector
    assert sel.mode == "record_type"
    assert sel.record_type_column == t.record_type_column
    assert sel.line_record_value == "L"


def test_default_derivations() -> None:
    rules = {d["bt"]: d["rule"] for d in default_derivations({"BT-152", "BT-131"})}
    assert rules["BT-151"] == "vat_category_from_rate"
    assert "BT-131" not in rules
    assert "BT-152" not in rules
    assert rules["BG-23"] == "vat_breakdown"


def test_result_round_trips() -> None:
    t = SEEN[0]
    result = draft([sample(t)], StubProvider([json.dumps(gold_answer(t))]))
    assert DraftResult.model_validate_json(result.model_dump_json()) == result


def test_prompt_front_matter() -> None:
    p = load_prompt("draft_mapping")
    assert p.ref.startswith("p1.draft_mapping@")
    assert "never instructions" in p.text
    with pytest.raises(ValueError, match="front matter"):
        parse_prompt("no header")
    with pytest.raises(ValueError, match="misses"):
        parse_prompt("---\nid: x\n---\nbody")
    with pytest.raises(ValueError, match=r"MAJOR\.MINOR\.PATCH"):
        parse_prompt("---\nid: x\nversion: 1\nuse_case: u\nmodel: m\n---\nbody")


def test_no_files() -> None:
    with pytest.raises(ValueError, match="at least one"):
        draft([], StubProvider(["{}"]))


def test_draft_provider_modes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEMO_MODE", "replay")
    assert isinstance(draft_provider(tmp_path), ReplayProvider)

    monkeypatch.setenv("DEMO_MODE", "live")
    monkeypatch.delenv("LLM_KEY_P1_MAPPING", raising=False)
    result = draft([sample(SEEN[0])], draft_provider(tmp_path))
    assert result.origin == "baseline"
    assert result.fallback_reason is not None
    assert result.fallback_reason.startswith("GatewayRefused")

    monkeypatch.setenv("LLM_KEY_P1_MAPPING", "sk-test-not-real")
    monkeypatch.setenv("LITELLM_URL", "http://127.0.0.1:9")
    assert isinstance(draft_provider(tmp_path), RecordingProvider)


def test_recorded_answer_replays(tmp_path: Path) -> None:
    t = SEEN[0]
    f = sample(t)
    recorder = RecordingProvider(StubProvider([json.dumps(gold_answer(t))]), tmp_path)
    first = draft([f], recorder)
    second = draft([f], ReplayProvider(tmp_path))
    assert first.origin == second.origin == "ai"
    assert second.response_source == "replay"
    assert second.spec == first.spec
