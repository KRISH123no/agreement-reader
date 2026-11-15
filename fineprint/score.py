"""Score the reader against documents someone has labelled by hand.

    python -m fineprint.score evaluation/labels/synthetic.json
    python -m fineprint.score evaluation/private/labels.json     # your own, never committed

A labels file lists documents and, for each clause, either the figure a person
found in it or the word "silent". Every clause of every document then falls
into exactly one of seven boxes:

  right        a figure was reported and it is the labelled one
  wrong        a figure was reported and it is not
  invented     a figure was reported and the label says the document has none
  missed       the reader said silent and the label has a figure
  abstained    the label has a figure; the reader pointed at a passage and gave none
  hedged       the label has no figure; the reader pointed at a passage and gave none
  quiet        both say silent

Precision is right / (right + wrong + invented): of the figures it gave you,
how many to believe. Recall is right / (everything the label has a figure
for): of the figures that were there, how many it gave you. An abstention
costs recall and not precision, which is the trade the reader is built to make.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

from .clauses import clauses_for
from .document import load
from .read import FOUND, SILENT, read

BOXES = ("right", "wrong", "invented", "missed", "abstained", "hedged", "quiet")


def box(status: str, kind: str | None, amount: float | None, expected) -> str:
    """Which of the seven boxes one clause falls into."""
    if expected == "silent":
        if status == SILENT:
            return "quiet"
        return "invented" if status == FOUND else "hedged"
    if status == SILENT:
        return "missed"
    if status != FOUND:
        return "abstained"
    accepted = {float(expected["amount"])}
    if "or" in expected:
        # The document itself gives two figures; either is a correct reading.
        accepted.add(float(expected["or"]))
    return "right" if kind == expected["kind"] and amount in accepted else "wrong"


def score(labels_path: Path, root: Path) -> tuple[Counter, dict[str, Counter], list[str]]:
    labels = json.loads(labels_path.read_text(encoding="utf-8"))
    total: Counter = Counter()
    per_clause: dict[str, Counter] = {}
    problems: list[str] = []
    for entry in labels["documents"]:
        report = read(load(root / entry["file"]), entry["kind"])
        found = {f.clause.id: f for f in report.findings}
        for clause in clauses_for(entry["kind"]):
            if clause.id not in entry["expect"]:
                raise SystemExit(f"{entry['file']}: no label for {clause.id}")
            finding = found[clause.id]
            value = finding.value
            result = box(
                finding.status,
                None if value is None else value.kind,
                None if value is None else value.amount,
                entry["expect"][clause.id],
            )
            total[result] += 1
            per_clause.setdefault(clause.id, Counter())[result] += 1
            if result in ("wrong", "invented", "missed"):
                said = "silent" if value is None else value.say()
                problems.append(f"{entry['file']}: {clause.id} — {result}; reader said {said}")
    return total, per_clause, problems


def summary(total: Counter) -> tuple[float | None, float | None]:
    given = total["right"] + total["wrong"] + total["invented"]
    there = total["right"] + total["wrong"] + total["missed"] + total["abstained"]
    # A wrong figure is counted against recall too: the right one was there
    # and was not reported.
    return (
        total["right"] / given if given else None,
        total["right"] / there if there else None,
    )


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print(__doc__)
        return 2
    labels_path = Path(args[0])
    total, per_clause, problems = score(labels_path, Path.cwd())
    documents = len(json.loads(labels_path.read_text(encoding="utf-8"))["documents"])
    print(f"{documents} documents, {sum(total.values())} clauses\n")
    print(f"{'clause':<16}" + "".join(f"{name:>11}" for name in BOXES))
    for clause, counts in per_clause.items():
        print(f"{clause:<16}" + "".join(f"{counts[name]:>11}" for name in BOXES))
    print(f"{'all':<16}" + "".join(f"{total[name]:>11}" for name in BOXES))
    precision, recall = summary(total)
    show = lambda v: "n/a" if v is None else f"{100 * v:.1f}%"  # noqa: E731
    print(f"\nprecision {show(precision)}   recall {show(recall)}")
    for problem in problems:
        print(f"  {problem}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
