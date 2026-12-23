"""Generate feedback under each setup and match it, blind, to real reviewer weaknesses."""

import json
import random
from concurrent.futures import ThreadPoolExecutor

from . import config
from .corpus import read_jsonl
from .llm import call

TEXT = {"type": "string"}
MATCH = {
    "type": "object",
    "properties": {"point": {"type": "integer"}, "human": {"type": "integer"}},
    "required": ["point", "human"],
}
GENERATE_SYSTEM = "You give authors critical feedback on a research paper before they submit it."


def similar_block(papers):
    parts = [
        f"<similar_paper title={json.dumps(p['title'], ensure_ascii=False)}>\n"
        + "\n---\n".join(p["weaknesses"])
        + "\n</similar_paper>"
        for p in papers
    ]
    return "Weaknesses that reviewers raised about similar papers:\n" + "\n".join(parts) + "\n\n"


def generation_prompt(item, setup):
    prompt = f"<paper>\n{item['paper']}\n</paper>\n\n"
    if setup.endswith("_reviews"):
        prompt += similar_block(item["retrieved"][setup.split("_")[0]])
    if not setup.startswith("paper"):
        prompt += f"The authors plan to submit this paper to {config.TARGET_VENUE}.\n"
    return prompt + (
        f"List the {config.N_POINTS} most important weaknesses that reviewers are likely to raise about the "
        "paper in <paper>. Each item must make exactly one criticism of this paper, in one or two sentences. "
        "Never combine several criticisms in one item. Do not mention any other source of reviews."
    )


def match_prompt(human, points):
    return (
        "Reviewer weaknesses:\n"
        + "\n".join(f"[{i}] {h}" for i, h in enumerate(human))
        + "\n\nCandidate points:\n"
        + "\n".join(f"[{i}] {p}" for i, p in enumerate(points))
        + "\n\nFor every candidate point, give the one reviewer weakness that makes the same specific criticism, "
        "or -1 if there is none. A shared topic is not enough: fixing one should largely fix the other. "
        "If several fit, give the closest."
    )


def _check_points(items):
    if len(items) != config.N_POINTS:
        raise ValueError(f"expected {config.N_POINTS} points, got {len(items)}")


def _check_nonempty(items):
    if not items:
        raise ValueError("empty list")


def match_checker(n_points, n_human):
    def check(items):
        if sorted(m["point"] for m in items) != list(range(n_points)):
            raise ValueError("every point must be judged exactly once")
        if not all(-1 <= m["human"] < n_human for m in items):
            raise ValueError("unknown reviewer weakness")

    return check


def run_paper(item):
    pid = item["id"]
    generated = {
        s: call(f"{pid}.gen.{s}", GENERATE_SYSTEM, generation_prompt(item, s), TEXT, _check_points)
        for s in config.SETUPS
        if s != "paper_repeat"
    }
    # The marker only changes the cache key; it goes in the system prompt as trailing whitespace.
    generated["paper_repeat"] = call(
        f"{pid}.gen.paper_repeat", GENERATE_SYSTEM + " ", generation_prompt(item, "paper"), TEXT, _check_points
    )
    reviews = "\n\n".join(f"<review>\n{w}\n</review>" for w in item["human_reviews"])
    human = call(
        f"{pid}.human",
        "You extract information faithfully.",
        reviews + "\n\nList every distinct weakness raised in these reviews, one specific criticism each. "
        "Merge points that several reviews share. Do not add any.",
        TEXT,
        _check_nonempty,
    )
    order = [(s, i) for s in config.SETUPS for i in range(config.N_POINTS)]
    random.Random(pid).shuffle(order)  # the judge cannot tell which setup wrote a point
    points = [generated[s][i] for s, i in order]
    matches = call(
        f"{pid}.match",
        "You are a strict, careful annotator.",
        match_prompt(human, points),
        MATCH,
        match_checker(len(points), len(human)),
    )
    judged = {m["point"]: m["human"] for m in matches}
    return {
        "id": pid,
        "human": human,
        "points": [{"setup": s, "text": points[i], "human": judged[i]} for i, (s, _) in enumerate(order)],
    }


def run(limit, workers, confirmed):
    items = list(read_jsonl(config.PILOT))[:limit]
    print(f"{len(items)} papers, up to {len(items) * (len(config.SETUPS) + 2)} calls to {config.MODEL}")
    if not confirmed:
        raise SystemExit("This uses your Claude account. Add --yes to start.")
    done, failed = [], 0
    with ThreadPoolExecutor(workers) as pool:
        for future in [pool.submit(run_paper, x) for x in items]:
            try:
                done.append(future.result())
            except Exception as e:  # keep the other papers; a re-run retries this one
                failed += 1
                print("FAILED", e)
    config.RESULTS.mkdir(exist_ok=True)
    config.MATCHED.write_text(json.dumps(done, ensure_ascii=False, indent=1), "utf-8")
    print(f"done {len(done)}, failed {failed}")
    if failed:
        raise SystemExit(1)
