"""Read the title, abstract and main text from a PDF."""

import re
from dataclasses import dataclass

from .text import clean_paper

_ABSTRACT = re.compile(r"\bA\s?BSTRACT\b[\s.:—–-]*", re.I)
_ABSTRACT_END = re.compile(
    r"^\s*(?:(?:1|I)\.?\s+)?I\s?NTRODUCTION\b|^\s*(?:Keywords|Index Terms|CCS Concepts)\b", re.I | re.M
)


class UnreadablePaper(ValueError):
    pass


@dataclass
class Paper:
    title: str
    abstract: str
    text: str


def find_abstract(text):
    """Text between the abstract heading and the introduction, or the opening if there is no heading."""
    start = _ABSTRACT.search(text[:8000])
    begin = start.end() if start else 0
    end = _ABSTRACT_END.search(text, begin)
    stop = end.start() if end and end.start() - begin < 5000 else begin + 1800
    return re.sub(r"\s+", " ", re.sub(r"-\n(?=[a-z])", "", text[begin:stop])).strip()


def _title(page):
    """The largest text in the top half of page one."""
    lines = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            text = "".join(s["text"] for s in line["spans"]).strip()
            horizontal = abs(line["dir"][1]) < 0.1  # skips the arXiv stamp in the margin
            if len(text) > 3 and horizontal and line["bbox"][1] < page.rect.height / 2:
                lines.append((max(s["size"] for s in line["spans"]), text))
    if not lines:
        return ""
    biggest = max(size for size, _ in lines)
    return " ".join(text for size, text in lines if size > biggest - 0.5)[:300]


def read_pdf(source):
    """`source` is a path, or the bytes of an uploaded file."""
    import pymupdf

    try:
        doc = pymupdf.open(stream=source, filetype="pdf") if isinstance(source, bytes) else pymupdf.open(source)
    except (pymupdf.FileDataError, pymupdf.FileNotFoundError) as e:
        raise UnreadablePaper(f"Could not open this PDF: {e}") from e
    with doc:
        if doc.needs_pass:
            raise UnreadablePaper("This PDF is password protected.")
        text = "\n".join(page.get_text() for page in doc)
        if len(text.strip()) < 1000:
            raise UnreadablePaper("Could not read enough text from this PDF. It may be a scan.")
        text = clean_paper(text, scrub=False)
        return Paper(_title(doc[0]), find_abstract(text), text)
