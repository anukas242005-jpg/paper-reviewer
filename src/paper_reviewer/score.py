"""Compare setups on recall and precision, paired by paper."""

import json

import numpy as np

from . import config

COMPARISONS = (
    ("same_reviews", "other_reviews"),
    ("same_reviews", "venue_name"),
    ("venue_name", "paper"),
    ("paper_repeat", "paper"),
)


def per_paper(data):
    """Recall: share of reviewer weaknesses found. Precision: share of points matching one."""
    recall, precision = {}, {}
    for s in config.SETUPS:
        hits = [[p["human"] for p in d["points"] if p["setup"] == s] for d in data]
        recall[s] = np.array([len({h for h in hs if h >= 0}) / len(d["human"]) for hs, d in zip(hits, data)])
        precision[s] = np.array([np.mean([h >= 0 for h in hs]) for hs in hits])
    return recall, precision


def paired_difference(a, b, rounds=10_000, seed=0):
    """Mean difference with a 95% bootstrap interval over papers."""
    d = a - b
    draws = np.random.default_rng(seed).integers(0, len(d), (rounds, len(d)))
    low, high = np.percentile(d[draws].mean(axis=1), [2.5, 97.5])
    return float(d.mean()), float(low), float(high)


def score():
    data = json.loads(config.MATCHED.read_text("utf-8"))
    recall, precision = per_paper(data)
    print(f"{len(data)} papers\n\n{'setup':15}{'recall':>8}{'precision':>11}")
    for s in config.SETUPS:
        print(f"{s:15}{recall[s].mean():8.3f}{precision[s].mean():11.3f}")
    for name, metric in (("recall", recall), ("precision", precision)):
        print(f"\ndifference in {name} [95% interval]")
        for a, b in COMPARISONS:
            mean, low, high = paired_difference(metric[a], metric[b])
            print(f"  {a} - {b}: {mean:+.3f} [{low:+.3f}, {high:+.3f}]")
    if len(data) < 20:
        print("\nToo few papers to draw any conclusion.")
