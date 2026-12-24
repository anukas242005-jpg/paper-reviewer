"""Two small text models: which venue a paper fits, and how competitive its abstract looks.

Both read only the title and abstract, because that is what is public for every venue.
"""

import json
import random
import re
from dataclasses import dataclass
from pathlib import Path

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression, SGDClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split

from . import config
from .corpus import read_jsonl
from .venues import CATALOG

MODEL_FILE = "venue_model.joblib"
METRICS = Path(__file__).with_name("resources") / "metrics.json"
MAX_PER_VENUE = 3000  # keeps the largest venues from dominating
MIN_ABSTRACT = 200
VOCABULARY_SAMPLE = 8000
ALPHA = 1e-5  # chosen on a validation split of the training papers
# Chosen before looking at the result: below this the estimate is not worth showing.
MIN_USEFUL_AUC = 0.65

_NAMES = re.compile(r"\b(" + "|".join(re.escape(v.name) for v in CATALOG.values()) + r"|nips)\b", re.I)


def normalize(title, abstract):
    """Lower-case words only, so formatting differences between sources give nothing away."""
    text = re.sub(r"https?://\S+", " ", f"{title}. {abstract}")
    text = re.sub(r"\\[a-zA-Z]+|\bet al\b", " ", text)
    text = _NAMES.sub(" ", text)
    return re.sub(r"[^a-z]+", " ", text.lower()).strip()


def accepted_papers(venue):
    seen = set()
    for edition in venue.editions:
        for p in read_jsonl(config.RAW / f"{edition}.papers.jsonl"):
            key = (p["title"] or "").lower().strip()
            if p["accepted"] and p.get("track_type") == "main" and len(p.get("abstract") or "") >= MIN_ABSTRACT:
                if key not in seen:
                    seen.add(key)
                    yield {
                        "venue": venue.key,
                        "title": p["title"],
                        "abstract": p["abstract"],
                        "url": p.get("forum_url") or p.get("pdf_url") or "",
                    }


def fit_vectorizer(texts):
    """Learn the vocabulary from a sample: word pairs of every paper would need gigabytes of memory."""
    options = {"stop_words": "english", "sublinear_tf": True, "ngram_range": (1, 2), "dtype": np.float32}
    sample = random.Random(config.SEED).sample(texts, min(VOCABULARY_SAMPLE, len(texts)))
    learned = TfidfVectorizer(min_df=3, max_df=0.5, max_features=60_000, **options).fit(sample)
    vec = TfidfVectorizer(vocabulary=sorted(learned.vocabulary_), **options)
    return vec, vec.fit_transform(texts)


@dataclass
class VenueModel:
    vectorizer: TfidfVectorizer
    classifier: SGDClassifier
    papers: list
    matrix: object  # one TF-IDF row per paper

    def rank(self, title, abstract):
        """[(venue key, share)] from best fit to worst. Shares sum to 1; they are not acceptance odds."""
        p = self.classifier.predict_proba(self.vectorizer.transform([normalize(title, abstract)]))[0]
        return sorted(zip(self.classifier.classes_, map(float, p)), key=lambda x: -x[1])

    def explain(self, title, abstract, venue, n=6):
        """Terms in this paper that count most towards the venue."""
        row = self.vectorizer.transform([normalize(title, abstract)])
        weight = row.multiply(self.classifier.coef_[list(self.classifier.classes_).index(venue)]).tocsr()
        names, order = self.vectorizer.get_feature_names_out(), np.argsort(-weight.data)
        return [names[weight.indices[j]] for j in order[:n] if weight.data[j] > 0]

    def similar(self, title, abstract, venue=None, k=5):
        query = self.vectorizer.transform([normalize(title, abstract)])
        sims = (self.matrix @ query.T).toarray().ravel()
        found = []
        for j in np.argsort(-sims):
            p = self.papers[j]
            if sims[j] <= 0 or len(found) == k:
                break
            if (venue is None or p["venue"] == venue) and p["title"].lower().strip() != title.lower().strip():
                found.append({**p, "similarity": float(sims[j])})
        return found

    def typical_terms(self, venue, n=12):
        """Terms that set the venue's accepted papers apart from the other venues'."""
        rows = np.array([p["venue"] == venue for p in self.papers])
        if not rows.any():
            return []
        inside = np.asarray((self.matrix[rows] > 0).mean(axis=0)).ravel()
        outside = np.asarray((self.matrix[~rows] > 0).mean(axis=0)).ravel()
        score = inside * np.log((inside + 1e-3) / (outside + 1e-3))
        names, chosen = self.vectorizer.get_feature_names_out(), []
        for j in np.argsort(-score):
            words = set(names[j].split())
            if not any(words & set(c.split()) for c in chosen):
                chosen.append(names[j])
            if len(chosen) == n:
                break
        return chosen


def venue_classifier(alpha=ALPHA):
    # One logistic model per venue; trains in seconds where a joint one takes many minutes.
    return SGDClassifier(loss="log_loss", alpha=alpha, class_weight="balanced", random_state=config.SEED, n_jobs=4)


def _fit(papers, keys):
    vec, x = fit_vectorizer([normalize(p["title"], p["abstract"]) for p in papers])
    return vec, x, venue_classifier().fit(x, keys)


def evaluate_venues(papers, keys):
    train, test, y_train, y_test = train_test_split(
        papers, keys, test_size=0.2, stratify=keys, random_state=config.SEED
    )
    vec, _, clf = _fit(train, y_train)
    p = clf.predict_proba(vec.transform(normalize(x["title"], x["abstract"]) for x in test))
    order, y_test = clf.classes_[np.argsort(-p, axis=1)], np.array(y_test)
    hit = order == y_test[:, None]
    return {
        "test_papers": len(test),
        "venues": len(clf.classes_),
        "top1": float(hit[:, 0].mean()),
        "top3": float(hit[:, :3].any(axis=1).mean()),
        "top5": float(hit[:, :5].any(axis=1).mean()),
        "largest_venue_share": float(max(np.mean(y_test == k) for k in clf.classes_)),
        "top3_by_venue": {k: float(hit[y_test == k, :3].any(axis=1).mean()) for k in clf.classes_},
    }


def evaluate_acceptance():
    """Train on ICLR 2025 decisions, test on ICLR 2026: the way it would really be used."""
    sets = []
    for edition in ("iclr-2025", "iclr-2026"):
        rows = (p for p in read_jsonl(config.RAW / f"{edition}.papers.jsonl") if p["decision"] != "desk_reject")
        texts, accepted = zip(*((normalize(p["title"], p["abstract"]), p["accepted"]) for p in rows))
        sets.append((list(texts), np.array(accepted)))
    (train, y_train), (test, y_test) = sets
    vec, x = fit_vectorizer(train)
    clf = LogisticRegression(C=0.3, max_iter=300).fit(x, y_train)
    s = clf.decision_function(vec.transform(test))
    draws = np.random.default_rng(0).integers(0, len(s), (200, len(s)))
    low, high = np.percentile([roc_auc_score(y_test[d], s[d]) for d in draws], [2.5, 97.5])
    top, bottom = s >= np.quantile(s, 0.8), s <= np.quantile(s, 0.2)
    return {
        "train_papers": len(train),
        "test_papers": len(test),
        "auc": float(roc_auc_score(y_test, s)),
        "auc_low": float(low),
        "auc_high": float(high),
        "accepted_overall": float(y_test.mean()),
        "accepted_top_fifth": float(y_test[top].mean()),
        "accepted_bottom_fifth": float(y_test[bottom].mean()),
    }


def training_papers():
    rng = np.random.default_rng(config.SEED)
    papers = []
    for venue in CATALOG.values():
        own = list(accepted_papers(venue))
        if len(own) > MAX_PER_VENUE:
            own = [own[i] for i in sorted(rng.choice(len(own), MAX_PER_VENUE, replace=False))]
        papers += own
    return papers, [p["venue"] for p in papers]


def evaluate():
    """Measure both models on unseen papers and update the results shipped with the project."""
    metrics = {"venue_match": evaluate_venues(*training_papers()), "acceptance": evaluate_acceptance()}
    METRICS.write_text(json.dumps(metrics, indent=2) + "\n", "utf-8", newline="\n")
    return metrics


def train():
    papers, keys = training_papers()
    vec, matrix, clf = _fit(papers, keys)
    config.MODELS.mkdir(parents=True, exist_ok=True)
    joblib.dump(VenueModel(vec, clf, papers, matrix), config.MODELS / MODEL_FILE, compress=3)
    return len(papers)


def load():
    path = config.MODELS / MODEL_FILE
    if not path.exists():
        raise FileNotFoundError("No trained model. Run: paper-reviewer fetch, then paper-reviewer train")
    return joblib.load(path)
