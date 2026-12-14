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
from .metrics import Analysis, Evidence
from .redact import redact, snippet
from .store import CoachError

CANDIDATES = 5
MAX_EXAMPLES = 3
MAX_STEPS = 6
LIMITS = {"tip": 300, "detail": 1000, "step": 300, "example": 250, "better": 700}
DRAFT_LIMIT = 4000
SNIPPET = 260
MARKER = "__REPORT_DATA__"
HEADING = re.compile(r"#+\s*(\w+)")


def findings_for(analysis: Analysis, guide: dict[str, Any], facets: dict[str, Facet], targets: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """What Claude needs to write the advice: each finding with its strongest examples, and the files it should draft."""
    def candidate(found: Evidence) -> dict[str, Any]:
        item, facet = found.item, facets.get(found.item.session.id)
        result = {"n": item.number, "project": item.session.name, "said": snippet(item.turn.text, 400)}
        if found.label:
            result["instruction"] = found.label
        if facet and facet.friction and item.session.last_at <= facet.saved_at:
            result["insightsNoted"] = snippet(facet.friction, 300)
        return result

    return [{
        "id": result.metric.id, "name": result.metric.name, "now": result.goal["now"], "next": result.goal["next"], "why": result.why,
        "feature": guide["entries"][result.metric.id]["feature"], "howToUseIt": guide["entries"][result.metric.id]["how"],
        "candidates": [candidate(found) for found in result.evidence[:CANDIDATES]],
        "drafts": targets.get(result.metric.id, []),
    } for result in analysis.ranked]


def _words(value: str, where: str, limit: int) -> str:
    if len(value) > limit:
        raise CoachError(f"{where} is over {limit} characters.")
    return redact(value)


def _split_drafts(text: str) -> tuple[list[str], dict[tuple[str, str], str]]:
    """Takes the draft files out first, because they are the only part where line breaks and # headings are content."""
    rest: list[str] = []
    drafts: dict[tuple[str, str], str] = {}
    finding, key, body = "", None, []
    for line in text.replace("\r\n", "\n").split("\n"):
        if key is not None:
            if line.strip().lower() != "end draft":
                body.append(line.rstrip())
                continue
            drafts[finding, key] = "\n".join(body).strip()
            key, body = None, []
            continue
        start = re.fullmatch(r"draft\s+(\w+)\s*:?", line.strip(), re.IGNORECASE)
        if start:
            key = start[1].lower()
            if (finding, key) in drafts:
                raise CoachError(f'"{finding}" has draft {key} twice.')
            continue
        heading = HEADING.fullmatch(line.strip())
        finding = heading[1] if heading else finding
        rest.append(line)
    if key is not None:
        raise CoachError(f'Draft {key} needs a closing line: end draft')
    return rest, drafts


def parse_advice(text: str, findings: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Reads the advice, which looks like this for each finding:

        # clearPrompts
        tip: Name the file and say how to check it.
        detail: Why this matters for this person, in a few sentences.
        step: Start with the file.
        step: End with the check.
        example 12: Claude changed the wrong page first.
        better 12: Fix the 401 after refresh in @auth/session.ts, then run the tests.
        draft 1
        (the suggested file, on as many lines as it needs)
        end draft

    Claude may only point at examples and files it was given. Its text is checked, limited and redacted.
    """
    by_id = {finding["id"]: finding for finding in findings}
    lines, drafts = _split_drafts(text)
    advice: dict[str, dict[str, Any]] = {}
    current = None
    for line in lines_in("\n".join(lines)):
        heading = HEADING.fullmatch(line)
        if heading:
            current = heading[1]
            if current not in by_id:
                raise CoachError(f'"{current}" is not a finding.')
            if current in advice:
                raise CoachError(f'"{current}" is there twice.')
            advice[current] = {"tip": None, "detail": None, "steps": [], "examples": [], "better": [], "drafts": []}
            continue
        match = re.fullmatch(r"(tip|detail|step|example|better)(?:\s+#?([0-9]{1,9}))?\s*:\s*(.+)", line, re.IGNORECASE)
        if current is None or not match:
            raise CoachError(f'"{snippet(line, 60)}" must be a "# finding" line, or begin with tip:, detail:, step:, example <number>: or better <number>:.')
        kind, number, value = match[1].lower(), int(match[2]) if match[2] else None, match[3]
        entry, where = advice[current], f"{current} {kind}"
        words = _words(value, where, LIMITS[kind])
        if kind in ("tip", "detail"):
            entry[kind] = words
        elif kind == "step":
            entry["steps"].append(words)
        elif number not in {candidate["n"] for candidate in by_id[current]["candidates"]}:
            raise CoachError(f"{where}: #{'?' if number is None else number} is not one of the examples given.")
        elif kind == "better":
            entry["better"].append({"n": number, "text": words})
        else:
            entry["examples"].append({"n": number, "happened": words})
    for name, finding in by_id.items():
        _check_complete(name, finding, advice.get(name))
        targets = {target["draft"]: target for target in finding["drafts"]}
        for key in [key for of, key in drafts if of == name]:
            if key not in targets:
                raise CoachError(f'"{name}" has no file to draft called {key}.')
        for key, target in targets.items():
            body = drafts.get((name, key))
            if not body:
                raise CoachError(f'"{name}" needs draft {key}, for {target["label"]}.')
            advice[name]["drafts"].append({**{field: target[field] for field in ("label", "path", "exists", "inGit")}, "text": _words(body, f"{name} draft {key}", DRAFT_LIMIT)})
    return advice


def _check_complete(name: str, finding: dict[str, Any], entry: dict[str, Any] | None) -> None:
    for kind in ("tip", "detail"):
        if not entry or not entry[kind]:
            raise CoachError(f'Advice for "{name}" is missing its {kind}.')
    if not 2 <= len(entry["steps"]) <= MAX_STEPS:
        raise CoachError(f'Advice for "{name}" needs 2 to {MAX_STEPS} steps.')
    if finding["candidates"] and not entry["examples"]:
        raise CoachError(f'Advice for "{name}" needs at least one example.')
    if max(len(entry["examples"]), len(entry["better"])) > MAX_EXAMPLES:
        raise CoachError(f'Advice for "{name}" can have at most {MAX_EXAMPLES} examples and {MAX_EXAMPLES} better prompts.')


def _day(at: int) -> str:
    moment = datetime.fromtimestamp(at / 1000)
    return f"{moment.day} {moment:%b}"


def report_data(analysis: Analysis, advice: dict[str, dict[str, Any]], guide: dict[str, Any], items: list[Item],
                run: dict[str, Any], created: int) -> dict[str, Any]:
    """Everything the page shows. Prompts are redacted and shortened here."""
    by_number = {item.number: item for item in items}

    def quote(number: int) -> dict[str, str]:
        item = by_number[number]
        return {"when": _day(item.turn.at), "where": item.session.name, "said": snippet(item.turn.text, SNIPPET)}

    metrics = []
    for result in analysis.results:
        metric, tips = result.metric, advice.get(result.metric.id, {})
        metrics.append({
            "id": metric.id, "name": metric.name, "group": metric.group, "measure": metric.measure, "counted": metric.counted, "source": metric.source,
            **{key: result.goal[key] for key in ("enough", "now", "next", "target", "met")},
            "level": result.level, "progress": result.progress, "saving": result.saving, "why": result.why,
            "guide": guide["entries"][metric.id], "tip": tips.get("tip"), "detail": tips.get("detail"), "steps": tips.get("steps", []), "drafts": tips.get("drafts", []),
            "examples": [{**quote(example["n"]), "happened": example["happened"]} for example in tips.get("examples", [])],
            "better": [{"asked": quote(better["n"])["said"], "text": better["text"]} for better in tips.get("better", [])],
        })

    coverage = run["coverage"]
    return {
        "created": datetime.fromtimestamp(created / 1000, timezone.utc).isoformat(), "days": run["days"], "project": run["project"],
        "totals": analysis.totals, "insights": run["insights"], "guideChecked": guide["checked"],
        "coverage": {"files": coverage["files"], "unreadableFiles": coverage["unreadable_files"],
                     "unreadableLines": coverage["unreadable_lines"], "copiedTurns": coverage["copied_turns"]},
        "top": [result.metric.id for result in analysis.ranked[:3]], "metrics": metrics,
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
