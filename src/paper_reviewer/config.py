"""Paths and settings shared by every step."""

import os
from pathlib import Path

ROOT = Path(os.environ.get("PAPER_REVIEWER_HOME", Path.cwd()))
RAW = ROOT / "data" / "raw"
PILOT = ROOT / "data" / "pilot.jsonl"
MODELS = ROOT / "data" / "models"
RESULTS = ROOT / "results"
CALLS = RESULTS / "calls"
MATCHED = RESULTS / "matched.json"

MODEL = "claude-sonnet-5-6"
SEED = 7
N_PAPERS = 30  # test papers
N_POINTS = 10  # weaknesses generated per setup
K_SIMILAR = 3  # similar papers retrieved per venue
MIN_REVIEWS = 3
MAX_PAPER_CHARS = 45_000
MAX_REVIEW_CHARS = 1_500

TARGET_VENUE = "ICLR"
TEST_SET = "iclr-2027"
SAME, OTHER = "iclr-2026", "neurips-2025"
VENUES = {"iclr": ("ICLR", SAME), "neurips": ("NeurIPS", OTHER)}

# "paper_repeat" is the same prompt as "paper": it measures run-to-run noise.
SETUPS = ("paper", "paper_repeat", "venue_name", "other_reviews", "same_reviews")
