import numpy as np

from paper_reviewer import config
from paper_reviewer.build import nearest
from paper_reviewer.corpus import Pool
from paper_reviewer.review import find_similar
from paper_reviewer.score import paired_difference, per_paper


def test_recall_counts_each_weakness_once():
    found = [0, 0, 1] + [-1] * 7
    points = [
        {"setup": s, "human": h if s == "same_reviews" else -1} for s in config.SETUPS for h in found
    ]
    recall, precision = per_paper([{"human": list("abcd"), "points": points}])
    assert recall["same_reviews"][0] == 0.5
    assert np.isclose(precision["same_reviews"][0], 0.3)
    assert recall["paper"][0] == 0


def test_paired_difference():
    mean, low, high = paired_difference(np.array([0.5, 0.7]), np.array([0.3, 0.3]))
    assert np.isclose(mean, 0.3) and low <= mean <= high


def make_pool():
    titles = ["Graph neural networks", "Graph learning", "Protein folding", "Protein design", "Graph kernels"]
    papers = {
        str(i): {"title": t, "abstract": t.lower() + " methods", "forum_url": f"u{i}"} for i, t in enumerate(titles)
    }
    emb = np.array([[1, 0], [0.9, 0.1], [0, 1], [0.1, 0.9], [0.8, 0.2]], dtype=np.float32)
    return Pool(papers, {i: ["w" * 500] for i in papers}, list(papers), emb)


def test_nearest_skips_the_same_paper():
    found = nearest(make_pool(), list(range(5)), np.array([1, 0], dtype=np.float32), "graph neural NETWORKS")
    assert [f["id"] for f in found] == ["1", "4", "3"]


def test_find_similar_by_text():
    assert {p["id"] for p in find_similar("Abstract protein methods", make_pool(), k=2)} == {"2", "3"}
