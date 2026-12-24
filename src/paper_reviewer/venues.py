"""Venues the analyzer knows, with their paper lists and published acceptance rates."""

import csv
from dataclasses import dataclass
from functools import cache
from importlib import resources


@dataclass(frozen=True)
class Venue:
    key: str
    name: str
    kind: str  # "conference" or "journal"
    field: str
    editions: tuple  # dataset editions that supply its accepted papers


_ML, _NLP, _CV = "machine learning", "language", "computer vision"
CATALOG = {
    v.key: v
    for v in (
        Venue("iclr", "ICLR", "conference", _ML, ("iclr-2026",)),
        Venue("neurips", "NeurIPS", "conference", _ML, ("neurips-2025",)),
        Venue("icml", "ICML", "conference", _ML, ("icml-2026",)),
        Venue("aistats", "AISTATS", "conference", "statistics and learning", ("aistats-2026", "aistats-2025")),
        Venue("uai", "UAI", "conference", "uncertainty and probabilistic AI", ("uai-2025",)),
        Venue("aaai", "AAAI", "conference", "general AI", ("aaai-2026",)),
        Venue("ijcai", "IJCAI", "conference", "general AI", ("ijcai-2025",)),
        Venue("acl", "ACL", "conference", _NLP, ("acl-2026",)),
        Venue("emnlp", "EMNLP", "conference", _NLP, ("emnlp-2025",)),
        Venue("colm", "COLM", "conference", "language models", ("colm-2026", "colm-2025")),
        Venue("cvpr", "CVPR", "conference", _CV, ("cvpr-2026",)),
        Venue("iccv", "ICCV", "conference", _CV, ("iccv-2025",)),
        Venue("midl", "MIDL", "conference", "medical imaging", ("midl-2026", "midl-2025")),
        Venue("corl", "CoRL", "conference", "robot learning", ("corl-2025",)),
        Venue("icassp", "ICASSP", "conference", "speech and signal processing", ("icassp-2026",)),
        Venue("interspeech", "Interspeech", "conference", "speech", ("interspeech-2025",)),
        Venue("kdd", "KDD", "conference", "data mining", ("kdd-2026",)),
        Venue("sigir", "SIGIR", "conference", "information retrieval", ("sigir-2026", "sigir-2025")),
        Venue("www", "The Web Conference", "conference", "web", ("www-2026",)),
        Venue("chi", "CHI", "conference", "human-computer interaction", ("chi-2026",)),
        Venue("tmlr", "TMLR", "journal", _ML, ("tmlr",)),
        Venue("jmlr", "JMLR", "journal", _ML, ("jmlr-2026", "jmlr-2025")),
        Venue("jair", "JAIR", "journal", "general AI", ("jair-2026", "jair-2025")),
        Venue("tacl", "TACL", "journal", _NLP, ("tacl-2026", "tacl-2025")),
    )
}


@dataclass(frozen=True)
class Rate:
    year: int
    submitted: int
    accepted: int
    source: str

    @property
    def value(self):
        return self.accepted / self.submitted


@cache
def acceptance_rates():
    """Venue key -> rates, newest first. Venues without a sourced figure are absent."""
    rates = {}
    text = resources.files("paper_reviewer").joinpath("resources/acceptance_rates.csv").read_text("utf-8")
    for row in csv.DictReader(text.splitlines()):
        rate = Rate(int(row["year"]), int(row["submitted"]), int(row["accepted"]), row["source"])
        rates.setdefault(row["venue"], []).append(rate)
    return {k: sorted(v, key=lambda r: -r.year) for k, v in rates.items()}
