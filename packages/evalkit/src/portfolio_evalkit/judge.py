"""LLM-as-judge runner (through packages/llm) and the heuristic baseline judge.

A judge result carries its calibration key (prompt version, model alias, resolved model).
Gating on judge metrics is allowed only while a calibration with the same key is current
and meets policy (P2-E6-S3); this module produces the key, the policy layer enforces it.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any, Literal

from portfolio_llm import LLMClient, Message
from pydantic import BaseModel, Field


class JudgeVerdict(BaseModel):
    """Output schema the judge model must produce (validated, repaired by the client)."""

    verdict: Literal["pass", "fail"]
    score: int = Field(ge=1, le=5)
    reasons: list[str] = Field(min_length=1)
    cited_spans: list[str] = Field(default_factory=list)


class CalibrationKey(BaseModel, frozen=True):
    """Any change in these three invalidates a calibration."""

    prompt_version: str
    model_alias: str
    resolved_model: str


class JudgeResult(BaseModel):
    """One judged item."""

    verdict: JudgeVerdict
    key: CalibrationKey
    repairs: int
    cost: float | None


class JudgePrompt(BaseModel):
    """Versioned judge prompt. ``template`` uses ``{rubric}``, ``{output}``, ``{reference}``."""

    version: str
    system: str
    template: str
    rubric: str


class LLMJudge:
    """Judge one output against a rubric (and optional reference) with a structured verdict."""

    def __init__(self, client: LLMClient, prompt: JudgePrompt, *, model_alias: str) -> None:
        self.client, self.prompt, self.model_alias = client, prompt, model_alias

    def judge(self, output: str, reference: str = "") -> JudgeResult:
        """Return the verdict for ``output``. Raises the client's errors (never guesses)."""
        user = self.prompt.template.format(
            rubric=self.prompt.rubric, output=output, reference=reference
        )
        result = self.client.structured(
            [
                Message(role="system", content=self.prompt.system),
                Message(role="user", content=user),
            ],
            JudgeVerdict,
            model=self.model_alias,
            prompt_version=self.prompt.version,
        )
        last = result.responses[-1]
        costs = [r.usage.cost for r in result.responses]
        return JudgeResult(
            verdict=result.value,
            key=CalibrationKey(
                prompt_version=self.prompt.version,
                model_alias=self.model_alias,
                resolved_model=last.model,
            ),
            repairs=result.repairs,
            cost=None if any(c is None for c in costs) else sum(c for c in costs if c is not None),
        )

    def metric(self, kind: Literal["pass", "score"] = "pass") -> Callable[[Any, Any], float]:
        """An evalkit metric: prediction is the output, expected is the reference (or None).

        ``pass`` gives 1.0/0.0; ``score`` maps the 1-5 score to 0..1.
        """

        def score(prediction: Any, expected: Any) -> float:
            v = self.judge(str(prediction), "" if expected is None else str(expected)).verdict
            return float(v.verdict == "pass") if kind == "pass" else (v.score - 1) / 4

        return score


_WORD = re.compile(r"[a-z0-9]+")


def heuristic_judge(
    output: str,
    reference: str,
    rule_ids: list[str],
    *,
    min_words: int = 8,
    max_words: int = 120,
    min_overlap: float = 0.2,
) -> JudgeVerdict:
    """Baseline judge (P2 test plan): length window, rule ID mentioned, keyword overlap.

    It exists to show what the LLM judge adds; it is not meant to be good.
    """
    words = _WORD.findall(output.lower())
    ref = set(_WORD.findall(reference.lower()))
    overlap = len(ref & set(words)) / len(ref) if ref else 0.0
    checks = {
        "length": min_words <= len(words) <= max_words,
        "rule_id": any(r.lower() in output.lower() for r in rule_ids) if rule_ids else True,
        "overlap": overlap >= min_overlap,
    }
    passed = sum(checks.values())
    return JudgeVerdict(
        verdict="pass" if passed == len(checks) else "fail",
        score=1 + round(4 * passed / len(checks)),
        reasons=[f"{k}: {'ok' if ok else 'failed'}" for k, ok in checks.items()],
    )
