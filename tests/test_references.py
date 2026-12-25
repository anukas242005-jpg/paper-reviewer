import json
import urllib.error

import pytest

from paper_reviewer import references as refs

ARXIV = """<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>http://arxiv.org/abs/2401.00001v2</id>
<published>2024-01-02T00:00:00Z</published><title>Peer  Review
 Models</title><summary>Language models for peer review.</summary><author><name>Zoë Müller</name></author></entry>
</feed>"""
WORK = {
    "id": "https://openalex.org/W1",
    "doi": "https://doi.org/10.1/x",
    "title": "Peer review models",
    "publication_year": 2024,
    "cited_by_count": 7,
    "abstract_inverted_index": {"review": [1], "Peer": [0], "scores": [2]},
    "authorships": [{"author": {"display_name": "Zoë Müller"}}],
    "primary_location": {"source": {"display_name": "Science & Review"}},
}


def paper(title, **more):
    return refs.Reference(title, ("A Author",), 2024, more.pop("abstract", ""), "https://e.org/" + title[:3], **more)


def test_keywords_cannot_change_the_search():
    assert refs.parse_keywords('peer review; "LLM") OR all:x, Peer Review\n') == ["peer review", "LLM OR all x"]
    assert refs.parse_keywords(" , ;") == []


def test_reading_both_sources_and_merging():
    a, b = refs.read_arxiv(ARXIV)[0], refs.read_openalex(json.dumps({"results": [WORK]}))[0]
    assert (a.title, a.year, a.arxiv_id) == ("Peer Review Models", 2024, "2401.00001")
    assert b.abstract == "Peer review scores"
    (one,) = refs.merge([a, b])
    assert one.published_in == "Science & Review" and one.arxiv_id == "2401.00001" and one.citations == 7


def test_notices_are_left_out():
    titles = ["Publisher Correction: A", "Retraction Note: B", "Error correction: a survey", "Correction of bias"]
    assert [p.title for p in refs.merge([paper(t) for t in titles])] == titles[2:]


def test_rank_prefers_the_idea_and_drops_papers_without_any_keyword():
    papers = [
        paper("Peer review in medicine", abstract="Hospital journals and editors."),
        paper("Peer review calibration", abstract="Calibrating scores with similar papers."),
        paper("Compositional art", abstract="Paintings."),
    ]
    found = refs.rank(papers, "calibrating scores using similar papers", ["peer reviews"])
    assert [p.title for p in found] == ["Peer review calibration", "Peer review in medicine"]


def test_bibtex_is_safe_and_keys_are_unique():
    text = refs.bibtex([paper("Costs & {gains}", published_in="J", doi="10.1/x"), paper("Costs again", arxiv_id="1")])
    assert "@article{author2024costs," in text and "@misc{author2024costs2," in text
    assert r"title = {{Costs \& gains}}" in text and "eprint = {1}" in text


def test_one_source_down_is_reported_and_years_hold(monkeypatch):
    def busy(*_):
        raise urllib.error.HTTPError("u", 429, "busy", {}, None)

    def arxiv(keywords, first, last, operator):
        return refs.read_arxiv(ARXIV)

    monkeypatch.setattr(refs.time, "sleep", lambda _: None)
    monkeypatch.setattr(refs, "SOURCES", {"OpenAlex": busy, "arXiv": arxiv})
    found, problems = refs.find("idea", ["peer review"], 2024, 2024)
    assert len(found) == 1 and "OpenAlex is busy" in problems[0]
    assert refs.find("idea", ["peer review"], 2020, 2021)[0] == []
    monkeypatch.setattr(refs, "SOURCES", {"OpenAlex": busy, "arXiv": busy})
    with pytest.raises(refs.SearchFailed):
        refs.find("idea", ["peer review"], 2024, 2024)
    with pytest.raises(ValueError, match="keyword"):
        refs.find("idea", [], 2024, 2024)


def test_only_keywords_and_years_are_sent(monkeypatch):
    sent = []
    monkeypatch.setattr(refs.time, "sleep", lambda _: None)
    monkeypatch.setattr(refs, "_get", lambda url, params: sent.append(str(params)) or '{"results": []}')
    monkeypatch.setattr(refs, "SOURCES", {"OpenAlex": refs.search_openalex})
    refs.find("my secret idea", ["peer review", "scores"], 2020, 2024)
    assert len(sent) == 2 and "peer review" in sent[0] and "2020-2024" in sent[0]
    assert not any("secret" in s for s in sent)


def test_reading_crossref():
    item = {"DOI": "10.1/a", "title": ["Soil &amp; <i>yield</i>"], "issued": {"date-parts": [[2019, 2]]},
            "abstract": "<jats:p>Compost helps.</jats:p>", "author": [{"family": "Rao"}, {}]}  # fmt: skip
    undated = {"DOI": "10.1/b", "title": ["X"], "issued": {"date-parts": [[None]]}}
    (one,) = refs.read_crossref(json.dumps({"message": {"items": [item, undated]}}))
    assert (one.title, one.year, one.abstract, one.authors) == ("Soil & yield", 2019, "Compost helps.", ("Rao",))
