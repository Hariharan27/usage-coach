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


# What Claude Code 2.1.357 printed for each check, with made-up names and numbers.
USAGE = """You are currently using your subscription to power your Claude Code usage

What's contributing to your usage?
Approximate · sessions on this machine only · shares overlap

Last 24h · 500 requests · 13 sessions
  79%  Start fresh when you switch tasks · run /clear

Last 7d · 5122 requests · 64 sessions
  75%  Start fresh when you switch tasks · run /clear
  47%  Check which models your subagents use · share covers whole sessions, not only subagents
  24%  Turn off tracker when you don't need it
  Top subagents: general-purpose 5%
  Top MCP servers: tracker 24%, browser 6%
"""
SKILLS = """Skills loaded this session

  skill                      source           context  7d tokens   uses  last used
  never-used                 projectSettings     < 20          -     0×  never
  notes:weekly               notes               ~200      12.5k     5×  16 days
  usage-coach:usage-coach    usage-coach            -       1.1m     6×  1 day

  context = this skill's one-line listing in the system prompt, included every turn
  (dash = not in the current listing, costs nothing; full SKILL.md loads only when it runs)

1 skill loaded but never used. Each one adds to the system prompt every turn. Disable in /skills, or remove from .claude/skills.
"""
CONTEXT_TEXT = """## Context Usage

**Model:** claude-opus-5-6  
**Tokens:** 30.3k / 1m (3%)

### Estimated usage by category

| Category | Tokens | Percentage |
|----------|--------|------------|
| System prompt | 3.3k | 0.3% |
| System tools | 22.1k | 2.2% |
| System tools (deferred) | 26.5k | 2.7% |
| Messages | 888 | 0.1% |
| Free space | 936.7k | 93.7% |
| Autocompact buffer | 33k | 3.3% |

### Skills

| Skill | Source | Tokens |
|-------|--------|--------|
| never-used | User | < 20 |
"""
DOCTOR = """Claude Code doctor

Running: native (2.1.357)

This machine
- Memory used by macOS's file-watching service (fseventsd): 4.6MB

2 warnings found
- Native installation exists but ~/.local/bin is not in your PATH
  Fix: Open a new terminal
- Config install method is 'unknown'

For a full setup checkup that can also fix issues, run /doctor in a Claude Code session on this machine.
"""


def native_claude(root):
    """The body of a `claude` that is signed in and prints the texts above. It notes what it was asked in `called`."""
    folder = Path(root) / "printed"
    folder.mkdir(exist_ok=True)
    for name, text in (("usage", USAGE), ("skill-doctor", SKILLS), ("context", CONTEXT_TEXT)):
        (folder / name).write_text(json.dumps({"is_error": False, "result": text}), encoding="utf-8")
    (folder / "doctor").write_text(DOCTOR, encoding="utf-8")
    return f"""echo "$@" >> "{root}/called"
case "$1 $2" in
  "auth status") echo '{{"loggedIn": true}}';;
  "doctor ") cat "{folder}/doctor"; exit 1;;
  "-p /insights") echo '{{"is_error": false}}';;
  *) cat "{folder}$2";;
esac"""


def cli(root, *args, answer=""):
    """Runs the real command line in a throwaway Claude folder. Without a `claude` of the test's own, one that fails keeps the real one out."""
    if not (Path(root) / "bin" / "claude").exists():
        fake_claude(root, "exit 1")
    environment = {"PATH": f"{root}/bin:/usr/bin:/bin", "HOME": str(root), "CLAUDE_CONFIG_DIR": f"{root}/claude", "LC_ALL": "C"}
    return subprocess.run([sys.executable, str(PLUGIN / "scripts" / "cli.py"), *args, "--data", f"{root}/data"],
                          input=answer, capture_output=True, encoding="utf-8", env={**os.environ, **environment}, check=False)
