import json

import numpy as np
import pytest

from paper_reviewer import study


def make_rows():
    return [
        {"title": f"T{i}", "abstract": f"abstract {i}", "percentile": i * 37 % 100, "weaknesses": [f"flaw {i}"]}
        for i in range(90)
    ]


def test_reference_sets_differ_in_range_but_not_similarity():
    rows, sims = make_rows(), np.linspace(0.9, 0.1, 90)
    narrow, wide = study.choose_references(rows, sims, "t20")
    for chosen in (narrow, wide):
        assert len(set(chosen)) == 6 and 20 not in chosen and all(sims[j] < study.TOO_SIMILAR for j in chosen)
    assert all(33 <= rows[j]["percentile"] < 67 for j in narrow)
    bands = [sum(low <= rows[j]["percentile"] < high for j in wide) for low, high in study.BANDS]
    assert bands == [2, 2, 2]
    assert sum(a == b for a, b in zip(narrow, wide)) == 2
    assert max(abs(sims[a] - sims[b]) for a, b in zip(narrow, wide)) < 0.05


def test_setups_differ_only_in_the_references():
    paper, refs = {"title": "Mine", "abstract": "About"}, make_rows()[:6]
    none, scores, reviews = (study.prompt(paper, r, w) for r, w in (([], False), (refs, False), (refs, True)))
    head, tail = none.split("</paper>\n\n", 1)
    assert scores.startswith(head) and scores.endswith(tail) and reviews.endswith(tail)
    assert "flaw 3" in reviews and "flaw" not in scores.replace(tail, "")
    assert "<reference" not in none


def test_holm():
    assert study.holm({"a": 0.01, "b": 0.04, "c": 0.03}) == pytest.approx({"a": 0.03, "b": 0.06, "c": 0.06})


def test_batches_resume_and_results_wait_until_complete(tmp_path, monkeypatch):
    monkeypatch.setattr(study, "JOBS", tmp_path / "jobs.json")
    monkeypatch.setattr(study, "OUTPUT", tmp_path / "out.json")
    jobs = [{"id": str(i), "ratings": [i % 4 + 1, i % 3 + 1]} for i in range(25)]
    study.JOBS.write_text(json.dumps(jobs), "utf-8")
    calls = []

    def judge(job, setup, repeat):
        calls.append((job["id"], setup, repeat))
        if job["id"] == "14" and len(calls) < 100:
            raise RuntimeError("usage limit")
        return {"percentile": int(job["id"]) * 3 + repeat}

    monkeypatch.setattr(study, "judge", judge)
    with pytest.raises(SystemExit, match="--yes"):
        study.run(25, 2, False)
    with pytest.raises(SystemExit, match="usage limit"):
        study.run(25, 2, True)
    assert len(json.loads(study.OUTPUT.read_text("utf-8"))) == 19
    with pytest.raises(SystemExit, match="Only 19 of 25"):
        study.analyse()
    calls += [None] * 100
    study.run(25, 2, True)
    monkeypatch.setattr(study.compare, "__defaults__", (200,))
    result = study.analyse()
    assert result["papers"] == 25 and result["differences"]["wide - narrow"]["difference"] == 0
    assert "p_holm" not in result["differences"]["wide - narrow"]
    assert "p_holm" in result["differences"]["wide - none"]
