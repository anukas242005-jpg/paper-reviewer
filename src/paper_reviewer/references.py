"""Find papers to cite for an idea. Only the keywords are sent out; ranking by the idea happens locally."""

import json
import os
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ElementTree
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from html import unescape

from sklearn.feature_extraction.text import TfidfVectorizer

OPENALEX = "https://api.openalex.org/works"
CROSSREF = "https://api.crossref.org/works"
ARXIV = "https://export.arxiv.org/api/query"
ATOM = {"a": "http://www.w3.org/2005/Atom", "x": "http://arxiv.org/schemas/atom"}
PER_SOURCE = 60
ENOUGH = 20  # with fewer papers matching every keyword, papers matching any of them are added
MAX_KEYWORDS = 8
MIN_SHARE = 0.4  # papers scoring far below the best match are left out


BUSY = {
    "OpenAlex": "OpenAlex is busy, so some papers may be missing. Searching again in a few minutes may find more.",
    "Crossref": "Crossref is busy, so some published papers may be missing.",
    "arXiv": "arXiv is busy, so some recent preprints may be missing.",
}


# Notices about a paper carry its title but are not something to cite.
NOTICE = re.compile(r"(publisher |author )?(correction|erratum|corrigendum|retraction|retracted)\b.{0,12}:", re.I)


class SearchFailed(RuntimeError):
    pass


@dataclass(frozen=True)
class Reference:
    title: str
    authors: tuple
    year: int
    abstract: str
    url: str
    published_in: str = ""
    doi: str = ""
    arxiv_id: str = ""
    citations: int | None = None  # None when the source does not count them
    matched: tuple = field(default=())
    score: float = 0.0


def parse_keywords(text):
    """Keywords separated by commas, semicolons or new lines, without characters that search engines interpret."""
    found = []
    for part in re.split(r"[,;\n]", text):
        word = re.sub(r"\s+", " ", re.sub(r"[^\w\s\-+.]", " ", part)).strip(" -+.")
        if word and word.lower() not in [f.lower() for f in found]:
            found.append(word)
    return found[:MAX_KEYWORDS]


def _get(url, params):
    request = urllib.request.Request(
        f"{url}?{urllib.parse.urlencode(params)}", headers={"User-Agent": "literature-search/1.0"}
    )
    for wait in (3, 8, None):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or wait is None:
                raise
        time.sleep(wait)


def _clean(text):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text or "")).strip()


def _join(keywords, operator, prefix=""):
    return f" {operator} ".join(f'{prefix}"{k}"' for k in keywords)


def read_openalex(payload):
    found = []
    for r in json.loads(payload)["results"]:
        words = sorted((i, w) for w, places in (r.get("abstract_inverted_index") or {}).items() for i in places)
        source = ((r.get("primary_location") or {}).get("source") or {}).get("display_name") or ""
        doi = (r.get("doi") or "").removeprefix("https://doi.org/")
        arxiv = re.fullmatch(r"10\.48550/arxiv\.(.+)", doi, re.I)
        if r.get("title") and r.get("publication_year"):
            found.append(
                Reference(
                    title=_clean(r["title"]),
                    authors=tuple(a["author"]["display_name"] for a in r["authorships"] if a["author"]["display_name"]),
                    year=r["publication_year"],
                    abstract=_clean(" ".join(w for _, w in words)),
                    url=f"https://doi.org/{urllib.parse.quote(doi)}" if doi else r["id"],
                    published_in="arXiv" if arxiv else _clean(source),
                    doi=doi,
                    arxiv_id=arxiv.group(1) if arxiv else "",
                    citations=r.get("cited_by_count"),
                )
            )
    return found


def read_arxiv(payload):
    found = []
    for e in ElementTree.fromstring(payload).findall("a:entry", ATOM):
        link = e.findtext("a:id", "", ATOM)
        if "/abs/" not in link:  # arXiv reports errors as an entry
            raise ValueError(_clean(e.findtext("a:summary", "unexpected answer", ATOM)))
        number = re.sub(r"v\d+$", "", link.split("/abs/")[1])
        found.append(
            Reference(
                title=_clean(e.findtext("a:title", "", ATOM)),
                authors=tuple(_clean(a.findtext("a:name", "", ATOM)) for a in e.findall("a:author", ATOM)),
                year=int(e.findtext("a:published", "", ATOM)[:4]),
                abstract=_clean(e.findtext("a:summary", "", ATOM)),
                url=f"https://arxiv.org/abs/{urllib.parse.quote(number)}",
                published_in="arXiv",
                doi=e.findtext("x:doi", "", ATOM),
                arxiv_id=number,
            )
        )
    return found


def read_crossref(payload):
    found = []
    for r in json.loads(payload)["message"]["items"]:
        year = r.get("issued", {}).get("date-parts", [[None]])[0][0]
        if r.get("title") and year:
            names = [_clean(f"{a.get('given', '')} {a.get('family', '')}") for a in r.get("author", [])]
            found.append(
                Reference(
                    title=_clean(unescape(r["title"][0])),
                    authors=tuple(n for n in names if n),
                    year=year,
                    abstract=_clean(unescape(r.get("abstract", ""))).removeprefix("Abstract "),
                    url=f"https://doi.org/{urllib.parse.quote(r['DOI'])}",
                    published_in=_clean(unescape((r.get("container-title") or [""])[0])),
                    doi=r["DOI"],
                    citations=r.get("is-referenced-by-count"),
                )
            )
    return found


def search_openalex(keywords, first, last, operator):
    params = {
        "search": _join(keywords, operator),
        "filter": f"publication_year:{first}-{last},type:article|preprint|review,is_retracted:false",
        "per-page": PER_SOURCE,
        "select": "id,doi,title,publication_year,cited_by_count,abstract_inverted_index,authorships,primary_location",
    }
    if os.environ.get("OPENALEX_API_KEY"):
        params["api_key"] = os.environ["OPENALEX_API_KEY"]
    return read_openalex(_get(OPENALEX, params))


def search_arxiv(keywords, first, last, operator):
    query = f"({_join(keywords, operator, 'all:')}) AND submittedDate:[{first}01010000 TO {last}12312359]"
    params = {"search_query": query, "max_results": PER_SOURCE, "sortBy": "relevance"}
    return read_arxiv(_get(ARXIV, params))


def search_crossref(keywords, first, last, operator):
    if operator == "OR":  # its search has no operators: it already returns the closest matches
        return []
    kinds = ("journal-article", "proceedings-article")
    dates = f"from-pub-date:{first},until-pub-date:{last}"
    params = {
        "query.bibliographic": " ".join(keywords),
        "filter": ",".join([dates, *(f"type:{k}" for k in kinds)]),
        "rows": PER_SOURCE,
        "select": "DOI,title,abstract,issued,container-title,is-referenced-by-count,author",
    }
    return read_crossref(_get(CROSSREF, params))


SOURCES = {"OpenAlex": search_openalex, "Crossref": search_crossref, "arXiv": search_arxiv}


def _search_one(name, keywords, first, last):
    """(papers, problem). Asks for every keyword first, then for any of them if that finds too little."""
    found = []
    try:
        found = SOURCES[name](keywords, first, last, "AND")
        if len(found) < ENOUGH and len(keywords) > 1:
            time.sleep(3)  # arXiv asks for this pause between requests
            found += SOURCES[name](keywords, first, last, "OR")
    except urllib.error.HTTPError as e:
        return found, BUSY[name] if e.code in (429, 503) else f"{name} answered with error {e.code}."
    except (OSError, ValueError, KeyError, ElementTree.ParseError):
        return found, f"{name} could not be reached or gave an unreadable answer."
    return found, None


def _same_title(title):
    return re.sub(r"[^a-z0-9]+", "", unicodedata.normalize("NFKD", title).lower()) or title


def merge(papers):
    """One entry per title. The published version wins over the preprint, and missing details are filled in."""
    kept = {}
    for p in papers:
        if NOTICE.match(p.title):
            continue
        key = _same_title(p.title)
        if key not in kept:
            kept[key] = p
            continue
        best, other = sorted([kept[key], p], key=lambda x: x.published_in in ("", "arXiv"))
        counts = [x.citations for x in (best, other) if x.citations is not None]
        kept[key] = replace(
            best,
            abstract=best.abstract or other.abstract,
            arxiv_id=best.arxiv_id or other.arxiv_id,
            doi=best.doi or other.doi,
            citations=max(counts, default=None),
        )
    return list(kept.values())


def _mentions(keyword, text):
    """1 if the keyword appears (allowing plurals and two words in between), 0.5 if its words are scattered, else 0."""
    words = [rf"\b{re.escape(w.rstrip('s') or w)}\w{{0,3}}\b" for w in keyword.lower().split()]
    if re.search(r"(?:\W+\w+){0,2}?\W+".join(words), text):
        return 1
    return 0.5 if all(re.search(w, text) for w in words) else 0


def rank(papers, idea, keywords):
    """Closest in wording to the idea and keywords first."""
    if not papers:
        return []
    texts = [f"{p.title}. {p.abstract}".lower() for p in papers]
    vec = TfidfVectorizer(stop_words="english", sublinear_tf=True, ngram_range=(1, 2))
    matrix = vec.fit_transform([*texts, f"{idea} {' '.join(keywords)}".lower()])
    closeness = (matrix[:-1] @ matrix[-1].T).toarray().ravel()
    ranked = []
    for p, text, c in zip(papers, texts, closeness):
        found = {k: _mentions(k, text) for k in keywords}
        matched = tuple(k for k in keywords if found[k])
        if not matched:
            continue
        # Half for the idea, half for covering the keywords, so one shared phrase is not enough.
        if not p.abstract:  # a short title alone looks closer than it is
            c *= 0.6
        score = c / (closeness.max() or 1) + sum(found.values()) / len(keywords)
        ranked.append(replace(p, matched=matched, score=float(score)))
    best = max((p.score for p in ranked), default=0)
    return sorted((p for p in ranked if p.score >= MIN_SHARE * best), key=lambda p: -p.score)


def find(idea, keywords, first, last, count=20):
    """(references, problems). Raises SearchFailed if no source answered."""
    if not keywords:
        raise ValueError("Add at least one keyword.")
    if first > last:
        raise ValueError("The first year must not be after the last year.")
    with ThreadPoolExecutor(len(SOURCES)) as pool:
        answers = list(pool.map(lambda name: _search_one(name, keywords, first, last), SOURCES))
    papers, problems = [p for found, _ in answers for p in found], [x for _, x in answers if x]
    if not papers and len(problems) == len(SOURCES):
        raise SearchFailed("None of the paper databases answered. Check your connection, or try again in a minute.")
    papers = [p for p in merge(papers) if first <= p.year <= last]
    return rank(papers, idea, keywords)[:count], problems


def _tex(text):
    text = text.replace("\\", " ").replace("{", "").replace("}", "")
    return re.sub(r"([&%$#_])", r"\\\1", text)


def bibtex(papers):
    entries, used = [], set()
    for p in papers:
        surname = p.authors[0].split()[-1] if p.authors else "unknown"
        word = next((w for w in re.findall(r"[A-Za-z]{4,}", p.title)), "paper")
        plain = unicodedata.normalize("NFKD", f"{surname}{p.year}{word}").encode("ascii", "ignore").decode()
        base = key = re.sub(r"[^a-z0-9]", "", plain.lower())
        n = 1
        while key in used:
            n += 1
            key = f"{base}{n}"
        used.add(key)
        fields = {"title": "{" + _tex(p.title) + "}", "author": _tex(" and ".join(p.authors)), "year": str(p.year)}
        preprint = p.published_in in ("", "arXiv")
        if not preprint:
            fields["journal"] = _tex(p.published_in)
        if p.doi:
            fields["doi"] = p.doi
        if p.arxiv_id:
            fields |= {"eprint": p.arxiv_id, "archivePrefix": "arXiv"}
        fields["url"] = p.url
        lines = "".join(f"  {k} = {{{v}}},\n" for k, v in fields.items() if v)
        entries.append(f"@{'misc' if preprint else 'article'}{{{key},\n{lines}}}\n")
    return "\n".join(entries)
