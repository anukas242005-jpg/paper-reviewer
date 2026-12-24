"""Choose the test papers and retrieve similar papers' reviews. No model calls."""

import json
import random

import numpy as np

from . import config
from .corpus import load_embeddings, load_pool, read_jsonl
from .text import clean_paper


def nearest(pool, candidates, query, title):
    """The K most similar papers, skipping an earlier version of the same paper."""
    emb = pool.emb[candidates]
    sims = emb @ query / (np.linalg.norm(emb, axis=1) * np.linalg.norm(query))
    found = []
    for j in np.argsort(-sims):
        pid = pool.ids[candidates[j]]
        other = pool.papers[pid]["title"]
        if other.lower().strip() == title.lower().strip():
            continue
        found.append(
            {"id": pid, "title": other, "sim": round(float(sims[j]), 4), "weaknesses": pool.reviews(pid)}
        )
        if len(found) == config.K_SIMILAR:
            break
    return found


def test_candidates():
    """ICLR 2027 papers with text and enough reviews: (sorted ids, texts, submissions, reviews)."""
    import pandas as pd

    subs = pd.read_parquet(config.RAW / "iclr2027_submissions.parquet").set_index("id")
    reviews = pd.read_parquet(config.RAW / "iclr2027_reviews.parquet")
    reviews = reviews[reviews.critical_weaknesses.fillna("").str.len() > 100]
    counts = reviews.groupby("forum_id").size()
    rows = read_jsonl(config.RAW / "iclr-2027.text.part.jsonl", allow_partial=True)
    texts = {r["id"]: r["text"] for r in rows if r["usable"]}
    position = set(load_embeddings(config.TEST_SET)[0])
    eligible = sorted(
        p
        for p in texts
        if counts.get(p, 0) >= config.MIN_REVIEWS
        and p in position
        and p in subs.index
        and "Desk" not in str(subs.loc[p, "status"])
    )
    print(f"eligible test papers: {len(eligible)} of {len(texts)}")
    return eligible, texts, subs, reviews


def build():
    rng = random.Random(config.SEED)
    eligible, texts, subs, reviews = test_candidates()
    ids, emb = load_embeddings(config.TEST_SET)
    position = {p: i for i, p in enumerate(ids)}
    if len(eligible) < config.N_PAPERS:
        raise SystemExit("not enough eligible test papers")
    chosen = rng.sample(eligible, config.N_PAPERS)

    pools = {"same": load_pool(config.SAME), "other": load_pool(config.OTHER)}
    size = min(len(p.ids) for p in pools.values())  # equal pools, so neither gets closer matches
    candidates = {k: sorted(rng.sample(range(len(p.ids)), size)) for k, p in pools.items()}
    items = []
    for pid in chosen:
        title = subs.loc[pid, "title"]
        query = np.array(emb[position[pid]], dtype=np.float32)
        items.append(
            {
                "id": pid,
                "title": title,
                "paper": clean_paper(texts[pid]),
                "retrieved": {k: nearest(p, candidates[k], query, title) for k, p in pools.items()},
                "human_reviews": reviews[reviews.forum_id == pid].critical_weaknesses.tolist(),
            }
        )
    with open(config.PILOT, "w", encoding="utf-8") as f:
        f.writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in items)
    for k in pools:
        sims = [g["sim"] for x in items for g in x["retrieved"][k]]
        chars = [sum(len(w) for g in x["retrieved"][k] for w in g["weaknesses"]) for x in items]
        print(f"{k:5} venue: similarity {np.mean(sims):.3f}, review characters {np.mean(chars):.0f}")
    print(f"wrote {len(items)} papers to {config.PILOT}")
