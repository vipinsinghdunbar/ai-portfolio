"""AI draft agent (P1-10, PRD E3-S1, technical design §6.3).

Single-pass structured generation, not an agent loop:

1. build the bounded, redacted context (``ai.context``);
2. ask ``reasoning-primary`` through ``packages/llm`` for a :class:`DraftAnswer` (temperature 0,
   JSON schema, bounded output);
3. check the answer: schema, columns that exist in the profile, catalogue and level (through
   :class:`MappingSpec`); on failure retry once with the error message;
4. otherwise, or when the gateway is unavailable, has no key, or replay has no recording, fall
   back to the non-AI baseline and say why.

The model only chooses (term, column, transforms) pairs with a confidence and rationale. The
source block (format, separators, invoice key, line selector) comes from the profile, totals
the converter can compute are derived by fixed rules, and constants never come from the model:
seller details the export lacks belong to the partner record.
"""

from __future__ import annotations

import hashlib
import json
import os
from collections import Counter
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Annotated, Any, Literal

from portfolio_core.settings import DemoMode
from portfolio_llm import (
    ChatRequest,
    ChatResponse,
    GatewayRefused,
    LLMError,
    Message,
    Provider,
    RecordingProvider,
)
from portfolio_llm.client import client_from_env
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from onboarding.ai.baseline import SourceColumn, map_columns, suggest_transform
from onboarding.ai.context import CONTEXT_VERSION, Context, baseline_columns, build_context
from onboarding.ai.pii import redact
from onboarding.ai.prompts import load_prompt
from onboarding.domain import BusinessTerm, load_catalogue
from onboarding.domain.spec import MappingSpec, Transform, term_level
from onboarding.ingest.profile import ColumnProfile, FileProfile

DRAFTER_VERSION = "1.0.0"
PROMPT_NAME = "draft_mapping"
MAX_OUTPUT_TOKENS = 4096
ATTEMPTS = 2  # the first answer plus one retry with the error (PRD E3-S1 AC2)

# Set by the converter (CustomizationID, ProfileID) or the same element as another term.
SYSTEM_TERMS = frozenset({"BT-23", "BT-24", "BT-111"})
# Seller details the export lacks come from the partner record (onboarding form, P1-16).
PARTNER_TERMS = frozenset({"BT-27", "BT-30", "BT-31", "BT-34", "BT-40"})
PARTNER_REASON = "comes from the partner record (onboarding form), not from the export"
RETRY_INSTRUCTION = (
    "Your previous answer could not be used: {error}. Answer again with one JSON object for "
    "the same schema, fixing only that problem."
)


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class DraftTerm(_Strict):
    """One pair the model proposes."""

    bt: str = Field(pattern=r"^BT-\d{1,3}$")
    column: str = Field(max_length=200)
    transforms: list[Transform] = Field(default_factory=list, max_length=10)
    confidence: float = Field(ge=0, le=1)
    rationale: str = Field(max_length=400)


class DraftUnmapped(_Strict):
    bt: str = Field(pattern=r"^BT-\d{1,3}$")
    reason: str = Field(max_length=400)
    options: list[Annotated[str, Field(max_length=200)]] = Field(default_factory=list, max_length=5)


class DraftAnswer(_Strict):
    """What the model must return (the MappingSpec subset it is allowed to choose)."""

    terms: list[DraftTerm] = Field(max_length=120)
    unmapped_mandatory: list[DraftUnmapped] = Field(default_factory=list, max_length=60)


class SampleFile(BaseModel):
    """A stored sample with its profile, as the draft job loads it."""

    name: str
    kind: Literal["csv", "xlsx", "xml", "json"]
    encoding: str | None = None
    delimiter: str | None = None
    sha256: str
    profile: FileProfile


class DraftError(ValueError):
    """The model's answer cannot be turned into a valid spec."""


class DraftResult(BaseModel):
    """The draft spec and everything needed to audit it (PRD E3-S1 AC6)."""

    spec: MappingSpec
    origin: Literal["ai", "baseline"]
    fallback_reason: str | None = None
    model: str | None = None
    prompt_version: str
    context_version: str = CONTEXT_VERSION
    drafter_version: str = DRAFTER_VERSION
    input_hashes: list[str]
    attempts: int = 0
    errors: list[str] = Field(default_factory=list)
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost: float | None = None
    response_source: str | None = None
    context_tokens: int | None = None
    redactions: dict[str, int] = Field(default_factory=dict)
    needs_confirmation: list[str]
    """Mapped or derived critical terms: always confirmed by a human (PRD E3-S1 AC4)."""
    added_transforms: list[str] = Field(default_factory=list)
    confidence_kind: Literal["uncalibrated"] = "uncalibrated"
    """Confidence is the model's own (or the baseline score) until P1-12 calibrates it."""


# ---- source block and fixed rules --------------------------------------------------------


def _columns(files: Sequence[SampleFile]) -> dict[str, ColumnProfile]:
    out: dict[str, ColumnProfile] = {}
    for f in files:
        for c in f.profile.columns:
            out.setdefault(c.name, c)
    return out


def _separators(profile: FileProfile) -> tuple[str, str]:
    votes: Counter[tuple[str, str]] = Counter()
    for c in profile.columns:
        if c.kind == "decimal" and c.format.get("decimal"):
            votes[(c.format["decimal"], c.format.get("thousands", ""))] += 1
    if not votes:
        return ".", ""
    return votes.most_common(1)[0][0]


def _selector(profile: FileProfile) -> dict[str, Any]:
    if profile.structure == "records":
        col = next((c for c in profile.columns if c.name == profile.record_type_column), None)
        line_value = next(
            (v for v in (col.examples if col else []) if v != profile.header_record_value), None
        )
        return {
            "mode": "record_type",
            "record_type_column": profile.record_type_column,
            "line_record_value": line_value,
        }
    return {
        "mode": {"flat": "rows_per_line", "wide": "repeated_columns", "nested": "nested"}[
            profile.structure
        ]
    }


def source_block(files: Sequence[SampleFile]) -> dict[str, Any]:
    """Source settings from the first sample (all samples of a draft share one layout)."""
    first = files[0]
    prof = first.profile
    decimal, thousands = _separators(prof)
    return {
        "format": first.kind,
        "encoding": first.encoding if first.kind == "csv" else None,
        "delimiter": first.delimiter if first.kind == "csv" else None,
        "decimal_separator": decimal,
        "thousands_separator": thousands,
        "invoice_key": [prof.invoice_key] if prof.structure == "flat" and prof.invoice_key else [],
        "line_selector": _selector(prof),
    }


def default_derivations(mapped: set[str]) -> list[dict[str, Any]]:
    """Totals and line fields the converter computes when no column carries them."""
    rules: list[dict[str, Any]] = [
        {"bt": "BG-23", "rule": "vat_breakdown", "exemption_codes": {"AE": "VATEX-EU-AE"}}
    ]
    for bt, rule in (
        ("BT-106", "sum_lines"),
        ("BT-109", "sum_lines"),
        ("BT-110", "sum_vat_breakdown"),
        ("BT-112", "net_plus_vat"),
        ("BT-115", "payable"),
        ("BT-126", "line_sequence"),
        ("BT-131", "quantity_times_price"),
    ):
        if bt not in mapped:
            rules.append({"bt": bt, "rule": rule})
    if "BT-152" in mapped and "BT-151" not in mapped:
        rules.append(
            {
                "bt": "BT-151",
                "rule": "vat_category_from_rate",
                "table": {"25": "S", "0": "Z"},
                "cross_border_zero": "AE",
            }
        )
    elif "BT-151" in mapped and "BT-152" not in mapped:
        rules.append(
            {
                "bt": "BT-152",
                "rule": "vat_rate_from_category",
                "table": {"S": "25", "Z": "0", "AE": "0", "E": "0", "K": "0"},
            }
        )
    return rules


def _is_iso(values: Sequence[str]) -> bool:
    try:
        for v in values:
            if v.strip():
                datetime.strptime(v.strip(), "%Y-%m-%d")
    except ValueError:
        return False
    return True


def _hint(term: BusinessTerm, col: ColumnProfile) -> dict[str, Any] | None:
    """parse_date for a non-ISO date column the answer left unparsed (the converter needs it)."""
    if term.data_type != "Date" or _is_iso(col.examples):
        return None
    hint = suggest_transform(term, SourceColumn(name=col.name, examples=tuple(col.examples)))
    if hint and "parse_date" in hint:
        return {"fn": "parse_date", "args": {"format": hint["parse_date"]}}
    return None


def _unmapped(
    covered: set[str], given: dict[str, DraftUnmapped], cols: dict[str, ColumnProfile]
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for term in load_catalogue().mandatory:
        if not term.data_type or term.id in covered or term.id in SYSTEM_TERMS:
            continue
        if term.id in PARTNER_TERMS:
            out.append({"bt": term.id, "reason": PARTNER_REASON, "options": []})
        elif term.id in given:
            g = given[term.id]
            out.append(
                {"bt": term.id, "reason": g.reason, "options": [o for o in g.options if o in cols]}
            )
        else:
            out.append({"bt": term.id, "reason": "not found in source", "options": []})
    return out


def assemble(
    terms: Sequence[DraftTerm],
    unmapped: Sequence[DraftUnmapped],
    files: Sequence[SampleFile],
    column_names: dict[str, str] | None = None,
) -> tuple[MappingSpec, list[str]]:
    """Turn chosen pairs into a full MappingSpec; raise :class:`DraftError` if impossible.

    ``column_names`` maps the (redacted) names the model saw back to the real column names.
    """
    cols = _columns(files)
    names = column_names or {}
    catalogue = load_catalogue()
    known = {t.id: t for t in catalogue.terms}
    out: list[dict[str, Any]] = []
    added: list[str] = []
    seen: set[str] = set()
    for t in terms:
        term = known.get(t.bt)
        if term is None:
            raise DraftError(f"{t.bt} is not a Peppol BIS business term")
        column = names.get(t.column, t.column)
        if column not in cols:
            raise DraftError(f"{t.bt}: column {t.column!r} is not in the source profile")
        if t.bt in seen and term.max == 1:
            raise DraftError(f"{t.bt} is mapped twice but occurs at most once")
        seen.add(t.bt)
        transforms = [s.model_dump(mode="json") for s in t.transforms]
        if not any(s["fn"] == "parse_date" for s in transforms):
            hint = _hint(term, cols[column])
            if hint is not None:
                transforms.insert(0, hint)
                added.append(f"{t.bt}: parse_date {hint['args']['format']}")
        out.append(
            {
                "bt": t.bt,
                "source": column,
                "transforms": transforms,
                "level": term_level(term),
                "confidence": round(t.confidence, 2),
                "rationale": t.rationale,
                "evidence": [v[:200] for v in cols[column].examples[:3]],
            }
        )
    derived = default_derivations(seen)
    covered = seen | {d["bt"] for d in derived} | ({"BT-3"} if "BT-3" in seen else set())
    try:
        spec = MappingSpec.model_validate(
            {
                "source": source_block(files),
                "terms": out,
                "derived": derived,
                "unmapped_mandatory": _unmapped(covered, {u.bt: u for u in unmapped}, cols),
            }
        )
    except ValidationError as exc:
        raise DraftError(_short(exc)) from exc
    return spec, added


def _short(exc: ValidationError) -> str:
    return "; ".join(f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors()[:5])[
        :1000
    ]


def needs_confirmation(spec: MappingSpec) -> list[str]:
    known = {t.id: t for t in load_catalogue().terms}
    bts = [m.bt for m in spec.terms] + [d.bt for d in spec.derived]
    return sorted({bt for bt in bts if bt in known and known[bt].critical})


# ---- baseline and AI paths ---------------------------------------------------------------


def baseline_answer(files: Sequence[SampleFile]) -> DraftAnswer:
    """The baseline's mapping in the model's answer shape (scores as uncalibrated confidence)."""
    columns: list[SourceColumn] = []
    for f in files:
        columns += baseline_columns(f.profile)
    base = map_columns(columns)
    known = {t.id: t for t in load_catalogue().terms}
    by_name = {c.name: c for c in columns}
    terms: list[DraftTerm] = []
    for cand in base.mapped:
        hint = suggest_transform(known[cand.bt], by_name[cand.column]) or {}
        transforms: list[dict[str, Any]] = []
        if "parse_date" in hint:
            transforms.append({"fn": "parse_date", "args": {"format": hint["parse_date"]}})
        terms.append(
            DraftTerm.model_validate(
                {
                    "bt": cand.bt,
                    "column": cand.column,
                    "transforms": transforms,
                    "confidence": round(cand.score, 2),
                    "rationale": (
                        f"Baseline match: name {cand.name:.2f}, type {cand.type:.2f}, "
                        f"pattern {cand.pattern:.2f}."
                    ),
                }
            )
        )
    return DraftAnswer(terms=terms)


def input_hashes(files: Sequence[SampleFile]) -> list[str]:
    return [f.sha256 for f in files]


def _baseline_result(files: Sequence[SampleFile], reason: str, base: dict[str, Any]) -> DraftResult:
    answer = baseline_answer(files)
    spec, added = assemble(answer.terms, [], files)
    return DraftResult(
        spec=spec,
        origin="baseline",
        fallback_reason=reason,
        needs_confirmation=needs_confirmation(spec),
        added_transforms=added,
        **base,
    )


def messages_for(context: Context) -> list[Message]:
    prompt = load_prompt(PROMPT_NAME)
    return [
        Message(role="system", content=prompt.text),
        Message(
            role="user",
            content=context.text
            + "\nReturn the mapping as one JSON object that matches the schema.",
        ),
    ]


def draft(
    files: Sequence[SampleFile],
    provider: Provider,
    *,
    budget: int | None = None,
    trace_id: str | None = None,
) -> DraftResult:
    """Draft a MappingSpec for ``files``; never raises for model or gateway problems."""
    if not files:
        raise ValueError("a draft needs at least one profiled sample file")
    prompt = load_prompt(PROMPT_NAME)
    base: dict[str, Any] = {"prompt_version": prompt.ref, "input_hashes": input_hashes(files)}
    columns: list[SourceColumn] = []
    for f in files:
        columns += baseline_columns(f.profile)
    baseline = map_columns(columns)
    try:
        kwargs = {"budget": budget} if budget is not None else {}
        context = build_context([(f.name, f.profile) for f in files], baseline, **kwargs)
    except ValueError as exc:
        return _baseline_result(files, f"context: {exc}", base)
    base |= {"context_tokens": context.tokens, "redactions": context.redactions}
    names = {redact(c.name)[0]: c.name for c in columns}
    convo = messages_for(context)
    schema = DraftAnswer.model_json_schema()
    responses: list[ChatResponse] = []
    errors: list[str] = []
    for _ in range(ATTEMPTS):
        request = ChatRequest(
            model=prompt.model,
            messages=convo,
            use_case_id=prompt.use_case,
            prompt_version=prompt.ref,
            json_schema=schema,
            schema_name="DraftAnswer",
            temperature=0.0,
            max_tokens=MAX_OUTPUT_TOKENS,
            trace_id=trace_id,
        )
        try:
            response = provider.complete(request)
        except LLMError as exc:
            base |= _usage(responses) | {"attempts": len(responses), "errors": errors}
            return _baseline_result(files, f"{type(exc).__name__}: {exc}", base)
        responses.append(response)
        try:
            answer = DraftAnswer.model_validate(json.loads(response.content))
            spec, added = assemble(answer.terms, answer.unmapped_mandatory, files, names)
        except json.JSONDecodeError as exc:
            error = f"not JSON ({exc.msg})"
        except ValidationError as exc:
            error = _short(exc)
        except DraftError as exc:
            error = str(exc)
        else:
            return DraftResult(
                spec=spec,
                origin="ai",
                attempts=len(responses),
                errors=errors,
                needs_confirmation=needs_confirmation(spec),
                added_transforms=added,
                **(base | _usage(responses)),
            )
        errors.append(error)
        convo = [
            *convo,
            Message(role="assistant", content=response.content[:20_000]),
            Message(role="user", content=RETRY_INSTRUCTION.format(error=error)),
        ]
    base |= _usage(responses) | {"attempts": len(responses), "errors": errors}
    return _baseline_result(files, f"no usable answer after {ATTEMPTS} attempts", base)


def _usage(responses: Sequence[ChatResponse]) -> dict[str, Any]:
    costs = [r.usage.cost for r in responses if r.usage.cost is not None]
    return {
        "prompt_tokens": sum(r.usage.prompt_tokens for r in responses),
        "completion_tokens": sum(r.usage.completion_tokens for r in responses),
        "cost": round(sum(costs), 6) if costs else None,
        "model": responses[-1].model if responses else None,
        "response_source": responses[-1].source if responses else None,
    }


class _Refusing:
    """Stands in for a gateway that cannot be built (live mode without a key)."""

    def __init__(self, reason: str) -> None:
        self.reason = reason

    def complete(self, request: ChatRequest) -> ChatResponse:
        raise GatewayRefused(self.reason)


def draft_provider(replay_root: Path) -> Provider:
    """The provider for draft jobs.

    ``DEMO_MODE=replay`` (default) answers from ``replay_root/p1-mapping/``; a request without
    a recording falls back to the baseline. ``DEMO_MODE=live`` calls the gateway with
    ``LLM_KEY_P1_MAPPING`` and saves every response there for later replay.
    """
    use_case = load_prompt(PROMPT_NAME).use_case
    directory = replay_root / use_case
    try:
        client = client_from_env(
            use_case, key_env="LLM_KEY_P1_MAPPING", replay_root=replay_root, product=use_case
        )
    except LLMError as exc:
        return _Refusing(str(exc))
    if DemoMode(os.environ.get("DEMO_MODE", DemoMode.REPLAY.value)) is DemoMode.LIVE:
        return RecordingProvider(client.provider, directory)
    return client.provider


def file_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


__all__ = [
    "ATTEMPTS",
    "DRAFTER_VERSION",
    "DraftAnswer",
    "DraftError",
    "DraftResult",
    "DraftTerm",
    "DraftUnmapped",
    "SampleFile",
    "assemble",
    "baseline_answer",
    "default_derivations",
    "draft",
    "draft_provider",
    "file_sha256",
    "messages_for",
    "needs_confirmation",
    "source_block",
]
