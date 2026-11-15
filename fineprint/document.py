"""A document as sentences that remember which page they came from.

Everything fineprint says has to be traceable to a line on a page, so the page
number is attached to each sentence at the moment the text is read and never
worked out afterwards.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from grounded.text import sentences

_SPACE = re.compile(r"[ \t ]+")
# A clause number at the start of a line: "4.", "4.2", "(iv)", "(a)".
_NUMBERED = re.compile(r"^\s*(?:\(?[ivxlc]{1,5}\)|\(?[a-z]\)|\d{1,2}(?:\.\d{1,2})*[.)])\s+", re.I)
_MARKER = re.compile(r"^\(?(?:\d{1,2}(?:\.\d{1,2})*|[ivxlc]{1,5}|[a-z])[.)]$", re.I)
# A row of a table: a short label, a colon, a value. "Tenure : 240 months".
_ROW = re.compile(r"^[A-Za-z][A-Za-z0-9 /&().'-]{1,45}?\s*:\s*\S")


@dataclass(frozen=True)
class Line:
    text: str
    page: int


@dataclass(frozen=True)
class Document:
    name: str
    lines: tuple[Line, ...]

    @property
    def texts(self) -> list[str]:
        return [line.text for line in self.lines]

    @property
    def pages(self) -> int:
        return max((line.page for line in self.lines), default=0)


def _split(page_text: str) -> list[str]:
    """One page of raw text into sentences.

    Agreements are numbered clauses, and a PDF breaks every line where the
    paper did. So lines are joined back into paragraphs first, with a new
    paragraph at each blank line and at each clause number, and only then
    split into sentences.
    """
    paragraphs: list[str] = []
    current: list[str] = []
    for raw in page_text.splitlines():
        line = _SPACE.sub(" ", raw).strip()
        if line and _ROW.match(line):
            # A table row stands alone. Run together, five rows read as one
            # sentence and every figure in it belongs to every label.
            if current:
                paragraphs.append(" ".join(current))
            paragraphs.append(line)
            current = []
        elif not line or _NUMBERED.match(line):
            if current:
                paragraphs.append(" ".join(current))
            current = [line] if line else []
        else:
            current.append(line)
    if current:
        paragraphs.append(" ".join(current))
    out: list[str] = []
    for paragraph in paragraphs:
        pending = ""
        for sentence in sentences(paragraph):
            # "4." on its own is a clause number that the splitter cut off;
            # it belongs to the sentence it numbers.
            if _MARKER.match(sentence):
                pending = f"{pending}{sentence} "
            else:
                out.append(pending + sentence)
                pending = ""
        if pending.strip():
            out.append(pending.strip())
    return out


def from_pages(name: str, pages: list[str]) -> Document:
    lines = [
        Line(sentence, number)
        for number, text in enumerate(pages, start=1)
        for sentence in _split(text)
    ]
    return Document(name, tuple(lines))


def load(path: Path) -> Document:
    """Read a PDF or a text file. In a text file, a form feed starts a new page."""
    if path.suffix.lower() == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError as error:
            raise SystemExit(
                'Reading a PDF needs pypdf: pip install "fineprint[pdf]". '
                "Or save the agreement as text and pass that."
            ) from error
        reader = PdfReader(str(path))
        pages = [page.extract_text() or "" for page in reader.pages]
        if not any(text.strip() for text in pages):
            raise SystemExit(
                f"{path.name} has no text in it — it is probably a scan. "
                "fineprint reads text, not pictures of text; run it through OCR first."
            )
        return from_pages(path.name, pages)
    return from_pages(path.name, path.read_text(encoding="utf-8").split("\f"))
