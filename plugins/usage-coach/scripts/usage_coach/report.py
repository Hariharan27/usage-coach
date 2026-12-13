"""Turns the analysis and Claude's advice into one private web page."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .insights import Facet
from .judge import Item, lines_in
from .metrics import Analysis
from .redact import redact, snippet
from .store import CoachError

CANDIDATES = 5
MAX_EXAMPLES = 3
SNIPPET = 260
MARKER = "__REPORT_DATA__"


def findings_for(analysis: Analysis, guide: dict[str, Any]) -> list[dict[str, Any]]:
    """What Claude needs to write the advice: each finding with its strongest examples."""
    return [{
        "id": result.metric.id, "name": result.metric.name, "now": result.goal["now"], "next": result.goal["next"], "why": result.why,
        "feature": guide["entries"][result.metric.id]["feature"],
        "candidates": [{
            "n": found.item.number, "project": found.item.session.name, "said": snippet(found.item.turn.text, 400),
            **({"instruction": found.label} if found.label else {}),
        } for found in result.evidence[:CANDIDATES]],
    } for result in analysis.ranked]


def _words(value: str, where: str, limit: int) -> str:
    if len(value) > limit:
        raise CoachError(f"{where} is over {limit} characters.")
    return redact(value)


def parse_advice(text: str, findings: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Reads the advice, which looks like this for each finding:

        # clearPrompts
        tip: Name the file and say how to check it.
        example 12: Claude changed the wrong page first.
        better 12: Fix the 401 after refresh in @auth/session.ts, then run the tests.

    Claude may only point at examples it was given. Its text is checked, limited and redacted.
    """
    candidates = {finding["id"]: {candidate["n"] for candidate in finding["candidates"]} for finding in findings}
    advice: dict[str, dict[str, Any]] = {}
    current = None
    for line in lines_in(text):
        heading = re.fullmatch(r"#+\s*(\w+)", line)
        if heading:
            current = heading[1]
            if current not in candidates:
                raise CoachError(f'"{current}" is not a finding.')
            if current in advice:
                raise CoachError(f'"{current}" is there twice.')
            advice[current] = {"tip": None, "examples": [], "better": None}
            continue
        match = re.fullmatch(r"(tip|example|better)(?:\s+#?([0-9]{1,9}))?\s*:\s*(.+)", line, re.IGNORECASE)
        if current is None or not match:
            raise CoachError(f'"{snippet(line, 60)}" must be a "# finding", "tip:", "example <number>:" or "better <number>:" line.')
        kind, number, value = match[1].lower(), int(match[2]) if match[2] else None, match[3]
        entry, where = advice[current], f"{current} {kind}"
        if kind == "tip":
            entry["tip"] = _words(value, where, 400)
            continue
        if number not in candidates[current]:
            raise CoachError(f"{where}: #{'?' if number is None else number} is not one of the examples given.")
        if kind == "better":
            entry["better"] = {"n": number, "text": _words(value, where, 500)}
        elif len(entry["examples"]) < MAX_EXAMPLES:
            entry["examples"].append({"n": number, "happened": _words(value, where, 200)})
    for name, numbers in candidates.items():
        if not advice.get(name, {}).get("tip"):
            raise CoachError(f'Advice for "{name}" is missing its tip.')
        if numbers and not advice[name]["examples"]:
            raise CoachError(f'Advice for "{name}" needs at least one example.')
    return advice


def _day(at: int) -> str:
    moment = datetime.fromtimestamp(at / 1000)
    return f"{moment.day} {moment:%b}"


def report_data(analysis: Analysis, advice: dict[str, dict[str, Any]], guide: dict[str, Any], items: list[Item],
                decisions: dict[str, dict[str, Any]], run: dict[str, Any], facets: dict[str, Facet], created: int) -> dict[str, Any]:
    """Everything the page shows. Prompts are redacted and shortened here."""
    by_number = {item.number: item for item in items}

    def quote(number: int) -> dict[str, str]:
        item = by_number[number]
        return {"when": _day(item.turn.at), "where": item.session.name, "said": snippet(item.turn.text, SNIPPET)}

    metrics = []
    for result in analysis.results:
        metric, tips = result.metric, advice.get(result.metric.id, {})
        better = tips.get("better")
        metrics.append({
            "id": metric.id, "name": metric.name, "group": metric.group, "measure": metric.measure, "counted": metric.counted, "source": metric.source,
            **{key: result.goal[key] for key in ("enough", "now", "next", "target", "met")},
            "level": result.level, "progress": result.progress, "saving": result.saving, "why": result.why,
            "guide": guide["entries"][metric.id], "tip": tips.get("tip"),
            "examples": [{**quote(example["n"]), "happened": example["happened"]} for example in tips.get("examples", [])],
            "better": {"asked": quote(better["n"])["said"], "text": better["text"]} if better else None,
        })

    sessions: dict[Any, dict[str, Any]] = {}
    for item in items:
        session = item.session
        if session not in sessions:
            facet = facets.get(session.id)
            fresh = facet and facet.friction and session.last_at <= facet.saved_at
            sessions[session] = {"name": session.name, "when": _day(session.turns[0].at), "friction": snippet(facet.friction, 300) if fresh else None, "turns": []}
        decision = decisions[item.turn.id]
        sessions[session]["turns"].append({
            "n": item.number, "first": item.first, "start": item.first or decision["start"], "goal": decision.get("goal"),
            "correction": bool(decision.get("correction")), "said": snippet(item.turn.text, 160),
        })

    coverage = run["coverage"]
    return {
        "created": datetime.fromtimestamp(created / 1000, timezone.utc).isoformat(), "days": run["days"], "project": run["project"],
        "totals": analysis.totals, "insights": run["insights"], "guideChecked": guide["checked"],
        "coverage": {"files": coverage["files"], "unreadableFiles": coverage["unreadable_files"],
                     "unreadableLines": coverage["unreadable_lines"], "copiedTurns": coverage["copied_turns"]},
        "top": [result.metric.id for result in analysis.ranked[:3]], "metrics": metrics, "sessions": list(sessions.values()),
    }


def render_page(template: str, data: dict[str, Any]) -> str:
    """Puts the data in the page. `<` is escaped, so no prompt can break out of the data block."""
    if template.count(MARKER) != 1:
        raise ValueError("The report template needs exactly one data marker")
    return template.replace(MARKER, json.dumps(data, ensure_ascii=False).replace("<", "\\u003c"))


def open_page(path: Path) -> None:
    """Opens the page in the default browser. A failure is not an error: the path is printed too."""
    try:
        if sys.platform == "win32":
            os.startfile(path)
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        pass
