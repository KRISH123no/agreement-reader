"""Read an agreement and report what it says about each clause that costs money.

There are three possible answers for a clause, and the third is the point:

  found    here is the figure, the sentence it is in, and the page
  unclear  the document talks about this, but no figure could be pinned to it —
           here is the sentence, read it yourself
  silent   the document does not mention it at all

A tool that only ever says "found" will, sooner or later, find something that
is not there. So a figure is reported only when two independent readings agree
on it: the patterns in values.py pull it out, and then `grounded` — which
parses numbers its own way and knows nothing about clauses — is asked whether
the sentence really says that. If they disagree, the answer drops to unclear.
"""

from __future__ import annotations

from dataclasses import dataclass

from grounded import UNSUPPORTED, quantities, relate, verify

from .clauses import Clause, clauses_for, guess_kind
from .document import Document
from .values import Value, plain, values

FOUND = "found"
UNCLEAR = "unclear"
SILENT = "silent"

#: A figure further than this from the words that announce the clause belongs
#: to something else in the sentence.
REACH = 140


@dataclass(frozen=True)
class Mention:
    """Another place the document puts a different figure on the same clause."""

    value: Value
    quote: str
    page: int


@dataclass(frozen=True)
class Finding:
    clause: Clause
    status: str
    value: Value | None
    quote: str
    page: int | None
    #: Index of the sentence in the document, for anyone checking the work.
    sentence: int | None
    also: tuple[Mention, ...]
    note: str


@dataclass(frozen=True)
class Report:
    document: Document
    kind: str
    findings: tuple[Finding, ...]


@dataclass(frozen=True)
class _Candidate:
    sentence: int
    rank: int
    trigger: str
    value: Value | None
    #: Where the figure was read from: the sentence itself, or the line after.
    value_sentence: int


def _nearest(clause: Clause, text: str, start: int, end: int) -> Value | None:
    """The figure this trigger is talking about, if the sentence has one."""
    found = values(text)
    for kind in clause.wants:
        best: tuple[int, Value] | None = None
        for value in found:
            if value.kind != kind:
                continue
            # A figure after the announcing words is the usual order ("a deposit
            # of Rs. 50,000"); one before them is allowed but has to be closer.
            if value.start >= end:
                gap = value.start - end
            elif value.end <= start:
                gap = (start - value.end) * 2
            else:
                gap = 0  # the figure is inside the announcing words themselves
            if gap > REACH:
                continue
            # What lies between the announcing words and the figure, and a little
            # either side: enough to see that the figure is somebody else's.
            between = text[max(0, min(start, value.start) - 25) : max(end, value.end) + 25]
            if clause.unless is not None and clause.unless.search(between):
                continue
            if best is None or gap < best[0]:
                best = (gap, value)
        if best is not None:
            return best[1]
    return None


def _candidates(clause: Clause, texts: list[str]) -> list[_Candidate]:
    out: list[_Candidate] = []
    for index, text in enumerate(texts):
        for rank, trigger in enumerate(clause.triggers):
            match = trigger.search(text)
            if match is None:
                continue
            value = _nearest(clause, text, match.start(), match.end())
            where = index
            if value is None and len(text) < 90 and index + 1 < len(texts):
                # A table: the label on one line, the figure on the next.
                below = texts[index + 1]
                if len(below) < 160:
                    value = _nearest(clause, below, 0, 0)
                    where = index + 1
            out.append(_Candidate(index, rank, match.group(), value, where))
            break
    return out


def _agrees(candidate: _Candidate, texts: list[str]) -> tuple[bool, str]:
    """The second reading: does `grounded` find the same figure in the passage?

    `grounded` has its own number parser, written for a different job and
    sharing no code with values.py. The figure is put into words, both are
    read back, and they have to come out as the same quantity of the same
    thing. "Nil" has no number to compare and is taken on the pattern alone.
    """
    value = candidate.value
    assert value is not None
    if value.kind == "nil":
        return True, ""
    wanted = quantities(plain(value.say().replace(",", "")))
    if len(wanted) != 1:
        return False, f"could not re-read {value.say()}"
    passage = " ".join(
        plain(texts[i]) for i in sorted({candidate.sentence, candidate.value_sentence})
    )
    for seen in quantities(passage, hedged=False):
        same_unit = not wanted[0].unit or wanted[0].unit == seen.unit
        if same_unit and relate(wanted[0], seen) == "entails":
            return True, ""
    return False, f"the second reading did not find {value.say()} in this passage"


def _around(text: str, trigger: str, before: int = 140, after: int = 220) -> str:
    """The part of a long passage that is about the clause.

    A blank form or a badly extracted table can come through as one sentence a
    page long. Quoting all of it helps nobody find the line that matters.
    """
    if len(text) <= before + after:
        return text
    at = text.find(trigger)
    start = max(0, at - before)
    end = min(len(text), at + len(trigger) + after)
    return ("… " if start > 0 else "") + text[start:end].strip() + (" …" if end < len(text) else "")


def find(clause: Clause, document: Document) -> Finding:
    texts = document.texts
    candidates = _candidates(clause, texts)
    if not candidates:
        return Finding(clause, SILENT, None, "", None, None, (), "")

    # A figure in the same sentence as the announcing words beats one borrowed
    # from the line below; after that, the more specific wording wins.
    with_value = sorted(
        (c for c in candidates if c.value is not None),
        key=lambda c: (c.value_sentence != c.sentence, c.rank, c.sentence),
    )
    if not with_value:
        first = min(candidates, key=lambda c: (c.rank, c.sentence))
        line = document.lines[first.sentence]
        return Finding(
            clause, UNCLEAR, None, _around(line.text, first.trigger), line.page, first.sentence, (),
            "the document raises this but puts no figure on it here",
        )  # fmt: skip

    chosen = with_value[0]
    assert chosen.value is not None
    span = sorted({chosen.sentence, chosen.value_sentence})
    quote = " ".join(texts[i] for i in span)
    page = document.lines[chosen.sentence].page

    ok, why = _agrees(chosen, texts)
    if not ok:
        return Finding(
            clause, UNCLEAR, None, quote, page, chosen.sentence, (),
            f"a figure was read here ({chosen.value.text}) but did not check out: {why}",
        )  # fmt: skip

    also = []
    for other in with_value[1:]:
        assert other.value is not None
        different = (
            other.value.kind == chosen.value.kind and other.value.amount != chosen.value.amount
        )
        if different and _agrees(other, texts)[0]:
            line = document.lines[other.sentence]
            also.append(Mention(other.value, line.text, line.page))
    return Finding(clause, FOUND, chosen.value, quote, page, chosen.sentence, tuple(also[:3]), "")


def read(document: Document, kind: str | None = None) -> Report:
    """Every clause for this kind of document, found, unclear or silent."""
    kind = kind or guess_kind(document.texts)
    if kind is None:
        raise ValueError(
            "this does not read like a rental agreement or a loan sanction letter; "
            "say which with kind='rental' or kind='loan'"
        )
    return Report(document, kind, tuple(find(clause, document) for clause in clauses_for(kind)))


@dataclass(frozen=True)
class Checked:
    """What the document says about something you were told."""

    claim: str
    label: str
    quote: str
    page: int | None
    reasons: tuple[str, ...]
    #: True when the passage is about the same thing but one of the two has a
    #: "not" the other lacks. Not proof of a contradiction; a reason to read it.
    opposite: bool = False


def check(document: Document, claim: str) -> Checked:
    """Hold a sentence someone said to you up against the paper.

    "There is no lock-in." "The deposit comes back within a month." The answer
    is the passage that supports it, the passage that contradicts it, or the
    fact that the document does not say.
    """
    texts = [plain(text) for text in document.texts]
    verdict = verify(plain(claim), texts, window=2)
    if verdict.span is None:
        return Checked(claim, verdict.label, "", None, verdict.reasons)
    start, end = verdict.span
    quote = " ".join(document.texts[start : end + 1])
    opposite = verdict.label == UNSUPPORTED and any("negation" in r for r in verdict.reasons)
    return Checked(
        claim, verdict.label, quote, document.lines[start].page, verdict.reasons, opposite
    )
