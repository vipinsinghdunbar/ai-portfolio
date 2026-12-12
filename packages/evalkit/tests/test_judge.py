"""LLM judge through packages/llm (stub provider) and the heuristic baseline."""

from __future__ import annotations

import json

import pytest
from portfolio_evalkit import (
    CalibrationKey,
    EvalItem,
    JudgePrompt,
    LLMJudge,
    evaluate,
    heuristic_judge,
)
from portfolio_llm import LLMClient, SchemaViolation, StubProvider

PROMPT = JudgePrompt(
    version="judge.v1",
    system="You grade explanations.",
    template="Rubric:\n{rubric}\n\nReference:\n{reference}\n\nAnswer:\n{output}",
    rubric="Plain language; names the rule; says how to fix.",
)
PASS = json.dumps({"verdict": "pass", "score": 5, "reasons": ["clear"], "cited_spans": ["BR-01"]})
FAIL = json.dumps({"verdict": "fail", "score": 2, "reasons": ["vague"]})


def make(answers: list[str]) -> tuple[LLMJudge, StubProvider]:
    stub = StubProvider(answers)
    return LLMJudge(LLMClient(stub, "p2-judge"), PROMPT, model_alias="judge-default"), stub


def test_judge_returns_verdict_and_calibration_key() -> None:
    judge, stub = make([PASS])
    r = judge.judge("BR-01 needs an invoice number; add it.", reference="BR-01")
    assert r.verdict.verdict == "pass"
    assert r.key == CalibrationKey(
        prompt_version="judge.v1", model_alias="judge-default", resolved_model="judge-default"
    )
    req = stub.requests[0]
    assert req.prompt_version == "judge.v1"
    assert req.schema_name == "JudgeVerdict"
    assert "Plain language" in req.messages[1].content
    assert r.cost is None  # the stub reports no cost; never invented


def test_judge_repairs_invalid_output_then_fails_closed() -> None:
    judge, _ = make(['{"verdict": "maybe"}', PASS])
    assert judge.judge("x").repairs == 1
    judge, _ = make(["not json"])
    with pytest.raises(SchemaViolation):
        judge.judge("x")


def test_judge_as_evalkit_metric() -> None:
    judge, _ = make([PASS, FAIL])
    items = [
        EvalItem(id="1", split="dev", input="a", expected="BR-01", synthetic=True),
        EvalItem(id="2", split="dev", input="b", expected="BR-02", synthetic=True),
    ]
    result = evaluate(
        items,
        predict=lambda x: f"explanation {x}",
        metrics={"judge_pass": judge.metric(), "judge_score": judge.metric("score")},
    )
    # Stub answers in call order: item 1 pass metric gets PASS, then every later call FAIL
    # (score 2 maps to 0.25). Draft labels, so results land in draft_only, not the headline.
    scores = [r.scores for r in result.items]
    assert scores[0] == {"judge_pass": 1.0, "judge_score": 0.25}
    assert scores[1] == {"judge_pass": 0.0, "judge_score": 0.25}
    assert result.headline == {}
    assert result.draft_only["judge_pass"].mean == 0.5


def test_heuristic_baseline() -> None:
    good = heuristic_judge(
        "Rule BR-01 failed because the invoice number is missing; add the invoice number.",
        reference="invoice number missing",
        rule_ids=["BR-01"],
    )
    assert good.verdict == "pass"
    assert good.score == 5
    bad = heuristic_judge("Fix it.", reference="invoice number missing", rule_ids=["BR-01"])
    assert bad.verdict == "fail"
    assert bad.score == 1
    assert any("length: failed" in r for r in bad.reasons)
