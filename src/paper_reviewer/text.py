"""Cleaning of paper and review text."""

import re

from .config import MAX_PAPER_CHARS

_VENUE = re.compile(
    r"\b(ICLR|NeurIPS|NIPS|International Conference on Learning Representations"
    r"|Neural Information Processing Systems)\b(\s*['’]?\d{2,4})?",
    re.I,
)
_BANNER = re.compile(
    r"^.*(under review as a conference paper|published as a conference paper"
    r"|conference on neural information processing systems).*$",
    re.I | re.M,
)
_WEAK_HEADING = re.compile(
    r"^[\s#*_>\-\d.()]*(?:(?:main|major|key|potential)\s+)?(?:weakness(?:es)?|cons)\b"
    r"[^\n]{0,25}?(?:[:*_]+|$)",
    re.I | re.M,
)
_STRONG_HEADING = re.compile(r"^[\s#*_>]*(?:strengths?|pros)\b\s*[:*_]*\s*$", re.I | re.M)


def scrub_venue(text):
    """Remove venue names, so that only the prompt can reveal the venue."""
    return _VENUE.sub("[VENUE]", _BANNER.sub("", text))


def clean_paper(text, scrub=True):
    """Keep the main text: no margin line numbers, references or appendix."""
    text = re.sub(r"^\d{3,4}\s*$\n?", "", text, flags=re.M)
    refs = re.search(r"^\s*R\s?EFERENCES\s*$", text, re.I | re.M)
    if refs and refs.start() > 8000:
        text = text[: refs.start()]
    text = re.sub(r"\n{3,}", "\n\n", text)
    return (scrub_venue(text) if scrub else text).strip()[:MAX_PAPER_CHARS]


def weakness_part(text):
    """Split a combined strengths/weaknesses box. Returns "" if no heading is found."""
    heading = _WEAK_HEADING.search(text)
    if not heading:
        return ""
    weak = text[heading.end() :]
    strong = _STRONG_HEADING.search(weak)
    return (weak[: strong.start()] if strong else weak).strip()
