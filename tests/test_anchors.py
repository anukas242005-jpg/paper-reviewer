import pytest

from paper_reviewer import anchors
from paper_reviewer.model import normalize


def make_anchors(tiny_model):
    rows = [
        {"title": p["title"], "abstract": p["abstract"], "url": "u", "percentile": i * 37 % 100, "weaknesses": []}
        for i, p in enumerate(tiny_model.papers)
    ]
    matrix = tiny_model.vectorizer.transform(normalize(r["title"], r["abstract"]) for r in rows)
    return anchors.Anchors(rows, matrix, tiny_model.vectorizer)


def test_anchors_cover_all_thirds_and_exclude_the_paper(tiny_model):
    own = tiny_model.papers[3]
    chosen = make_anchors(tiny_model).choose(own["title"], own["abstract"])
    assert len(chosen) == 6 and own["title"] not in [c["title"] for c in chosen]
    bands = sorted(0 if c["percentile"] < 33 else 1 if c["percentile"] < 67 else 2 for c in chosen)
    assert bands == [0, 0, 1, 1, 2, 2]
    assert chosen == make_anchors(tiny_model).choose(own["title"], own["abstract"])


def test_sentence_is_rounded_and_reads_well():
    assert "above about 40%" in anchors.sentence(44) and "above about 50%" in anchors.sentence(45)
    assert "lowest rated" in anchors.sentence(3) and "highest rated" in anchors.sentence(98)


def test_leading_number():
    assert anchors.leading_number("6: marginally above") == 6
    assert anchors.leading_number(4) == 4 and anchors.leading_number(None) is None


def test_placement_check():
    anchors._check([{"percentile": 0}])
    for bad in ([], [{"percentile": 101}]):
        with pytest.raises(ValueError):
            anchors._check(bad)
