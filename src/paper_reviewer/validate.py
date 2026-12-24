"""Compare the assistant's competitiveness scores with real reviewer ratings (ICLR 2027).

Main measure, fixed before the first run: Spearman correlation between the mean of the
five criterion scores and the mean reviewer rating. For scale, the same correlation is
computed for one randomly chosen reviewer against the mean of the others.
"""

import json
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from . import config
from .assistant import CRITERIA, LEVELS, assess, similar_reviews
from .corpus import read_jsonl
from .venues import CATALOG

OUTPUT = config.RESULTS / "validation.json"


def spearman(a, b):
    from scipy.stats import rankdata

    a, b = rankdata(a), rankdata(b)
    return float(np.corrcoef(a, b)[0, 1]) if np.ptp(a) and np.ptp(b) else float("nan")


def interval(a, b, rounds=5000):
    """95% bootstrap interval over papers."""
    a, b = np.asarray(a), np.asarray(b)
    draws = np.random.default_rng(0).integers(0, len(a), (rounds, len(a)))
    return [float(x) for x in np.nanpercentile([spearman(a[d], b[d]) for d in draws], [2.5, 97.5])]


def one_reviewer_agreement(ratings, rounds=2000):
    """Average correlation of one random reviewer with the mean of that paper's others."""
    rng, found = np.random.default_rng(0), []
    for _ in range(rounds):
        picks = [int(rng.integers(len(r))) for r in ratings]
        others = [np.mean(r[:i] + r[i + 1 :]) for r, i in zip(ratings, picks)]
        found.append(spearman([r[i] for r, i in zip(ratings, picks)], others))
    return float(np.nanmean(found))


def summarize(rows):
    human = [float(np.mean(r["ratings"])) for r in rows]
    ours = [float(np.mean([r["assessment"][c]["score"] for c in CRITERIA])) for r in rows]
    by_level = {
        level: [h for h, r in zip(human, rows) if r["assessment"]["level"] == level] for level in LEVELS
    }
    return {
        "papers": len(rows),
        "spearman": spearman(ours, human),
        "interval": interval(ours, human),
        "one_reviewer": one_reviewer_agreement([r["ratings"] for r in rows]),
        "by_criterion": {c: spearman([r["assessment"][c]["score"] for r in rows], human) for c in CRITERIA},
        "levels": {k: {"papers": len(v), "mean_rating": float(np.mean(v)) if v else None} for k, v in by_level.items()},
        "mean_score": float(np.mean(ours)),
        "distinct_scores": len(set(ours)),
    }


def validate(workers, confirmed):
    import pandas as pd

    from . import model

    items = list(read_jsonl(config.PILOT))
    print(f"{len(items)} papers, up to {len(items)} calls to {config.MODEL}")
    if not confirmed:
        raise SystemExit("This uses your Claude account. Add --yes to start.")
    reviews = pd.read_parquet(config.RAW / "iclr2027_reviews.parquet", columns=["forum_id", "rating"]).dropna()
    abstracts = pd.read_parquet(config.RAW / "iclr2027_submissions.parquet", columns=["id", "abstract"])
    abstracts = abstracts.set_index("id").abstract
    trained, venue = model.load(), CATALOG["iclr"]
    evidence = [similar_reviews(trained, x["title"], abstracts[x["id"]], "iclr")[0] for x in items]

    def one(pair):
        item, similar = pair
        try:
            result = assess(item["paper"], venue, similar)
        except RuntimeError as e:
            print("FAILED", item["id"], e)
            return None
        ratings = [int(x) for x in reviews[reviews.forum_id == item["id"]].rating]
        return {"id": item["id"], "title": item["title"], "ratings": ratings, "assessment": result}

    with ThreadPoolExecutor(workers) as pool:
        rows = [r for r in pool.map(one, zip(items, evidence)) if r and len(r["ratings"]) >= 2]
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(json.dumps(rows, ensure_ascii=False, indent=1), "utf-8")
    return summarize(rows)
