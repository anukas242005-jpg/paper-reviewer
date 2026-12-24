"""Compare competitiveness scores with real reviewer ratings (ICLR 2027).

Main measure, fixed before running: Spearman correlation with the mean reviewer rating.
Two methods are compared on the same papers: the mean of the five direct scores, and the
percentile from placing the paper among rated papers. Rule, also fixed beforehand: the app
switches to placement only if its correlation is higher and its own interval excludes zero.

For scale, the same correlation is computed for one randomly chosen reviewer against the
mean of the others.
"""

import json
import random
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from . import config
from .anchors import place
from .assistant import CRITERIA, LEVELS, assess, similar_reviews
from .corpus import read_jsonl
from .venues import CATALOG

OUTPUT = config.RESULTS / "validation_60.json"
JOBS = config.RESULTS / "validation_jobs.json"  # delete after changing how papers or references are chosen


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


def compare_methods(rows):
    """Direct scores against placement among rated papers, on the same papers."""
    human = np.array([np.mean(r["ratings"]) for r in rows])
    direct = np.array([np.mean([r["assessment"][c]["score"] for c in CRITERIA]) for r in rows])
    placed = np.array([r["placement"]["percentile"] for r in rows])
    draws = np.random.default_rng(0).integers(0, len(rows), (5000, len(rows)))
    gaps = [spearman(placed[d], human[d]) - spearman(direct[d], human[d]) for d in draws]
    return {
        "papers": len(rows),
        "direct": {"spearman": spearman(direct, human), "interval": interval(direct, human)},
        "placement": {"spearman": spearman(placed, human), "interval": interval(placed, human)},
        "difference": spearman(placed, human) - spearman(direct, human),
        "difference_interval": [float(x) for x in np.nanpercentile(gaps, [2.5, 97.5])],
        "one_reviewer": one_reviewer_agreement([r["ratings"] for r in rows]),
        "placement_range": [int(placed.min()), int(np.median(placed)), int(placed.max())],
    }


def prepare(count):
    """Choose papers and references. Needs over 1 GB of memory, so it runs in its own process."""
    from . import anchors, model
    from .build import test_candidates
    from .text import clean_paper

    eligible, texts, subs, reviews = test_candidates()
    seen = {x["id"] for x in read_jsonl(config.PILOT)}
    chosen = random.Random(config.SEED + 1).sample([p for p in eligible if p not in seen], count)
    trained = model.load()
    rated = anchors.load(trained)
    jobs = []
    for pid in chosen:
        title, abstract = subs.loc[pid, "title"], subs.loc[pid, "abstract"]
        ratings = [int(x) for x in reviews[reviews.forum_id == pid].rating.dropna()]
        evidence = similar_reviews(trained, title, abstract, "iclr")[0]
        jobs.append((pid, title, clean_paper(texts[pid]), ratings, evidence, rated.choose(title, abstract)))
    JOBS.parent.mkdir(exist_ok=True)
    JOBS.write_text(json.dumps(jobs, ensure_ascii=False), "utf-8")


def validate(count, workers, confirmed):
    """Assess `count` papers that were not in the pilot, with both methods."""
    print(f"{count} new papers, up to {2 * count} calls to {config.MODEL}", flush=True)
    if not confirmed:
        raise SystemExit("This uses your Claude account. Add --yes to start.")
    jobs = json.loads(JOBS.read_text("utf-8")) if JOBS.exists() else []
    if len(jobs) != count:
        step = f"from paper_reviewer.validate import prepare; prepare({count})"
        subprocess.run([sys.executable, "-c", step], check=True)
        jobs = json.loads(JOBS.read_text("utf-8"))
    venue = CATALOG["iclr"]

    def one(job):
        pid, title, text, ratings, evidence, references = job
        try:
            placement, assessment = place(text, references), assess(text, venue, evidence)
        except RuntimeError as e:
            print("FAILED", pid, e)
            return None
        return {"id": pid, "title": title, "ratings": ratings, "assessment": assessment, "placement": placement}

    with ThreadPoolExecutor(workers) as pool:
        rows = [r for r in pool.map(one, jobs) if r and len(r["ratings"]) >= 2]
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(json.dumps(rows, ensure_ascii=False, indent=1), "utf-8")
    return {"methods": compare_methods(rows), "direct_details": summarize(rows)}
