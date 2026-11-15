"""fineprint read agreement.pdf · fineprint check agreement.pdf "what I was told" """

from __future__ import annotations

import argparse
import json
import textwrap
from pathlib import Path

from .document import load
from .read import FOUND, SILENT, UNCLEAR, Report, check, read

_KIND = {"rental": "rental agreement", "loan": "loan sanction letter"}


def _wrap(text: str, indent: str = "    ") -> str:
    return textwrap.fill(f"“{text}”", width=96, initial_indent=indent, subsequent_indent=indent)


def render(report: Report) -> str:
    pages = report.document.pages
    lines = [
        f"{report.document.name} — {_KIND[report.kind]}, {pages} page{'' if pages == 1 else 's'}",
        "",
    ]
    for finding in report.findings:
        title = finding.clause.title
        if finding.status == FOUND:
            assert finding.value is not None
            lines.append(f"{title:<28} {finding.value.say():<22} page {finding.page}")
            lines.append(_wrap(finding.quote))
            for mention in finding.also:
                lines.append(f"    but page {mention.page} also says {mention.value.say()}:")
                lines.append(_wrap(mention.quote, "      "))
        elif finding.status == UNCLEAR:
            lines.append(f"{title:<28} {'unclear — read this':<22} page {finding.page}")
            lines.append(_wrap(finding.quote))
            lines.append(f"    ({finding.note})")
        else:
            lines.append(f"{title:<28} the document is silent")
        lines.append("")
    silent = [f.clause.title.lower() for f in report.findings if f.status == SILENT]
    if silent:
        lines.append(
            "Silent means the words were not found, not that the answer is no. "
            "If nothing is written about " + ", ".join(silent) + ", ask, and get it in writing."
        )
    return "\n".join(lines).rstrip() + "\n"


def as_json(report: Report) -> str:
    return json.dumps(
        {
            "document": report.document.name,
            "kind": report.kind,
            "clauses": [
                {
                    "id": f.clause.id,
                    "status": f.status,
                    "value": None
                    if f.value is None
                    else {
                        "kind": f.value.kind,
                        "amount": f.value.amount,
                        "unit": f.value.unit,
                        "text": f.value.text,
                    },
                    "page": f.page,
                    "quote": f.quote,
                    "also": [
                        {"page": m.page, "amount": m.value.amount, "quote": m.quote} for m in f.also
                    ],
                }
                for f in report.findings
            ],
        },
        indent=2,
        ensure_ascii=False,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="fineprint", description="What did I actually agree to?")
    sub = parser.add_subparsers(dest="command", required=True)

    reader = sub.add_parser("read", help="find the clauses that cost money")
    reader.add_argument("file", type=Path)
    reader.add_argument("--kind", choices=("rental", "loan"), help="skip the guess")
    reader.add_argument("--json", action="store_true")

    checker = sub.add_parser("check", help="check something you were told against the document")
    checker.add_argument("file", type=Path)
    checker.add_argument("claim")

    args = parser.parse_args(argv)
    document = load(args.file)

    if args.command == "read":
        try:
            report = read(document, args.kind)
        except ValueError as error:
            parser.exit(2, f"fineprint: {error}\n")
        print(as_json(report) if args.json else render(report), end="" if not args.json else "\n")
        return 0

    result = check(document, args.claim)
    verdict = {
        "supported": "The document says so",
        "contradicted": "The document says otherwise",
        "unsupported": "The document does not say this",
    }[result.label]
    if result.opposite:
        verdict = "The document does not say this, and this passage may say the opposite"
    print(f"{verdict}." + (f"  (page {result.page})" if result.page else ""))
    if result.quote:
        print(_wrap(result.quote, "  "))
    # The first reason is how much of the wording matched, by sentence number:
    # useful to a program, noise to someone holding a lease.
    for reason in result.reasons[1:]:
        print(f"  - {reason}")
    return {"supported": 0, "contradicted": 2}.get(result.label, 1)


if __name__ == "__main__":
    raise SystemExit(main())
