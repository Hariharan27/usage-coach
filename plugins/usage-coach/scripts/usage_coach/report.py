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

from .goals import DORA_METRICS, GROUPS, METRICS
from .metrics import Analysis, Evidence
from .review import lines_in
from .redact import redact, snippet
from .store import CoachError

CANDIDATES = 5
MAX_EXAMPLES = 3
MAX_BETTER = 3
MAX_STEPS = 6
LIMITS = {"tip": 300, "detail": 1000, "step": 300, "better": 700}
DRAFT_LIMIT = 4000
NOTHING = "nothing to add"
SNIPPET = 260
CONTEXT_LIMIT = 1000  # characters of what Claude said before an example, so a rewrite uses its facts (the logs keep as many)
MARKER = "__REPORT_DATA__"
HEADING = re.compile(r"#+\s*(\w+)")
HELPER = "usage-coach-guide.html"
REACH = "Reach the target"
GUIDE_TEXT = ("feature", "how", "related", "docs", "why", "about")
# Findings whose examples are the person's own requests or corrections, so a better way to write them helps. For the
# others (setup, safety, delivery, counts of what Claude did) a rewritten message would not be the fix.
REWRITE = frozenset({"goalStated", "contextGiven", "definitionOfDone", "exampleShown", "bundledAsks", "longPastes",
                     "correctionsPerSession", "correctionQuality", "freshRestart", "planFirst"})


def findings_for(analysis: Analysis, guide: dict[str, Any], targets: dict[str, list[dict[str, Any]]],
                 notes: dict[str, list[dict[str, Any]]] | None = None) -> list[dict[str, Any]]:
    """What Claude needs to write the advice: each finding with its strongest examples, the files it should draft, and
    what Claude Code's own tools noted for its card."""
    notes = notes or {}

    def candidate(found: Evidence, rewrite: bool) -> dict[str, Any]:
        turn = found.item.turn
        shown = {"n": found.item.number, "project": found.item.session.name, "said": snippet(turn.text, 400), "happened": found.happened}
        if rewrite and turn.before:  # a short message often leans on it, and without it Claude has to guess the details
            shown["before"] = snippet(turn.before, CONTEXT_LIMIT)
        return shown

    return [{
        "id": result.metric.id, "name": result.metric.name, "now": result.goal["now"], "next": result.goal["next"], "why": result.why,
        "feature": guide["entries"][result.metric.id]["feature"], "howToUseIt": guide["entries"][result.metric.id]["how"],
        "candidates": [candidate(found, result.metric.id in REWRITE) for found in result.evidence[:CANDIDATES]],
        "rewritePrompts": result.metric.id in REWRITE,
        "drafts": targets.get(result.metric.id, []),
        "alsoSeen": [{"tool": note["tool"], "period": note["period"], "text": " ".join([note["text"], *note["lines"]])} for note in notes.get(result.metric.group, [])],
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

        # goalStated
        tip: Name the file and say how to check it.
        detail: Why this matters for this person, in a few sentences.
        step: Start with the file.
        step: End with the check.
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
            advice[current] = {"tip": None, "detail": None, "steps": [], "better": [], "drafts": []}
            continue
        match = re.fullmatch(r"(tip|detail|step|better)(?:\s+#?([0-9]{1,9}))?\s*:\s*(.+)", line, re.IGNORECASE)
        if current is None or not match:
            raise CoachError(f'"{snippet(line, 60)}" must be a "# finding" line, or begin with tip:, detail:, step: or better <number>:.')
        kind, number, value = match[1].lower(), int(match[2]) if match[2] else None, match[3]
        entry, where = advice[current], f"{current} {kind}"
        words = _words(value, where, LIMITS[kind])
        if kind in ("tip", "detail"):
            entry[kind] = words
        elif kind == "step":
            entry["steps"].append(words)
        elif current not in REWRITE:
            raise CoachError(f"{where}: better prompts are only for findings with rewritePrompts, not {current}.")
        elif number not in {candidate["n"] for candidate in by_id[current]["candidates"]}:
            raise CoachError(f"{where}: #{'?' if number is None else number} is not one of the examples given.")
        else:
            entry["better"].append({"n": number, "text": words})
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
            if target["exists"] and body.rstrip(".").lower() == NOTHING:
                continue
            advice[name]["drafts"].append({**{field: target[field] for field in ("label", "path", "exists", "inGit")}, "text": _words(body, f"{name} draft {key}", DRAFT_LIMIT)})
    return advice


def _check_complete(name: str, finding: dict[str, Any], entry: dict[str, Any] | None) -> None:
    for kind in ("tip", "detail"):
        if not entry or not entry[kind]:
            raise CoachError(f'Advice for "{name}" is missing its {kind}.')
    if not 2 <= len(entry["steps"]) <= MAX_STEPS:
        raise CoachError(f'Advice for "{name}" needs 2 to {MAX_STEPS} steps.')
    if len(entry["better"]) > MAX_BETTER:
        raise CoachError(f'Advice for "{name}" can have at most {MAX_BETTER} better prompts.')


def _day(at: int) -> str:
    moment = datetime.fromtimestamp(at / 1000)
    return f"{moment.day} {moment:%b}"


def next_shown(goal: dict[str, Any]) -> str | None:
    """The table's "Next month" text. When next month's step is the final target, it says so instead of repeating it."""
    if goal["enough"] and not goal["met"] and goal["next"] == goal["target"]:
        return REACH
    return goal["next"]


def cards_shown(analysis: Analysis) -> list[dict[str, Any]]:
    """The 8 cards as the page shows them. `score` is the average (1 to 3) that the card's level is rounded down from,
    cut to one decimal so it never looks like the next level. `focus` is the metric to work on first: the card's highest
    ranked finding, or one that only follows from another card's finding when that is all there is."""
    shown = []
    for card in analysis.cards:
        own = [result for result in analysis.results if result.metric.group == card["name"]]
        scores = [result.level["score"] for result in own if result.level]
        focus = next((result for result in (*analysis.ranked, *own) if result.metric.group == card["name"] and result.needs_work), None)
        shown.append({**card, "score": sum(scores) * 10 // len(scores) / 10 if scores else None, "focus": focus.metric.id if focus else None})
    return shown


def report_data(analysis: Analysis, advice: dict[str, dict[str, Any]], guide: dict[str, Any],
                run: dict[str, Any], created: int, notes: dict[str, Any] | None = None) -> dict[str, Any]:
    """Everything the page shows. Prompts are redacted and shortened here. `notes` is what Claude Code's own tools found, from
    tool_notes: it is shown next to the numbers and never changes one."""
    notes = notes or {"cards": {}, "setup": []}

    def example(found: Evidence, better: str | None) -> dict[str, str | None]:
        item = found.item
        return {"when": _day(item.turn.at), "where": item.session.name, "said": snippet(item.turn.text, SNIPPET), "happened": redact(found.happened), "better": better}

    metrics = []
    for result in analysis.results:
        metric, tips = result.metric, advice.get(result.metric.id, {})
        better = {entry["n"]: entry["text"] for entry in tips.get("better", [])}
        # Claude may rewrite any of the candidates, so the rewritten ones come first: each better way to ask is shown.
        evidence = sorted(result.evidence[:CANDIDATES], key=lambda found: found.item.number not in better)[:MAX_EXAMPLES]
        metrics.append({
            "id": metric.id, "name": metric.name, "group": metric.group, "measure": metric.measure, "counted": metric.counted, "source": metric.source,
            **{key: result.goal[key] for key in ("enough", "now", "next", "target", "met")}, "nextShown": next_shown(result.goal),
            "level": result.level, "progress": result.progress, "saving": metric.saving, "why": result.why, "exact": metric.exact, "supports": metric.supports,
            "guide": guide["entries"][metric.id], "tip": tips.get("tip"), "detail": tips.get("detail"), "steps": tips.get("steps", []), "drafts": tips.get("drafts", []),
            "examples": [example(found, better.get(found.item.number)) for found in evidence],
        })

    coverage = run["coverage"]
    return {
        "created": datetime.fromtimestamp(created / 1000, timezone.utc).isoformat(), "days": run["days"], "project": run["project"],
        "totals": analysis.totals, "insights": run["insights"], "guideChecked": guide["checked"],
        "coverage": {"files": coverage["files"], "unreadableFiles": coverage["unreadable_files"],
                     "unreadableLines": coverage["unreadable_lines"], "copiedTurns": coverage["copied_turns"]},
        "top": [result.metric.id for result in analysis.ranked[:3]], "metrics": metrics, "cards": [{**card, "tools": notes["cards"].get(card["name"], [])} for card in cards_shown(analysis)],
        "setup": notes["setup"], "checks": [{"tool": check["tool"], "note": check["note"]} for check in run.get("checks", {}).values()],
        "groups": list(GROUPS), "helper": HELPER,
    }


def helper_data(guide: dict[str, Any]) -> dict[str, Any]:
    """The fixed guide page: what each metric measures and the feature that helps. It holds nothing about the person,
    so it can be shared. A missing or empty field is an error, so a gap in the guide never reaches the page. The DORA
    metrics' entries are used by the /usage-coach:dora report, not this page."""
    known = {metric.id for metric in (*METRICS, *DORA_METRICS)}
    extra = sorted(set(guide["entries"]) - known)
    if extra:
        raise ValueError(f'The feature guide has entries for metrics that do not exist: {", ".join(extra)}')
    metrics = []
    for metric in METRICS:
        entry = guide["entries"].get(metric.id)
        if entry is None:
            raise ValueError(f'The feature guide has no entry for "{metric.id}"')
        missing = [key for key in GUIDE_TEXT if not isinstance(entry.get(key), str) or not entry[key].strip()]
        pros, example = entry.get("pros"), entry.get("example")
        if not isinstance(pros, list) or not 2 <= len(pros) <= 5 or not all(isinstance(x, str) and x.strip() for x in pros):
            missing.append("pros")
        if not isinstance(example, dict) or not all(isinstance(example.get(x), str) and example[x].strip() for x in ("before", "after")):
            missing.append("example")
        if missing:
            raise ValueError(f'The feature guide entry for "{metric.id}" needs: {", ".join(missing)}')
        if not entry["docs"].startswith("https://"):
            raise ValueError(f'The docs link for "{metric.id}" must use https')
        metrics.append({"id": metric.id, "name": metric.name, "group": metric.group, "measure": metric.measure, "counted": metric.counted,
                        "source": metric.source, "guide": entry})
    return {"guideChecked": guide["checked"], "groups": list(GROUPS), "metrics": metrics}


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
