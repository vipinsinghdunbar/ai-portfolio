"""PII filter applied to every value before it can reach an LLM (P1-9, governance §4).

Replaces e-mail addresses, phone numbers, IBANs and personal names with placeholders. It is a
heuristic filter, tuned to keep what a mapper needs: identifiers (invoice numbers, VAT and CVR
numbers, order references), amounts, dates and company names stay readable.

Names are found two ways ("heuristic NER"):

1. two or three capitalised words starting with a common given name (Nordic, German and
   English lists below), unless the phrase carries a company legal form (ApS, GmbH, ...);
2. in columns whose header names a person (contact, attention, "Att.", ...), any value without
   digits is treated as a name.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field

EMAIL = "<EMAIL>"
PHONE = "<PHONE>"
IBAN = "<IBAN>"
NAME = "<NAME>"

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,4})?\b")
# International (+45 ...) or 00-prefixed numbers, or digit groups with separators totalling
# 8-15 digits. Bare digit runs are left alone: they are usually identifiers (CVR, invoice no).
_PHONE = re.compile(
    r"(?<![\w+])(?:(?:\+|00)\d{1,3}[ .-]?)?(?:\(\d{1,4}\)[ .-]?)?"
    r"\d{2,4}(?:[ .-]\d{2,4}){1,4}(?![\w])"
)
_INTL_PHONE = re.compile(r"(?<![\w])(?:\+|00)\d{1,3}[ .-]?\d{6,12}(?![\w])")
_LEGAL_FORM = re.compile(
    r"\b(?:ApS|A/S|AS|AB|GmbH|AG|KG|Ltd|LLC|Inc|BV|NV|Oy|SA|SAS|SRL|IVS|I/S|P/S|K/S|plc)\b\.?",
    re.IGNORECASE,
)
_PERSON_COLUMN = re.compile(
    r"contact|kontakt|attention|\batt\b|\batt\.|person|sachbearbeiter|ansprechpartner|"
    r"requester|rekvirent|sælger|seller rep|sales rep|name of|navn på",
    re.IGNORECASE,
)
_WORD = r"[A-ZÆØÅÄÖÜ][a-zæøåäöüéèß]+(?:-[A-ZÆØÅÄÖÜ][a-zæøåäöüéèß]+)?"

# fmt: off
GIVEN_NAMES = frozenset(
    """
    anders anne annette astrid birgit birgitte camilla carsten charlotte christian
    christina claus dorte emil emma erik eva frederik freja hanne hans helle henrik ida inge
    inger jacob jakob jan jens jesper johanne johannes jonas jørgen kaj karen karin kasper
    kirsten klaus kristian lars lene lise louise mads maja malene maria marianne martin
    mette michael mikkel morten niels nikolaj ole oliver peter pia poul rasmus rikke rune
    sara signe simon sofie stine susanne søren thomas tina tobias torben trine ulla ulrik
    viggo william
    agneta åsa björn elin gunnar gustav hanna ingrid johan karl kerstin lena linnea magnus
    nils olof oskar sven ulf
    bjørn eirik geir ingvild kari knut kristin marit nora sigrid silje tor trond
    andreas anja barbara bernd christoph claudia dieter gabriele heike jürgen katrin
    klaus lukas manfred markus monika sabine sebastian stefan uwe wolfgang
    alice amanda amy andrew ben charles daniel david edward elizabeth emily george
    harry helen jack james jane jennifer john joseph julia kate laura linda lucy mary
    matthew olivia paul rachel richard robert sarah sophie steven susan victoria
    """.split()  # noqa: SIM905 - a word list reads better than a list literal
)
# fmt: on
# Words that make a capitalised phrase a column header or invoice text, not a person
# ("Emil Amount" is unlikely; "Line Amount" and "Jens Total" are headers or noise).
_INVOICE_WORDS = frozenset(
    """
    amount amounts no nr number code date total price unit qty quantity vat tax excl incl
    net gross line lines item items reference ref id order invoice faktura beløb dato antal
    moms pris enhed nummer linje kode type
    """.split()  # noqa: SIM905
)
# A phrase starts at a given name, so "Contact John Smith" still finds "John Smith".
_GIVEN = "|".join(sorted((n.capitalize() for n in GIVEN_NAMES), key=len, reverse=True))
_NAME_PHRASE = re.compile(rf"\b({_GIVEN})((?:\s+(?:{_WORD}|[A-Z]\.)){{1,2}})\b")


@dataclass
class Redaction:
    """Counts of what a filter run replaced, by placeholder."""

    counts: Counter[str] = field(default_factory=Counter)

    def __iadd__(self, other: Redaction) -> Redaction:
        self.counts.update(other.counts)
        return self

    @property
    def total(self) -> int:
        return sum(self.counts.values())


def _iban(match: re.Match[str]) -> bool:
    """ISO 13616 check: length and mod-97 checksum, so VAT numbers like SE...01 stay."""
    raw = match.group(0).replace(" ", "")
    if not 15 <= len(raw) <= 34 or _digits(raw) < 10:
        return False
    moved = raw[4:] + raw[:4]
    return int("".join(str(int(c, 36)) for c in moved)) % 97 == 1


def _digits(text: str) -> int:
    return sum(c.isdigit() for c in text)


def _phone(match: re.Match[str]) -> bool:
    text = match.group(0)
    n = _digits(text)
    if text.startswith(("+", "00")):
        return 8 <= n <= 15
    if not 8 <= n <= 15:
        return False
    # dates (2026-12-01, 01.12.2026) and decimal amounts are not phone numbers
    return not re.fullmatch(r"\d{1,4}[-./]\d{1,2}[-./]\d{1,4}", text) and not re.fullmatch(
        r"\d{1,3}(?:[ .]\d{3})+(?:,\d{2})?", text
    )


def _sub(
    pattern: re.Pattern[str], placeholder: str, value: str, red: Redaction,
    check: Callable[[re.Match[str]], bool] | None = None,
) -> str:  # fmt: skip
    def repl(m: re.Match[str]) -> str:
        if check is not None and not check(m):
            return m.group(0)
        red.counts[placeholder] += 1
        return placeholder

    return pattern.sub(repl, value)


def _names(text: str, red: Redaction) -> str:
    def repl(m: re.Match[str]) -> str:
        phrase = m.group(0)
        if any(w.strip(".").lower() in _INVOICE_WORDS for w in m.group(2).split()):
            return phrase
        after = text[m.end() : m.end() + 12]
        if _LEGAL_FORM.search(phrase) or _LEGAL_FORM.match(after.strip()):
            return phrase
        red.counts[NAME] += 1
        return NAME

    return _NAME_PHRASE.sub(repl, text)


def redact(text: str, *, person_column: bool = False) -> tuple[str, Redaction]:
    """Return ``text`` with PII replaced, and what was replaced."""
    red = Redaction()
    if (
        person_column
        and text.strip()
        and not any(c.isdigit() for c in text)
        and not _LEGAL_FORM.search(text)
    ):
        red.counts[NAME] += 1
        return NAME, red

    out = _sub(_EMAIL, EMAIL, text, red)
    out = _sub(_IBAN, IBAN, out, red, _iban)
    out = _sub(_INTL_PHONE, PHONE, out, red)
    out = _sub(_PHONE, PHONE, out, red, _phone)
    out = _names(out, red)
    return out, red


def is_person_column(name: str) -> bool:
    """Header text that names a person (contact, attention, ...)."""
    return bool(_PERSON_COLUMN.search(name))


__all__ = ["EMAIL", "IBAN", "NAME", "PHONE", "Redaction", "is_person_column", "redact"]
