"""MappingSpec: the core contract between the AI draft, the UI and the converter (design §4).

Only data, never code: every transformation is one of the allow-listed functions in
:mod:`onboarding.domain.transforms`, with arguments checked here. The JSON Schema published at
``spec.schema.json`` is generated from these models (``python -m onboarding.domain.spec``).
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from onboarding.domain import transforms as tx
from onboarding.domain.bt_catalogue import BusinessTerm, load_catalogue

SPEC_VERSION = "1.0"
SCHEMA_PATH = Path(__file__).with_name("spec.schema.json")
Level = Literal["header", "line"]
Thousands = Literal["", ".", ",", " ", "'", "\u00a0"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# ---- transforms (discriminated by ``fn``; anything else is rejected by the schema) --------


class Trim(_Strict):
    fn: Literal["trim"]


class Upper(_Strict):
    fn: Literal["upper"]


class Negate(_Strict):
    fn: Literal["negate"]


class ParseDateArgs(_Strict):
    format: str = Field(max_length=20)
    _v = field_validator("format")(lambda v: tx.check_date_format(v))


class ParseDate(_Strict):
    fn: Literal["parse_date"]
    args: ParseDateArgs


class ParseDecimalArgs(_Strict):
    decimal_separator: Literal[",", "."]
    thousands_separator: Thousands = ""

    @model_validator(mode="after")
    def _different(self) -> ParseDecimalArgs:
        if self.decimal_separator == self.thousands_separator:
            raise ValueError("decimal and thousands separators must differ")
        return self


class ParseDecimal(_Strict):
    fn: Literal["parse_decimal"]
    args: ParseDecimalArgs


class TableArgs(_Strict):
    table: dict[Annotated[str, Field(max_length=100)], Annotated[str, Field(max_length=200)]] = (
        Field(max_length=500)
    )
    default: str | None = Field(default=None, max_length=200)


class MapCode(_Strict):
    fn: Literal["map_code"]
    args: TableArgs


class LookupArgs(_Strict):
    table: dict[Annotated[str, Field(max_length=100)], Annotated[str, Field(max_length=200)]] = (
        Field(max_length=5000)
    )


class Lookup(_Strict):
    fn: Literal["lookup"]
    args: LookupArgs


class ConcatArgs(_Strict):
    sources: list[Annotated[str, Field(min_length=1, max_length=200)]] = Field(
        min_length=1, max_length=10
    )
    separator: str = Field(default=" ", max_length=10)


class Concat(_Strict):
    fn: Literal["concat"]
    args: ConcatArgs


class SplitArgs(_Strict):
    separator: str = Field(min_length=1, max_length=10)
    index: int = Field(ge=-10, le=50)


class Split(_Strict):
    fn: Literal["split"]
    args: SplitArgs


class DefaultArgs(_Strict):
    value: str = Field(max_length=200)


class Default(_Strict):
    fn: Literal["default"]
    args: DefaultArgs


class RoundArgs(_Strict):
    dp: int = Field(ge=0, le=6)


class Round(_Strict):
    fn: Literal["round"]
    args: RoundArgs


class CoalesceArgs(_Strict):
    sources: list[Annotated[str, Field(min_length=1, max_length=200)]] = Field(
        min_length=1, max_length=10
    )


class Coalesce(_Strict):
    fn: Literal["coalesce"]
    args: CoalesceArgs


class RegexArgs(_Strict):
    pattern: str = Field(min_length=1, max_length=tx.REGEX_MAX_LEN)
    group: int = Field(default=0, ge=0, le=9)
    _v = field_validator("pattern")(lambda v: tx.check_regex(v))


class RegexExtract(_Strict):
    fn: Literal["regex_extract"]
    args: RegexArgs


Transform = Annotated[
    Trim
    | Upper
    | Negate
    | ParseDate
    | ParseDecimal
    | MapCode
    | Lookup
    | Concat
    | Split
    | Default
    | Round
    | Coalesce
    | RegexExtract,
    Field(discriminator="fn"),
]
ALLOWED_FUNCTIONS = (
    "trim",
    "upper",
    "negate",
    "parse_date",
    "parse_decimal",
    "map_code",
    "lookup",
    "concat",
    "split",
    "default",
    "round",
    "coalesce",
    "regex_extract",
)


def apply(steps: list[Transform], value: tx.Value, row: Mapping[str, str]) -> tx.Value:
    """Run a transform chain on one value. Raises :class:`TransformError` on bad input."""
    for s in steps:
        match s:
            case Trim():
                value = tx.trim(value)
            case Upper():
                value = tx.upper(value)
            case Negate():
                value = tx.negate(value)
            case ParseDate(args=a):
                value = tx.parse_date(value, a.format)
            case ParseDecimal(args=a):
                value = tx.parse_decimal(value, a.decimal_separator, a.thousands_separator)
            case MapCode(args=a):
                value = tx.map_code(value, a.table, a.default)
            case Lookup(args=a):
                value = tx.lookup(value, a.table)
            case Concat(args=a):
                value = tx.concat(value, row, a.sources, a.separator)
            case Split(args=a):
                value = tx.split(value, a.separator, a.index)
            case Default(args=a):
                value = tx.default(value, a.value)
            case Round(args=a):
                value = tx.round_dp(value, a.dp)
            case Coalesce(args=a):
                value = tx.coalesce(value, row, a.sources)
            case RegexExtract(args=a):
                value = tx.regex_extract(value, a.pattern, a.group)
    return value


# ---- the spec ----------------------------------------------------------------------------


def term_level(term: BusinessTerm) -> Level:
    """A term is line level when its UBL path is inside ``cac:InvoiceLine``."""
    return "line" if any("/cac:InvoiceLine/" in x for x in term.xpaths) else "header"


class Condition(_Strict):
    field: str = Field(max_length=200)
    lt: float | None = None
    eq: str | None = Field(default=None, max_length=100)


class DocumentTypeRule(_Strict):
    if_: Condition = Field(alias="if")
    then: Literal["380", "381"]
    else_: Literal["380", "381"] = Field(alias="else")

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)


class LineSelector(_Strict):
    mode: Literal["rows_per_line", "record_type", "repeated_columns", "nested"]
    record_type_column: str | None = Field(default=None, max_length=200)
    line_record_value: str | None = Field(default=None, max_length=10)


class Source(_Strict):
    format: Literal["csv", "xlsx", "xml", "json"]
    encoding: str | None = Field(default=None, max_length=20)
    delimiter: str | None = Field(default=None, max_length=1)
    decimal_separator: Literal[",", "."] = "."
    thousands_separator: Thousands = ""
    invoice_key: list[str] = Field(default_factory=list, max_length=5)
    line_selector: LineSelector
    document_type_rule: DocumentTypeRule | None = None


class TermMapping(_Strict):
    bt: str = Field(pattern=r"^BT-\d{1,3}$")
    source: str | None = Field(default=None, max_length=200)
    transforms: list[Transform] = Field(default_factory=list, max_length=10)
    constant: str | None = Field(default=None, max_length=500)
    level: Level
    confidence: float | None = Field(default=None, ge=0, le=1)
    rationale: str | None = Field(default=None, max_length=400)
    evidence: list[Annotated[str, Field(max_length=200)]] = Field(
        default_factory=list, max_length=3
    )

    @model_validator(mode="after")
    def _source_xor_constant(self) -> TermMapping:
        if (self.source is None) == (self.constant is None):
            raise ValueError(f"{self.bt}: set exactly one of source or constant")
        if self.rationale and len(self.rationale.split()) > 40:
            raise ValueError(f"{self.bt}: rationale is limited to 40 words")
        return self


class Unmapped(_Strict):
    bt: str = Field(pattern=r"^BT-\d{1,3}$")
    reason: str = Field(max_length=400)
    options: list[Annotated[str, Field(max_length=200)]] = Field(default_factory=list, max_length=5)


class MappingSpec(_Strict):
    spec_version: Literal["1.0"] = "1.0"
    source: Source
    terms: list[TermMapping] = Field(max_length=200)
    constants: dict[Annotated[str, Field(pattern=r"^BT-\d{1,3}$")], str] = Field(
        default_factory=dict
    )
    unmapped_mandatory: list[Unmapped] = Field(default_factory=list)

    @model_validator(mode="after")
    def _against_catalogue(self) -> MappingSpec:
        catalogue = load_catalogue()
        known = {t.id: t for t in catalogue.terms}
        seen: set[str] = set()
        for m in self.terms:
            term = known.get(m.bt)
            if term is None:
                raise ValueError(f"{m.bt} is not in the Peppol BIS catalogue")
            if m.bt in seen and term.max == 1:
                raise ValueError(f"{m.bt} is mapped twice but occurs at most once")
            seen.add(m.bt)
            if m.level != term_level(term):
                raise ValueError(f"{m.bt} is a {term_level(term)}-level term, not {m.level}")
        for bt in [*self.constants, *(u.bt for u in self.unmapped_mandatory)]:
            if bt not in known:
                raise ValueError(f"{bt} is not in the Peppol BIS catalogue")
        return self

    def source_columns(self) -> set[str]:
        """Every source column the spec reads (for checking against a file profile)."""
        cols = {m.source for m in self.terms if m.source}
        for m in self.terms:
            for s in m.transforms:
                if isinstance(s, Concat | Coalesce):
                    cols.update(s.args.sources)
        cols.update(self.source.invoice_key)
        return cols


def schema_json() -> str:
    """The published JSON Schema text."""
    return json.dumps(MappingSpec.model_json_schema(by_alias=True), indent=2, sort_keys=True) + "\n"


def main() -> int:
    """Regenerate ``spec.schema.json``."""
    SCHEMA_PATH.write_text(schema_json(), encoding="utf-8")
    print(f"wrote {SCHEMA_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

__all__ = ["ALLOWED_FUNCTIONS", "MappingSpec", "TermMapping", "Transform", "apply", "term_level"]
