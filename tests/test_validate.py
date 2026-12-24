import numpy as np
from conftest import make_assessment

from paper_reviewer import validate
from paper_reviewer.assistant import CRITERIA


def rows(scores, ratings):
    return [
        {"ratings": r, "assessment": make_assessment(**{c: {"score": s, "reason": ""} for c in CRITERIA})}
        for s, r in zip(scores, ratings)
    ]


def test_perfect_and_reversed_order():
    ratings = [[2, 2], [4, 4], [6, 6], [8, 8]]
    good = validate.summarize(rows([1, 2, 3, 4], ratings))
    assert np.isclose(good["spearman"], 1) and np.isclose(good["one_reviewer"], 1)
    assert good["levels"]["borderline"] == {"papers": 4, "mean_rating": 5.0}
    assert good["levels"]["competitive"]["mean_rating"] is None
    assert np.isclose(validate.summarize(rows([4, 3, 2, 1], ratings))["spearman"], -1)


def test_spearman_handles_ties_and_constants():
    assert np.isclose(validate.spearman([1, 1, 2], [3, 3, 9]), 1)
    assert np.isnan(validate.spearman([1, 1, 1], [1, 2, 3]))
