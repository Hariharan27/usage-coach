"""Runs Claude Code's own quick checks, and turns what they print into plain data.

/usage, /skill-doctor and /context print text made for people, and `claude doctor` is a command of its own. None of these
formats is documented, so text that isn't recognised is a result ("unavailable"), never an error. They need no model
call, so they use none of the person's plan. /insights is separate: see insights.py.
"""
from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path
from typing import Any, Callable

from .insights import Runner, run
from .redact import snippet

CHECK_SECONDS = 30  # each takes about 3 seconds
TEXT_LIMIT = 200
MAX_ROWS = 20
OWN_SKILLS = "usage-coach:"
# In /context, these are not something a chat loads: room that is left, or tools whose details load only when needed.
NOT_LOADED = re.compile(r"free space|buffer|deferred", re.IGNORECASE)

Check = "dict[str, Any]"


def _tokens(text: str) -> int | None:
    """`22.1k`, `~480`, `1.1m` or `< 20` as a number."""
    found = re.fullmatch(r"[~<\s]*([\d,]+(?:\.\d+)?)\s*([km]?)", text.strip(), re.IGNORECASE)
    return round(float(found[1].replace(",", "")) * {"": 1, "k": 1_000, "m": 1_000_000}[found[2].lower()]) if found else None


def parse_usage(text: str) -> dict[str, Any] | None:
    """What drove the last 7 days of usage. A plan paid by API key has no such breakdown."""
    week = re.search(r"^Last 7d\b[^\n]*\n(.*?)(?=^\S|\Z)", text, re.MULTILINE | re.DOTALL)
    if not week:
        return None
    findings = []
    for share, said in re.findall(r"^\s+(\d{1,3})%\s+(\S.*)$", week[1], re.MULTILINE):
        what, _, tip = said.partition(" · ")
        findings.append({"share": int(share), "text": snippet(what, TEXT_LIMIT), "tip": snippet(tip, TEXT_LIMIT)})
    return {"findings": findings[:MAX_ROWS]}


def parse_skills(text: str) -> dict[str, Any] | None:
    """Each skill, what it costs and how often it was used. The coach's own skills are left out."""
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines) if re.match(r"\s+skill\s{2,}source\s{2,}context\s{2,}7d tokens\s{2,}uses\s{2,}last used", line)), None)
    if start is None:
        return None
    skills = []
    for line in lines[start + 1:]:
        cells = re.split(r"\s{2,}", line.strip())
        if len(cells) != 6:
            break
        name, _, context, week, uses, _ = cells
        count = re.fullmatch(r"([\d,]+)×", uses)
        if not name.startswith(OWN_SKILLS):
            skills.append({"name": snippet(name, 80), "contextTokens": _tokens(context), "weekTokens": _tokens(week),
                           "uses": int(count[1].replace(",", "")) if count else None})
    return {"skills": skills}


def parse_context(text: str) -> dict[str, Any] | None:
    """What a new chat holds before the person types, the biggest part first."""
    total = re.search(r"^\*\*Tokens:\*\*\s*(\S+)\s*/\s*(\S+)", text, re.MULTILINE)
    rows = re.findall(r"^\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*[\d.]+%\s*\|$", text, re.MULTILINE)
    used, limit = (_tokens(total[1]), _tokens(total[2])) if total else (None, None)
    parts = [{"name": snippet(name, 60), "tokens": tokens} for name, amount in rows
             if not NOT_LOADED.search(name) and (tokens := _tokens(amount)) is not None]
    if not used or not limit or not parts:
        return None
    return {"tokens": used, "limit": limit, "parts": sorted(parts, key=lambda part: -part["tokens"])[:MAX_ROWS]}


def parse_doctor(text: str) -> dict[str, Any] | None:
    """The installation problems `claude doctor` lists, each with its fix."""
    if re.search(r"^No installation issues found", text, re.MULTILINE):
        return {"problems": []}
    listed = re.search(r"^\d+ [a-z, ]+ found\n(.*?)(?=^[^\s-]|\Z)", text, re.MULTILINE | re.DOTALL)
    problems: list[dict[str, str]] = []
    for line in listed[1].splitlines() if listed else []:
        if line.startswith("- "):
            problems.append({"text": snippet(line[2:], TEXT_LIMIT), "fix": ""})
        elif problems and (fix := re.match(r"\s+Fix:\s*(.+)", line)):
            problems[-1]["fix"] = snippet(fix[1], TEXT_LIMIT)
    return {"problems": problems[:MAX_ROWS]} if problems else None


def _slash(name: str) -> list[str]:
    return ["-p", name, "--output-format", "json", "--no-session-persistence"]


# Each check: its name for the person, how it is run, how it is read, and whether it reads the logs of every project.
CHECKS: dict[str, tuple[str, list[str], Callable[[str], "dict[str, Any] | None"], bool]] = {
    "usage": ("/usage", _slash("/usage"), parse_usage, True),
    "skills": ("/skill-doctor", _slash("/skill-doctor"), parse_skills, True),
    "context": ("/context", _slash("/context"), parse_context, False),
    "doctor": ("claude doctor", ["doctor"], parse_doctor, False),
}


def _printed(output: str) -> tuple[str, str]:
    """What a slash command printed, and its error if it failed. `claude -p` wraps both in JSON."""
    try:
        result = json.loads(output)
    except (ValueError, RecursionError):
        return "", ""
    text = result.get("result") if isinstance(result, dict) else None
    if not isinstance(text, str):
        return "", ""
    return ("", text) if result.get("is_error") else (text, "")


def _check(key: str, claude: str, runner: Runner) -> Check:
    name, arguments, parse, _ = CHECKS[key]
    # The exit code is not used: `claude doctor` may set it when it finds a problem, which is still a result.
    _, output = runner([claude, *arguments], CHECK_SECONDS)
    text, error = (output, "") if key == "doctor" else _printed(output)
    data = parse(text)
    if data is not None:
        return {"tool": name, "status": "ran", "note": f"Ran {name} for this report.", **data}
    reason = f"it failed with: {snippet(error, TEXT_LIMIT).rstrip('.')}" if error.strip() else \
        "it had nothing Usage Coach could read" if text.strip() else f"it failed, or took over {CHECK_SECONDS} seconds"
    return {"tool": name, "status": "unavailable", "note": f"{name} was not used: {reason}."}


def run_checks(claude: str | None, folder: Path, some_excluded: bool = False, skip: bool = False, runner: Runner | None = None) -> dict[str, Check]:
    """Runs the checks side by side from `folder`, which is outside every project. The coach works without them.

    Each result has a `status` ("ran", "skipped" or "unavailable"), a `note` for the person, and its data when it ran."""
    runner = runner or partial(run, folder=folder)

    def one(key: str) -> Check:
        name, _, _, every_project = CHECKS[key]
        if skip:
            return {"tool": name, "status": "skipped", "note": f"{name} was skipped."}
        if some_excluded and every_project:
            return {"tool": name, "status": "skipped", "note": f"{name} was skipped because it reads every project, including the ones you left out."}
        if not claude:
            return {"tool": name, "status": "unavailable", "note": f"{name} was not used: the claude command was not found."}
        return _check(key, claude, runner)

    with ThreadPoolExecutor(len(CHECKS)) as pool:
        return dict(zip(CHECKS, pool.map(one, CHECKS)))
