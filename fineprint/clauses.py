"""The clauses that cost money, and how to recognise each one.

Two kinds of document and nothing else: a rental agreement and a loan sanction
letter. That is deliberate. "Any contract" cannot be measured, and a tool that
cannot be measured cannot be trusted with someone's lease. A short list of
named clauses can be checked one by one against a labelled document.

Each clause has the words that announce it, the kind of figure it carries, and
one line on why it is worth finding.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Clause:
    id: str
    document: str  # "rental" or "loan"
    title: str
    #: Why it costs money, in a line.
    costs: str
    #: The wording that announces this clause. Tried in order; earlier is more specific.
    triggers: tuple[re.Pattern[str], ...]
    #: The kinds of figure it can carry, most wanted first.
    wants: tuple[str, ...]
    #: Wording that means a matching sentence is about something else.
    unless: re.Pattern[str] | None = None


def _c(
    id: str,
    document: str,
    title: str,
    costs: str,
    triggers: tuple[str, ...],
    wants: tuple[str, ...],
    unless: str | None = None,
) -> Clause:
    return Clause(
        id,
        document,
        title,
        costs,
        tuple(re.compile(pattern, re.I) for pattern in triggers),
        wants,
        re.compile(unless, re.I) if unless else None,
    )


CLAUSES: tuple[Clause, ...] = (
    # ------------------------------------------------------------- rental
    _c(
        "rent",
        "rental",
        "Monthly rent",
        "What you pay every month.",
        (
            r"monthly\s+(?:rent|licen[cs]e\s+fee|compensation)",
            r"rent\s+of",
            r"(?:lease\s+)?rent\s+(?:shall\s+be|payable|at\s+the\s+rate)",
            r"licen[cs]e\s+fee\s+of",
        ),
        ("money",),
        unless=r"deposit|escalat|enhanc|increas|arrears|default|delay",
    ),
    _c(
        "deposit",
        "rental",
        "Security deposit",
        "Money you hand over at the start and have to get back at the end.",
        (
            r"security\s+deposit",
            r"(?:interest[- ]free|refundable|caution)\s+(?:refundable\s+)?(?:security\s+)?deposit",
            r"advance\s+(?:amount|deposit)",
        ),
        ("money", "duration"),
    ),
    _c(
        "lock_in",
        "rental",
        "Lock-in period",
        "How long you owe rent even if you leave.",
        (r"lock[- ]?in",),
        ("duration",),
        # "After the lock-in period, either party may give 2 months' notice":
        # the lock-in is named and the figure beside it is the notice period.
        unless=r"notice|(?:after|expiry\s+of|completion\s+of)\s+the\s+lock",
    ),
    _c(
        "notice",
        "rental",
        "Notice period",
        "How far ahead you must say you are leaving, or pay rent in its place.",
        (
            r"notice\s+period",
            r"(?:prior|advance|written)\s+(?:written\s+)?notice",
            r"notice\s+(?:in\s+writing|of)",
            r"(?:month|day)(?:s|['’]s|s['’])?\s+notice",
        ),
        ("duration",),
    ),
    _c(
        "escalation",
        "rental",
        "Rent increase",
        "How much the rent goes up, and how often.",
        (
            r"escalat",
            r"enhanc(?:ed|ement)",
            r"(?:rent|fee)\b[^.]{0,60}\bincreas",
            r"increas[^.]{0,40}\b(?:rent|fee)\b",
        ),
        ("percent", "money"),
    ),
    _c(
        "term",
        "rental",
        "Length of the agreement",
        "How long the agreement runs before it has to be renewed.",
        (
            r"(?:for|for\s+a)\s+(?:period|term)\s+of",
            r"term\s+of\s+(?:this|the)\s+(?:lease|agreement|licen[cs]e)",
            r"(?:lease|licen[cs]e|tenancy)\s+(?:period|term)",
        ),
        ("duration",),
        unless=r"lock[- ]?in|notice",
    ),
    _c(
        "late_fee",
        "rental",
        "Late payment",
        "What a late rent payment costs.",
        (
            r"late\s+(?:fee|payment|charge)",
            r"delay(?:ed)?\s+(?:in\s+)?(?:the\s+)?pay",
            r"interest\s+(?:at|of|@)[^.]{0,40}\b(?:delay|arrears|default|overdue)",
            r"penalt(?:y|ies)",
        ),
        ("percent", "money"),
    ),
    _c(
        "maintenance",
        "rental",
        "Maintenance charges",
        "A monthly charge on top of the rent.",
        (r"maintenance\s+(?:charges?|fees?)", r"society\s+(?:charges?|maintenance)"),
        ("money",),
    ),
    # --------------------------------------------------------------- loan
    _c(
        "amount",
        "loan",
        "Loan amount",
        "What you are borrowing.",
        (
            r"(?:loan\s+)?amount\s+sanctioned",
            r"sanction(?:ed)?\s+(?:loan\s+)?(?:amount|limit)",
            r"loan\s+amount",
            r"facility\s+amount",
            r"sanction(?:ed)?\s+(?:a|you\s+a)\s+[^.]{0,30}loan\s+of",
        ),
        ("money",),
    ),
    _c(
        "rate",
        "loan",
        "Interest rate",
        "The price of the loan, every year.",
        (r"rate\s+of\s+interest", r"interest\s+rate", r"\bROI\b"),
        ("percent",),
        unless=r"penal|overdue|default|delay|additional\s+interest",
    ),
    _c(
        "tenure",
        "loan",
        "Tenure",
        "How long you will be repaying.",
        (r"tenure", r"\btenor\b", r"repayment\s+period", r"loan\s+term", r"repayable\s+in"),
        ("duration",),
    ),
    _c(
        "emi",
        "loan",
        "Monthly instalment",
        "What leaves your account every month.",
        (r"\bEMI\b", r"equated\s+monthly\s+instal+ments?", r"monthly\s+instal+ment"),
        ("money",),
        unless=r"bounce|dishonou?r|penal|overdue",
    ),
    _c(
        "processing_fee",
        "loan",
        "Processing fee",
        "Taken off before you get the loan.",
        (
            r"processing\s+(?:fees?|charges?)",
            r"administrative\s+(?:fees?|charges?)",
            r"log[- ]?in\s+fees?",
        ),
        ("money", "percent", "nil"),
    ),
    _c(
        "prepayment",
        "loan",
        "Prepayment and foreclosure",
        "What it costs to pay the loan off early.",
        (r"pre[- ]?payment", r"prepay", r"foreclos", r"pre[- ]?closure", r"part[- ]?payment"),
        ("percent", "nil", "money"),
    ),
    _c(
        "penal",
        "loan",
        "Penal charges",
        "What a missed or late instalment costs.",
        (
            r"penal\s+(?:interest|charges?)",
            r"overdue\s+(?:interest|charges?)",
            r"default(?:ed)?\s+interest",
            r"late\s+payment\s+(?:charges?|fees?|interest)",
            r"additional\s+interest",
        ),
        ("percent", "money"),
    ),
)


def clauses_for(document: str) -> tuple[Clause, ...]:
    return tuple(clause for clause in CLAUSES if clause.document == document)


_RENTAL = re.compile(
    r"\b(?:lessor|lessee|landlord|tenant|licensor|licensee|premises|tenancy|rent)\b", re.I
)
_LOAN = re.compile(
    r"\b(?:borrower|sanction(?:ed)?|EMI|loan|disburse(?:ment|d)?|lender|instal+ments?)\b", re.I
)


def guess_kind(texts: list[str]) -> str | None:
    """Rental agreement or loan letter, by which vocabulary dominates."""
    body = " ".join(texts)
    rental = len(_RENTAL.findall(body))
    loan = len(_LOAN.findall(body))
    if max(rental, loan) < 3:
        return None
    return "rental" if rental >= loan else "loan"
