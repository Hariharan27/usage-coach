"""Shared test helpers. All log content here is made up."""
from __future__ import annotations

import itertools
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PLUGIN = REPO / "plugins" / "usage-coach"
sys.dont_write_bytecode = True
sys.path.insert(0, str(PLUGIN / "scripts"))

DAY = 24 * 60 * 60 * 1000
MINUTE = 60 * 1000
_ids = itertools.count(1)


class SandboxCase(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory(prefix="usage-coach-test-")
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)


def record(kind, at, **fields):
    stamp = datetime.fromtimestamp(at / 1000, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    return {"type": kind, "uuid": f"id-{next(_ids)}", "timestamp": stamp, "isSidechain": False, "cwd": "/work/app", **fields}


def human(at, text, **fields):
    return record("user", at, **{"origin": {"kind": "human"}, "message": {"role": "user", "content": text}, **fields})


def typed_skill(at, name, loaded=True):
    """The person typing /name: Claude Code logs the command, then for a skill a note of its own that loads it."""
    command = human(at, f"<command-message>{name}</command-message>\n<command-name>/{name}</command-name>")
    note = record("user", at, isMeta=True, message={"role": "user", "content": [{"type": "text", "text": f"Base directory for this skill: /x/skills/{name}\n\n# Steps"}]})
    return [command, note] if loaded else [command, record("user", at, isMeta=True, message={"role": "user", "content": "<local-command-stdout>Set model</local-command-stdout>"})]


def untagged(at, content):
    """A user record from an older version, with no origin."""
    return record("user", at, message={"role": "user", "content": content})


def reply(at, text):
    return record("assistant", at, message={"role": "assistant", "content": [{"type": "text", "text": text}]})


def tool(at, name, failed=False, said="x", **given):
    """A tool call and its result; `said` is the result's text, or a list of its parts."""
    call = f"call-{next(_ids)}"
    return [record("assistant", at, message={"role": "assistant", "content": [{"type": "tool_use", "id": call, "name": name, "input": given}]}),
            record("user", at, message={"role": "user", "content": [{"type": "tool_result", "tool_use_id": call, "is_error": failed, "content": said}]})]


def request(at, read=0, written=0, fresh=0, model="big-model", name=None, **fields):
    """One call to the model, as the logs record it."""
    return record("assistant", at, requestId=name or f"req-{next(_ids)}", **fields, message={"role": "assistant", "model": model, "content": [], "usage": {
        "input_tokens": fresh, "cache_read_input_tokens": read, "cache_creation_input_tokens": written}})


def compaction(at, trigger="auto", **sizes):
    """Claude shortening the chat; `sizes` may give preTokens and postTokens, as the logs do."""
    return record("system", at, subtype="compact_boundary", compactMetadata={"trigger": trigger, **sizes})


def write_log(projects, name, records):
    path = Path(projects) / "project" / f"{name}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(r if isinstance(r, str) else json.dumps(r, ensure_ascii=False) for r in records), encoding="utf-8")
    return path


def fake_claude(root, body):
    path = Path(root) / "bin" / "claude"
    path.parent.mkdir(exist_ok=True)
    path.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
    path.chmod(0o755)


def cli(root, *args, answer=""):
    """Runs the real command line in a throwaway Claude folder."""
    environment = {"PATH": f"{root}/bin:/usr/bin:/bin", "HOME": str(root), "CLAUDE_CONFIG_DIR": f"{root}/claude", "LC_ALL": "C"}
    return subprocess.run([sys.executable, str(PLUGIN / "scripts" / "cli.py"), *args, "--data", f"{root}/data"],
                          input=answer, capture_output=True, encoding="utf-8", env={**os.environ, **environment}, check=False)
