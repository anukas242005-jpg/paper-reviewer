"""The same structured calls as llm.py, answered by a local llama.cpp server. Nothing leaves the computer."""

import hashlib
import json
import urllib.request

from . import config
from .llm import list_schema

URL = "http://127.0.0.1:8091/v1/chat/completions"
MODEL = "Qwen3-4B-Q4_K_M"  # Qwen/Qwen3-4B-GGUF at bc640142c66e
SETTINGS = {
    "temperature": 0,
    "seed": config.SEED,
    "max_tokens": 700,
    "chat_template_kwargs": {"enable_thinking": False},
}


def call(label, system, prompt, item_schema, check, repeat=0):
    """Return a list of items, cached by the full request."""
    schema = list_schema(item_schema)
    request = {
        "model": MODEL,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
        "response_format": {"type": "json_schema", "json_schema": {"name": "answer", "strict": True, "schema": schema}},
        **SETTINGS,
        "seed": config.SEED + repeat,
    }
    digest = hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()[:12]
    path = config.CALLS / f"local-{label}.{digest}.json"
    if path.exists():
        return json.loads(path.read_text("utf-8"))["items"]
    body = urllib.request.Request(URL, json.dumps(request).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(body, timeout=600) as response:
            out = json.loads(response.read())
        items = json.loads(out["choices"][0]["message"]["content"])["items"]
        check(items)
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise RuntimeError(f"{label}: {type(e).__name__}: {e}") from e
    config.CALLS.mkdir(parents=True, exist_ok=True)
    record = {"items": items, "models": [MODEL], "usage": out["usage"], "timings": out.get("timings")}
    path.write_text(json.dumps(record, ensure_ascii=False), "utf-8")
    return items
