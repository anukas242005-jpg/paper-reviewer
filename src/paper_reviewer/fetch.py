"""Download pinned versions of the public paper lists (0.25 GB) and reviews (1.9 GB)."""

import shutil
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from . import config
from .venues import CATALOG

_HUB = "https://huggingface.co/datasets"
_CORPUS = (
    f"{_HUB}/latkes/ai-research-index-iclr-openreview/resolve/a0edfce088df956a224135959bddd23100c78157"
)
_ICLR27 = f"{_HUB}/nielsr/iclr-2027-reviews/resolve/9327bcfeb5c759588e93a604557e80a186d9e612"
_EMB = f"{_CORPUS}/embeddings/text-embedding-3-small"
# Papers are ordered by random id, so the start of the text file is a random sample.
_TEXT_BYTES = 12_000_000


REVIEW_FILES = {
    "iclr2027_reviews.parquet": f"{_ICLR27}/data/reviews.parquet",
    "iclr2027_submissions.parquet": f"{_ICLR27}/data/submissions.parquet",
    "iclr-2027.text.part.jsonl": f"{_CORPUS}/extracted_text/iclr-2027/iclr-2027.jsonl",
}
for _v in (config.TEST_SET, config.SAME, config.OTHER):
    REVIEW_FILES[f"{_v}.emb.npy"] = f"{_EMB}/{_v}_abstract.npy"
    REVIEW_FILES[f"{_v}.ids.json"] = f"{_EMB}/{_v}_ids.json"
for _v in (config.SAME, config.OTHER):
    REVIEW_FILES[f"{_v}.reviews.jsonl"] = f"{_CORPUS}/reviews/{_v}/reviews.jsonl"

# iclr-2025 is only used to train the acceptance model.
PAPER_FILES = {
    f"{e}.papers.jsonl": f"{_CORPUS}/papers/{e}/papers.jsonl"
    for e in [e for v in CATALOG.values() for e in v.editions] + ["iclr-2025"]
}
FILES = PAPER_FILES | REVIEW_FILES


def download(name):
    target = config.RAW / name
    if target.exists():
        return f"have  {name}"
    request = urllib.request.Request(FILES[name])
    if name.endswith(".part.jsonl"):
        request.add_header("Range", f"bytes=0-{_TEXT_BYTES}")
    partial = target.with_name(name + ".download")
    with urllib.request.urlopen(request, timeout=60) as response, open(partial, "wb") as out:
        shutil.copyfileobj(response, out, 1 << 20)
        expected = response.headers.get("Content-Length")
    if expected and partial.stat().st_size != int(expected):
        raise OSError(f"{name}: incomplete download, run fetch again")
    partial.replace(target)
    return f"saved {name}"


def fetch(reviews=False):
    config.RAW.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        for line in pool.map(download, FILES if reviews else PAPER_FILES):
            print(line)
