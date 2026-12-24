"""Structured model calls through the Claude Code CLI, cached on disk."""

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from . import config


def list_schema(item):
    return {"type": "object", "properties": {"items": {"type": "array", "items": item}}, "required": ["items"]}


def call(label, system, prompt, item_schema, check, repeat=0):
    """Return a list of items. The cache key covers the full request, so edits re-run.

    A different `repeat` asks the same question again instead of reading the saved answer.
    """
    schema = json.dumps(list_schema(item_schema))
    request = [config.MODEL, system, prompt, schema] + ([str(repeat)] if repeat else [])
    digest = hashlib.sha256("\0".join(request).encode()).hexdigest()[:12]
    path = config.CALLS / f"{label}.{digest}.json"
    if path.exists():
        return json.loads(path.read_text("utf-8"))["items"]
    claude = shutil.which("claude")
    if not claude:
        raise RuntimeError("Claude Code CLI not found; install it and log in first")
    # An empty folder, safe mode and no tools keep personal settings and files out of the prompt.
    cwd = Path(tempfile.gettempdir()) / "paper-reviewer-empty"
    cwd.mkdir(exist_ok=True)
    command = [claude, "-p", "--safe-mode", "--tools", "", "--strict-mcp-config", "--no-session-persistence"]
    command += ["--model", config.MODEL, "--effort", "low", "--system-prompt", system]
    command += ["--json-schema", schema, "--output-format", "json"]
    env = {**os.environ, "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"}
    error = ""
    for _ in range(2):
        try:
            run = subprocess.run(
                command, input=prompt, capture_output=True, encoding="utf-8", cwd=cwd, env=env, timeout=400
            )
            out = json.loads(run.stdout)
            if out.get("is_error"):
                raise ValueError(f"Claude said: {out.get('result')}")
            items = out["structured_output"]["items"]
            check(items)
        except subprocess.TimeoutExpired:
            error = "timed out"
        except (ValueError, KeyError, TypeError) as e:
            error = f"{type(e).__name__}: {e}; {run.stdout[:300]} {run.stderr[:300]}"
        else:
            config.CALLS.mkdir(parents=True, exist_ok=True)
            record = {"items": items, "cost": out["total_cost_usd"], "models": list(out["modelUsage"])}
            path.write_text(json.dumps(record, ensure_ascii=False), "utf-8")
            return items
    raise RuntimeError(f"{label}: {error}")
