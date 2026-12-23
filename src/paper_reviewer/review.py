"""Give feedback on the user's own PDF, grounded in reviews of similar papers."""

import re

import numpy as np

from . import config
from .corpus import load_pool
from .experiment import GENERATE_SYSTEM, similar_block
from .llm import call
from .text import clean_paper

ADVICE = {
    "type": "object",
    "properties": {"weakness": {"type": "string"}, "suggestion": {"type": "string"}},
    "required": ["weakness", "suggestion"],
}


def read_pdf(path):
    import pymupdf

    with pymupdf.open(path) as doc:
        text = "\n".join(page.get_text() for page in doc)
    if len(text.strip()) < 2000:
        raise SystemExit("Could not read enough text from this PDF. Is it a scan?")
    return clean_paper(text, scrub=False)


def summary_of(paper):
    """Title and abstract, or simply the opening if there is no abstract heading."""
    m = re.search(r"\babstract\b", paper, re.I)
    start = m.start() if m and m.start() < 5000 else 0
    return paper[:300] + " " + paper[start : start + 2000]


def find_similar(paper, pool, k=config.K_SIMILAR):
    """TF-IDF search, so no embedding API key is needed."""
    from sklearn.feature_extraction.text import TfidfVectorizer

    docs = [f"{pool.papers[i]['title']} {pool.papers[i]['abstract']}" for i in pool.ids]
    vectorizer = TfidfVectorizer(stop_words="english", sublinear_tf=True, min_df=2, ngram_range=(1, 2))
    sims = (vectorizer.fit_transform(docs) @ vectorizer.transform([summary_of(paper)]).T).toarray().ravel()
    return [
        {
            "id": pool.ids[j],
            "title": pool.papers[pool.ids[j]]["title"],
            "url": pool.papers[pool.ids[j]]["forum_url"],
            "weaknesses": pool.reviews(pool.ids[j], scrub=False),
        }
        for j in np.argsort(-sims)[:k]
    ]


def review(pdf, venue, search_only):
    name, dataset = config.VENUES[venue]
    paper = read_pdf(pdf)
    similar = find_similar(paper, load_pool(dataset))
    print(f"# Feedback for {name}\n\n## Similar accepted papers\n")
    for p in similar:
        print(f"- [{p['title']}]({p['url']})")
    if search_only:
        return
    prompt = (
        f"<paper>\n{paper}\n</paper>\n\n{similar_block(similar)}"
        f"The authors plan to submit this paper to {name}. List the {config.N_POINTS} most important weaknesses "
        "that reviewers are likely to raise about the paper in <paper>, most serious first. Each item must make "
        "exactly one criticism, with one concrete suggestion to fix it before submission."
    )

    def check(items):
        if not items:
            raise ValueError("empty list")

    print("\n## Likely criticisms\n")
    for i, x in enumerate(call("review", GENERATE_SYSTEM, prompt, ADVICE, check), 1):
        print(f"{i}. **{x['weakness']}**\n   - Suggestion: {x['suggestion']}")
    print("\nThis is AI feedback. It can be wrong and does not predict acceptance.")
