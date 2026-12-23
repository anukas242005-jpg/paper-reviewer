import pytest

from paper_reviewer.text import clean_paper, scrub_venue, weakness_part


@pytest.mark.parametrize(
    "box, expected",
    [
        ("**Strengths:**\n- good\n\n**Weaknesses:**\n- bad", "- bad"),
        ("### Strengths\ngood\n### Weaknesses\nbad", "bad"),
        ("Weaknesses:\nbad\nStrengths:\ngood", "bad"),
        ("Strengths: good\nWeaknesses: bad one", "bad one"),
        ("The paper is fine.", ""),
    ],
)
def test_weakness_part(box, expected):
    assert weakness_part(box) == expected


def test_scrub_removes_every_venue_name():
    text = "Under review as a conference paper at ICLR 2027\nWe follow NeurIPS 2025 and iclr rules."
    assert scrub_venue(text).strip() == "We follow [VENUE] and [VENUE] rules."


def test_clean_paper_drops_line_numbers_and_references():
    body = "word " * 2000
    cleaned = clean_paper(f"000\n001\n{body}\nREFERENCES\nSmith 2020")
    assert cleaned == body.strip()
