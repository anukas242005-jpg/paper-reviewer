"""Export the venue model and venue facts for the website in site/, which runs entirely in the browser."""

import json

import numpy as np

from . import config, model
from .venues import CATALOG, acceptance_rates

OUT = config.ROOT / "site" / "data"
CASES = config.ROOT / "tests" / "site_cases.json"


def quantize(coef):
    """One signed byte per weight, with one scale per venue."""
    scale = np.abs(coef).max(axis=1) / 127
    return np.round(coef / scale[:, None]).astype(np.int8), scale


def export(cases=()):
    """Write the data files. `cases` are (title, abstract) pairs saved with the Python model's own answers."""
    trained = model.load()
    vec, clf = trained.vectorizer, trained.classifier
    terms = [str(t) for t in vec.get_feature_names_out()]
    weights, scale = quantize(clf.coef_)
    rates = acceptance_rates()
    metrics = json.loads(model.METRICS.read_text("utf-8"))["venue_match"]
    facts = {
        "classes": [str(c) for c in clf.classes_],
        "scale": scale.tolist(),
        "intercept": clf.intercept_.tolist(),
        "stopWords": sorted(vec.get_stop_words()),
        "names": [v.name for v in CATALOG.values()] + ["nips"],
        "top3": metrics["top3"],
        "venues": {
            k: {
                "name": v.name,
                "kind": v.kind,
                "field": v.field,
                "terms": trained.typical_terms(k),
                "rates": [
                    {"year": r.year, "submitted": r.submitted, "accepted": r.accepted, "source": r.source}
                    for r in rates.get(k, [])
                ],
            }
            for k, v in CATALOG.items()
        },
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "venues.json").write_text(json.dumps(facts, ensure_ascii=False), "utf-8")
    (OUT / "terms.txt").write_text("\n".join(terms), "utf-8", newline="\n")
    (OUT / "weights.bin").write_bytes(vec.idf_.astype("<f4").tobytes() + weights.tobytes())
    if cases:
        answers = [{"title": t, "abstract": a, "ranking": trained.rank(t, a)[:5]} for t, a in cases]
        CASES.write_text(json.dumps(answers, ensure_ascii=False, indent=1), "utf-8", newline="\n")
