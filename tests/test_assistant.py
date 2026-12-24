from pathlib import Path

import pytest
from conftest import make_assessment

from paper_reviewer import anchors, assistant, config
from paper_reviewer.model import normalize
from paper_reviewer.pdf import Paper
from paper_reviewer.venues import CATALOG, acceptance_rates

TITLE, ABSTRACT = "Better parsing", "We study sentence parsing and translation with a dialogue corpus."


def test_normalize_hides_venue_names_and_formatting():
    assert normalize("At NeurIPS", r"\textbf{Fast} (Li et al. 2020) https://x.y KDD!") == "at fast li"


def test_matching_ranks_the_right_venue_first(tiny_model):
    matches = assistant.match_venues(tiny_model, TITLE, ABSTRACT, k=3)
    assert matches[0].venue.key == "acl"
    assert "parsing" in matches[0].terms
    assert all(p["venue"] == "acl" for p in matches[0].similar)
    assert abs(sum(m.share for m in matches) - 1) < 1e-6


def test_matching_can_be_limited_to_journals(tiny_model):
    assert [m.venue.key for m in assistant.match_venues(tiny_model, TITLE, ABSTRACT, kind="journal")] == ["tmlr"]


def test_similar_never_returns_the_paper_itself(tiny_model):
    own = tiny_model.papers[0]
    assert own["title"] not in [p["title"] for p in tiny_model.similar(own["title"].upper(), own["abstract"], k=40)]


def test_reviews_are_optional(tiny_model, monkeypatch, tmp_path):
    monkeypatch.setattr(config, "RAW", tmp_path)
    assert assistant.similar_reviews(tiny_model, TITLE, ABSTRACT, "acl") == ([], None)


def test_prompt_has_the_rate_only_when_it_is_known():
    rate = acceptance_rates()["acl"][0]
    prompt = assistant.assessment_prompt("P", CATALOG["acl"], [])
    assert f"accepted {rate.value:.0%} of submissions in {rate.year}" in prompt
    assert "of submissions in" not in assistant.assessment_prompt("P", CATALOG["jair"], [])


@pytest.mark.parametrize(
    "items",
    [[], [make_assessment(level="great")], [make_assessment(improvements=[])],
     [make_assessment(novelty={"score": 9, "reason": ""})]],
)  # fmt: skip
def test_bad_assessments_are_rejected(items):
    with pytest.raises(ValueError):
        assistant._check(items)


def test_report(tiny_model):
    assistant._check([make_assessment()])
    paper = Paper(TITLE, ABSTRACT, "text")
    matches = assistant.match_venues(tiny_model, TITLE, ABSTRACT)
    text = assistant.report(paper, matches, assistant.Evaluation(CATALOG["acl"], make_assessment(), [], None))
    assert "Competitiveness for ACL: borderline" in text
    assert "| Novelty | 3/5 | because / of this |" in text
    assert "[high] No baseline." in text and "not a chance of acceptance" in text
    assert "Competitiveness" not in assistant.report(paper, matches)


def test_placement_only_where_it_was_tested(tiny_model, monkeypatch):
    reference = {"title": "Ref", "url": "http://r", "percentile": 20}
    chooser = type("Chooser", (), {"choose": lambda *_: [reference]})()
    sent = []
    monkeypatch.setattr(assistant, "similar_reviews", lambda *_: ([], None))
    monkeypatch.setattr(assistant, "assess", lambda *_: make_assessment())
    monkeypatch.setattr(anchors, "load", lambda _: chooser)
    placed = {"comparison": "Above A.", "stronger_than": ["A"], "percentile": 74}
    monkeypatch.setattr(anchors, "place", lambda text, _: sent.append(text) or placed)
    monkeypatch.setattr(anchors, "CACHE", Path(__file__))  # any file that exists
    full = Paper(TITLE, ABSTRACT, "Submitted to ICLR 2027. " + "word " * 3000)
    done = assistant.evaluate(tiny_model, full, CATALOG["iclr"])
    text = assistant.report(full, [], done)
    assert "ICLR: stronger than most" in text and "about 70% of ICLR 2026" in text and "- A: [Ref]" in text
    assert "ICLR" not in sent[0]
    assert assistant.evaluate(tiny_model, full, CATALOG["chi"]).placement is None
    assert assistant.evaluate(tiny_model, Paper(TITLE, ABSTRACT, ABSTRACT), CATALOG["iclr"]).placement is None
    assert len(sent) == 1


def test_rates_are_sane_and_unique():
    for key, rates in acceptance_rates().items():
        assert key in CATALOG
        years = [r.year for r in rates]
        assert years == sorted(set(years), reverse=True)
        assert all(0.05 < r.value < 0.6 and r.source.startswith("https://") for r in rates)
