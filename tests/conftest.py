import numpy as np
import pytest

from paper_reviewer import model

TOPICS = {
    "cvpr": "image segmentation detection camera pixels scene",
    "acl": "language translation sentence parsing dialogue corpus",
    "tmlr": "optimization gradient convergence bound kernel regression",
}


@pytest.fixture(scope="session")
def tiny_model():
    """A real model trained on 90 made-up abstracts."""
    rng, papers = np.random.default_rng(0), []
    for venue, words in TOPICS.items():
        for i in range(30):
            text = " ".join(rng.choice(words.split(), 25))
            papers.append({"venue": venue, "title": f"{venue} study {i}", "abstract": text, "url": f"http://x/{venue}{i}"})
    vec, matrix, clf = model._fit(papers, [p["venue"] for p in papers])
    return model.VenueModel(vec, clf, papers, matrix)


def make_assessment(**changes):
    score = {"score": 3, "reason": "because | of this"}
    return {
        "level": "borderline",
        "summary": "A summary.",
        **{c: score for c in ("novelty", "soundness", "evidence", "clarity", "venue_fit")},
        "strengths": ["Clear."],
        "improvements": [{"weakness": "No baseline.", "fix": "Add one.", "priority": "high"}],
    } | changes
