import json
from pathlib import Path

import pytest

from fineprint import FOUND, SILENT, UNCLEAR, check, from_pages, load, read
from fineprint.cli import main
from fineprint.score import box, score, summary

DOCS = Path(__file__).parent / "documents"
ROOT = Path(__file__).parent.parent


def found(name: str, kind: str | None = None) -> dict:
    return {f.clause.id: f for f in read(load(DOCS / name), kind).findings}


def test_every_synthetic_document_is_read_exactly_as_labelled():
    total, _, problems = score(ROOT / "evaluation/labels/synthetic.json", ROOT)
    assert problems == []
    assert total["wrong"] == total["invented"] == total["missed"] == total["abstained"] == 0
    assert summary(total) == (1.0, 1.0)


def test_a_finding_carries_its_sentence_and_its_page():
    findings = found("rental-legalese.txt")
    assert findings["rent"].page == 1
    assert "monthly licence fee of Rs. 28,000/-" in findings["rent"].quote
    assert findings["maintenance"].page == 2
    assert findings["maintenance"].value.say() == "₹3,500"


def test_the_notice_period_is_not_mistaken_for_the_lock_in():
    # Clause 5 names the lock-in and gives a figure, and the figure is the
    # notice period. This is the mistake the reader exists not to make.
    findings = found("rental-legalese.txt")
    assert findings["lock_in"].value.say() == "6 months"
    assert findings["notice"].value.say() == "2 months"


def test_a_clause_the_document_never_mentions_is_silent():
    findings = found("rental-plain.txt")
    for clause in ("lock_in", "late_fee", "maintenance"):
        assert findings[clause].status == SILENT
        assert findings[clause].quote == "" and findings[clause].page is None


def test_two_figures_for_one_clause_are_both_reported():
    rent = found("rental-plain.txt")["rent"]
    assert rent.status == FOUND
    figures = {rent.value.amount} | {mention.value.amount for mention in rent.also}
    assert figures == {22000.0, 22500.0}
    assert {rent.page} | {mention.page for mention in rent.also} == {1, 2}


def test_a_table_row_keeps_its_own_figure():
    findings = found("loan-table.txt")
    assert findings["processing_fee"].value.say() == "₹11,800"
    assert findings["emi"].value.say() == "₹39,767"
    assert findings["processing_fee"].quote.startswith("Processing Fee")


def test_nil_is_reported_as_nil_not_as_silence():
    prepayment = found("loan-table.txt")["prepayment"]
    assert prepayment.status == FOUND and prepayment.value.kind == "nil"


def test_a_clause_raised_without_a_figure_is_unclear_and_quoted():
    document = from_pages(
        "x.txt",
        ["The Tenant shall pay rent of Rs. 9,000 per month. The Landlord may levy a penalty "
         "for late payment as he thinks fit. The Tenant is the lessee of the premises."],
    )  # fmt: skip
    late = {f.clause.id: f for f in read(document, "rental").findings}["late_fee"]
    assert late.status == UNCLEAR
    assert late.value is None
    assert "as he thinks fit" in late.quote


def test_the_kind_of_document_is_guessed_and_can_be_overridden():
    assert read(load(DOCS / "loan-prose.txt")).kind == "loan"
    assert read(load(DOCS / "rental-plain.txt")).kind == "rental"
    with pytest.raises(ValueError, match="does not read like"):
        read(from_pages("x.txt", ["Dear all, lunch is at one."]))


def test_pages_are_counted_from_form_feeds():
    document = from_pages("x.txt", ["First page. Still first.", "Second page."])
    assert [line.page for line in document.lines] == [1, 1, 2]
    assert document.pages == 2


def test_checking_something_you_were_told():
    lease = load(DOCS / "rental-legalese.txt")
    said = check(lease, "The security deposit is refunded within 30 days.")
    assert said.label == "supported" and said.page == 1

    wrong = check(lease, "The notice period is 1 month.")
    assert wrong.label == "contradicted" and wrong.page == 2
    assert "2 (two) months" in wrong.quote

    opposite = check(lease, "There is no lock-in period.")
    assert opposite.label == "unsupported" and opposite.opposite
    assert "lock-in period" in opposite.quote

    absent = check(lease, "The tenant may keep pets.")
    assert absent.label == "unsupported" and absent.page is None and not absent.opposite


def test_scoring_boxes():
    figure = {"kind": "money", "amount": 100}
    assert box(FOUND, "money", 100.0, figure) == "right"
    assert box(FOUND, "money", 90.0, figure) == "wrong"
    assert box(FOUND, "percent", 100.0, figure) == "wrong"
    assert box(SILENT, None, None, figure) == "missed"
    assert box(UNCLEAR, None, None, figure) == "abstained"
    assert box(FOUND, "money", 100.0, "silent") == "invented"
    assert box(SILENT, None, None, "silent") == "quiet"
    assert box(UNCLEAR, None, None, "silent") == "hedged"
    assert box(FOUND, "money", 90.0, {"kind": "money", "amount": 100, "or": 90}) == "right"


def test_the_command_line(capsys):
    path = str(DOCS / "loan-table.txt")
    assert main(["read", path]) == 0
    out = capsys.readouterr().out
    assert "loan sanction letter, 2 pages" in out
    assert "Interest rate" in out and "8.75%" in out and "page 1" in out

    assert main(["read", path, "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["kind"] == "loan"
    rate = next(c for c in data["clauses"] if c["id"] == "rate")
    assert rate["status"] == "found" and rate["value"]["amount"] == 8.75 and rate["page"] == 1

    assert main(["read", str(DOCS / "rental-plain.txt")]) == 0
    assert "the document is silent" in capsys.readouterr().out

    assert main(["check", str(DOCS / "rental-legalese.txt"), "The notice period is 1 month."]) == 2
    assert "says otherwise" in capsys.readouterr().out
