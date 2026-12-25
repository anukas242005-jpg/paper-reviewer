import io
import json

import pytest

from paper_reviewer import config, local, study


def test_local_call_is_cached_and_checked(tmp_path, monkeypatch):
    sent = []

    def answer(percentile):
        content = json.dumps({"items": [{"reasoning": "r", "percentile": percentile}]})
        return json.dumps({"choices": [{"message": {"content": content}}], "usage": {}}).encode()

    monkeypatch.setattr(config, "CALLS", tmp_path)
    monkeypatch.setattr(local.urllib.request, "urlopen", lambda r, timeout: sent.append(r) or io.BytesIO(answer(40)))
    job = {"title": "T", "abstract": "A", "narrow": [], "wide": []}
    for _ in range(2):
        assert study.judge(job, "none", ask=local.call)["percentile"] == 40
    assert len(sent) == 1 and sent[0].full_url.startswith("http://127.0.0.1")
    monkeypatch.setattr(local.urllib.request, "urlopen", lambda r, timeout: io.BytesIO(answer(400)))
    with pytest.raises(RuntimeError, match="percentile"):
        study.judge(job, "none", 1, local.call)
