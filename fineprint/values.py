"""The three kinds of figure an agreement puts a price in: rupees, time, per cent.

Agreements write numbers defensively — "Rs. 1,50,000/- (Rupees One Lakh Fifty
Thousand only)", "11 (eleven) months" — and in the Indian grouping, where a
lakh is written 1,00,000. These patterns read that style. They are separate
from the number parser inside `grounded` on purpose: a figure is only reported
when both readings agree on it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_SCALE = {
    "thousand": 1e3,
    "lakh": 1e5,
    "lakhs": 1e5,
    "lac": 1e5,
    "lacs": 1e5,
    "crore": 1e7,
    "crores": 1e7,
}

_MONEY = re.compile(
    r"(?:Rs\.?|INR|₹|Rupees)\s*(\d[\d,]*(?:\.\d+)?)\s*(?:/-)?\s*(thousand|lakhs?|lacs?|crores?)?",
    re.I,
)
# "11 months", "11 (eleven) months", "two (2) months", "sixty days".
_WORDS = (
    "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
    "eighteen twenty twenty-four thirty thirty-six forty-five sixty ninety"
).split()
_WORD_VALUE = dict(
    zip(
        _WORDS,
        [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 18, 20, 24, 30, 36, 45, 60, 90],
        strict=True,
    )
)
_DURATION = re.compile(
    r"(?:(\d+)\s*(?:\(\s*[A-Za-z -]+\s*\))?|(" + "|".join(_WORDS) + r")\s*(?:\(\s*(\d+)\s*\))?)"
    r"\s*(?:calendar\s+|clear\s+|english\s+)?(day|week|month|year)s?\b",
    re.I,
)
# "48 equated monthly instalments", "60 EMIs": a count of months by another name.
_INSTALMENTS = re.compile(r"(\d+)\s+(?:equated\s+)?(?:monthly\s+instal+ments?|EMIs?)\b", re.I)
_PERCENT = re.compile(r"(\d+(?:\.\d+)?)\s*(?:%|per\s?cent\b|percent\b)", re.I)
_NIL = re.compile(
    r"\bnil\b|\bno\s+(?:pre-?payment|pre-?closure|foreclosure|processing|penal|such)?\s*(?:charges?|fees?|penalt(?:y|ies))\b"
    r"|\bwithout\s+(?:any\s+)?(?:charges?|penalt(?:y|ies)|fees?)\b|\bnot\s+be\s+(?:levied|charged|applicable)\b"
    r"|\bfree\s+of\s+(?:charge|cost)\b|\bwaived\b",
    re.I,
)

_MONTHS_IN = {"day": 1 / 30, "week": 7 / 30, "month": 1.0, "year": 12.0}


@dataclass(frozen=True)
class Value:
    kind: str  # "money", "duration", "percent" or "nil"
    #: Rupees, or months, or per cent. Zero for "nil".
    amount: float
    #: The unit as written, for a duration: "month", "day".
    unit: str
    #: Exactly what the document says.
    text: str
    start: int
    end: int

    def say(self) -> str:
        """The figure in plain form, for putting in a sentence."""
        if self.kind == "money":
            return (
                f"₹{self.amount:,.0f}"
                if self.amount == int(self.amount)
                else f"₹{self.amount:,.2f}"
            )
        if self.kind == "percent":
            return f"{self.amount:g}%"
        if self.kind == "duration":
            count = self.amount / _MONTHS_IN[self.unit]
            return f"{count:g} {self.unit}{'' if count == 1 else 's'}"
        return "nil"


def values(text: str) -> list[Value]:
    """Every figure in a sentence, in the order they appear."""
    found: list[Value] = []
    for match in _MONEY.finditer(text):
        digits = match.group(1).replace(",", "").rstrip(".")
        if not digits:
            continue
        scale = _SCALE.get((match.group(2) or "").lower(), 1.0)
        found.append(
            Value("money", float(digits) * scale, "", match.group().strip(), *match.span())
        )
    for match in _DURATION.finditer(text):
        if match.group(1):
            count = float(match.group(1))
        elif match.group(3):
            count = float(match.group(3))
        else:
            count = float(_WORD_VALUE[match.group(2).lower()])
        unit = match.group(4).lower()
        found.append(
            Value("duration", count * _MONTHS_IN[unit], unit, match.group().strip(), *match.span())
        )
    for match in _INSTALMENTS.finditer(text):
        found.append(
            Value("duration", float(match.group(1)), "month", match.group().strip(), *match.span())
        )
    for match in _PERCENT.finditer(text):
        found.append(
            Value("percent", float(match.group(1)), "", match.group().strip(), *match.span())
        )
    for match in _NIL.finditer(text):
        found.append(Value("nil", 0.0, "", match.group().strip(), *match.span()))
    return sorted(found, key=lambda value: value.start)


def plain(text: str) -> str:
    """Rewrite a sentence's figures the way `grounded` reads them.

    "Rs. 1,50,000/- (Rupees One Lakh Fifty Thousand only)" becomes "₹150000",
    and "11 (eleven) months" becomes "11 months". Nothing else changes.
    """

    def money(match: re.Match[str]) -> str:
        digits = match.group(1).replace(",", "").rstrip(".")
        if not digits:
            return match.group()
        scale = _SCALE.get((match.group(2) or "").lower(), 1.0)
        return f"₹{float(digits) * scale:.0f} "

    def duration(match: re.Match[str]) -> str:
        if match.group(1):
            count = match.group(1)
        elif match.group(3):
            count = match.group(3)
        else:
            count = str(_WORD_VALUE[match.group(2).lower()])
        return f"{count} {match.group(4).lower()}s"

    text = _MONEY.sub(money, text)
    text = re.sub(r"\(\s*Rupees[^)]*\)", "", text, flags=re.I)
    text = _DURATION.sub(duration, text)
    text = _INSTALMENTS.sub(lambda m: f"{m.group(1)} months", text)
    return re.sub(r"\s+", " ", text).strip()
