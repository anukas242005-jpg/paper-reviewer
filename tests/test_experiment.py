import json
import types

import pytest

from paper_reviewer import config, experiment, llm

ITEM = {
    "id": "p1",
    "paper": "PAPER",
    "human_reviews": ["r"],
    "retrieved": {k: [{"title": f"{k} title", "weaknesses": [f"{k} text"]}] for k in ("same", "other")},
}


def test_prompts_differ_only_where_intended():
    prompts = {s: experiment.generation_prompt(ITEM, s) for s in config.SETUPS}
    assert prompts["paper"] == prompts["paper_repeat"]
    assert config.TARGET_VENUE not in prompts["paper"]
    assert config.TARGET_VENUE in prompts["venue_name"]
    assert prompts["same_reviews"].replace("same ", "other ") == prompts["other_reviews"]


def test_match_checker():
    check = experiment.match_checker(2, 1)
    check([{"point": 1, "human": -1}, {"point": 0, "human": 0}])
    for bad in ([{"point": 0, "human": 0}], [{"point": 0, "human": 1}, {"point": 1, "human": 0}]):
        with pytest.raises(ValueError):
            check(bad)


def test_run_paper_maps_shuffled_points_back(monkeypatch):
    def fake_call(label, system, prompt, schema, check):
        kind = label.split(".", 1)[1]
        if kind.startswith("gen."):
            items = [f"{kind[4:]}#{i}" for i in range(config.N_POINTS)]
        elif kind == "human":
            items = ["w0", "w1"]
        else:
            listed = prompt.split("Candidate points:\n")[1].split("\n\n")[0].splitlines()
            items = [{"point": i, "human": 1 if "same_reviews#3" in x else -1} for i, x in enumerate(listed)]
            items.reverse()  # the judge may answer in any order
        check(items)
        return items

    monkeypatch.setattr(experiment, "call", fake_call)
    points = experiment.run_paper(ITEM)["points"]
    assert all(p["text"].startswith(p["setup"] + "#") for p in points)
    assert [p["text"] for p in points if p["human"] == 1] == ["same_reviews#3"]


def test_call_is_cached_and_retries_bad_output(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "CALLS", tmp_path)
    monkeypatch.setattr(llm.shutil, "which", lambda _: "claude")
    good = json.dumps({"structured_output": {"items": ["a"]}, "total_cost_usd": 0, "modelUsage": {}})
    replies = ["not json", good, good]
    monkeypatch.setattr(
        llm.subprocess, "run", lambda *a, **k: types.SimpleNamespace(stdout=replies.pop(0), stderr="")
    )
    ask = lambda prompt: llm.call("x", "s", prompt, {"type": "string"}, lambda items: None)  # noqa: E731
    assert ask("one") == ["a"] and len(replies) == 1
    assert ask("one") == ["a"] and len(replies) == 1  # from cache
    ask("two")  # a changed prompt is not served from cache
    assert not replies


def test_run_needs_confirmation(monkeypatch, tmp_path):
    pilot = tmp_path / "pilot.jsonl"
    pilot.write_text(json.dumps(ITEM), "utf-8")
    monkeypatch.setattr(config, "PILOT", pilot)
    monkeypatch.setattr(experiment, "run_paper", lambda _: pytest.fail("called a model"))
    with pytest.raises(SystemExit):
        experiment.run(1, 1, confirmed=False)
