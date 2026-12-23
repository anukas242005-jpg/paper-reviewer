"""Load accepted papers and their reviewer-written weaknesses for one venue."""

import json
from dataclasses import dataclass

import numpy as np

from . import config
from .text import scrub_venue, weakness_part


def read_jsonl(path, allow_partial=False):
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                if not allow_partial:
                    raise


def load_embeddings(name):
    """Return (paper ids, embeddings), checked to line up one to one."""
    emb = np.load(config.RAW / f"{name}.emb.npy", mmap_mode="r")
    ids = json.loads((config.RAW / f"{name}.ids.json").read_text("utf-8"))
    if isinstance(ids, dict):
        lists = [x for x in ids.values() if isinstance(x, list) and len(x) == len(emb)]
        if len(lists) != 1:
            raise ValueError(f"{name}: cannot identify the id list")
        ids = lists[0]
    if len(ids) != len(emb) or len(set(ids)) != len(ids):
        raise ValueError(f"{name}: ids do not match embeddings")
    return ids, emb


@dataclass
class Pool:
    papers: dict  # id -> metadata
    weaknesses: dict  # id -> list of review texts
    ids: list  # papers with enough reviews, in embedding order
    emb: np.ndarray

    def reviews(self, paper_id, scrub=True):
        """Up to MIN_REVIEWS weaknesses sections, preferring substantial ones."""
        chosen = sorted(self.weaknesses[paper_id], key=lambda w: (len(w) < 400, w))
        clean = scrub_venue if scrub else str
        return [clean(w)[: config.MAX_REVIEW_CHARS] for w in chosen[: config.MIN_REVIEWS]]


def _weakness_text(record):
    raw = record["text"]
    if isinstance(raw, str):
        raw = json.loads(raw) if raw.startswith("{") else {}
    own, combined = raw.get("weaknesses"), raw.get("strengths_and_weaknesses")
    if isinstance(own, str) and own:
        return own
    return weakness_part(combined) if isinstance(combined, str) else ""


def load_pool(name):
    """Accepted main-track papers only: NeurIPS publishes few rejected ones."""
    papers = {
        p["id"]: p
        for p in read_jsonl(config.RAW / f"{name}.papers.jsonl")
        if p["accepted"] and p.get("track_type") == "main"
    }
    # Parsing takes about a minute. Delete this cache after changing the parsing code.
    cache = config.ROOT / "data" / f"cache.{name}.weaknesses.json"
    if cache.exists():
        weak = json.loads(cache.read_text("utf-8"))
    else:
        weak = {}
        for r in read_jsonl(config.RAW / f"{name}.reviews.jsonl"):
            if r["paper_id"] in papers and r["kind"] in ("review", "official_review"):
                text = _weakness_text(r)
                if len(text) > 100:
                    weak.setdefault(r["paper_id"], []).append(text)
        cache.write_text(json.dumps(weak, ensure_ascii=False), "utf-8")
    ids, emb = load_embeddings(name)
    keep = [i for i, p in enumerate(ids) if len(weak.get(p, [])) >= config.MIN_REVIEWS]
    return Pool(papers, weak, [ids[i] for i in keep], np.asarray(emb[keep], dtype=np.float32))
