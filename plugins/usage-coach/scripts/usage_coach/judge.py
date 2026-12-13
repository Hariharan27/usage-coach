"""Shows messages to Claude for judging, and checks the answers.

Claude answers in plain lines, not JSON: Claude Code asks for permission when a command contains
braces with quotes, which would interrupt every batch.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from .insights import Facet
from .logs import Session, Turn
from .redact import snippet
from .store import CoachError

# Raise this when the rubric changes, so old decisions are not mixed with new ones.
RUBRIC_VERSION = 1
KINDS = ("code", "writing", "research", "setup", "other")
CLEAR = {"clear": True, "unclear": False, "open": None}
BATCH_CHARACTERS = 18000
PROMPT_LIMIT = 700
BEFORE_LIMIT = 220
LABEL_LIMIT = 90
CONTEXT_MESSAGES = 3

Decisions = "dict[str, dict[str, Any]]"


@dataclass(eq=False)
class Item:
    """A numbered message, so Claude can answer with short references instead of copying text."""
    number: int
    turn: Turn
    session: Session
    first: bool


def number_turns(sessions: list[Session]) -> list[Item]:
    pairs = [(session, index, turn) for session in sessions for index, turn in enumerate(session.turns)]
    return [Item(number, turn, session, index == 0) for number, (session, index, turn) in enumerate(pairs, 1)]


def lines_in(text: str) -> list[str]:
    return [line.strip() for line in text.split("\n") if line.strip()]


def _cost(item: Item) -> int:
    return min(len(item.turn.text), PROMPT_LIMIT) + min(len(item.turn.before), BEFORE_LIMIT) + 40


def batches(items: list[Item], decisions: Decisions) -> list[list[Item]]:
    """Splits the messages that still need a decision into batches small enough to print.

    Each stretch starts with the last few messages before it, so Claude can tell a new task from a continued one.
    """
    result: list[list[Item]] = []
    current: list[Item] = []
    size = 0
    for index, item in enumerate(items):
        if item.turn.id in decisions:
            continue
        if current and size + _cost(item) > BATCH_CHARACTERS:
            result.append(current)
            current, size = [], 0
        before = [x for x in items[max(0, index - CONTEXT_MESSAGES):index] if x.session is item.session and x not in current]
        current += [*before, item]
        size += sum(map(_cost, [*before, item]))
    return [*result, current] if current else result


def print_batch(batch: list[Item], decisions: Decisions, facets: dict[str, Facet]) -> str:
    lines: list[str] = []
    session = None
    for item in batch:
        if item.session is not session:
            session = item.session
            title = f"## Session in {snippet(session.name, 60)}"
            facet = facets.get(session.id)
            if facet and facet.goal:
                stale = " (out of date)" if session.last_at > facet.saved_at else ""
                title += f" · /insights goal{stale}: {snippet(facet.goal, 200)}"
            lines += ["", title]
        if item.turn.before and not item.first:
            lines.append(f"   Claude had said: {snippet(item.turn.before, BEFORE_LIMIT)}")
        flags = (" (first in session)" if item.first else "") + (" (sent after stopping Claude)" if item.turn.interrupted else "")
        done = " [for context only, do not judge]" if item.turn.id in decisions else ""
        lines.append(f"#{item.number}{flags}{done}: {snippet(item.turn.text, PROMPT_LIMIT)}")
    return "\n".join(lines).strip()


def parse_judgements(text: str, batch: list[Item], decisions: Decisions) -> Decisions:
    """Reads lines such as `1 | start | code | unclear | Fix the login error | rule: Keep replies short`,
    `2 | same` and `3 | correction`. The answer is checked completely before anything is saved.
    """
    wanted = {item.number: item for item in batch if item.turn.id not in decisions}
    errors: list[str] = []
    result: dict[str, dict[str, Any]] = {}
    for line in lines_in(text):
        fields = [part.strip() for part in line.split("|")]
        rule = fields.pop()[5:].strip() if fields[-1].lower().startswith("rule:") else None
        number = re.fullmatch(r"#?([0-9]{1,9})", fields[0]) if fields else None
        item = wanted.get(int(number[1])) if number else None
        if not item:
            errors.append(f'"{snippet(line, 40)}" does not begin with the number of a message to judge')
            continue
        at = f"#{item.number}"
        kind_of_turn, details = (fields[1] if len(fields) > 1 else ""), fields[2:]
        if item.turn.id in result:
            errors.append(f"{at} is judged twice")
        if kind_of_turn not in ("start", "same", "correction"):
            errors.append(f"{at}: say start, same or correction")
        if item.first and kind_of_turn != "start":
            errors.append(f"{at} is the first message in its session, so it must be a start")
        if kind_of_turn == "start":
            kind, clear, goal = [*details, "", ""][0], [*details, "", ""][1], snippet(" ".join(details[2:]), LABEL_LIMIT)
            if kind not in KINDS:
                errors.append(f"{at}: the kind must be one of {', '.join(KINDS)}")
            if clear not in CLEAR:
                errors.append(f"{at}: say clear, unclear or open")
            if not goal:
                errors.append(f"{at}: a start needs a short goal")
            decision: dict[str, Any] = {"start": True, "kind": kind, "clear": CLEAR.get(clear), "goal": goal}
        else:
            if details:
                errors.append(f"{at}: only a start has more fields")
            decision = {"start": False, "correction": kind_of_turn == "correction"}
        if rule == "":
            errors.append(f"{at}: the rule is empty")
        if rule:
            decision["instruction"] = snippet(rule, LABEL_LIMIT)
        result[item.turn.id] = decision
    missing = [f"#{item.number}" for item in wanted.values() if item.turn.id not in result]
    if missing:
        errors.append(f"missing: {', '.join(missing[:20])}{' and more' if len(missing) > 20 else ''}")
    if errors:
        raise CoachError("Nothing was saved. Fix these and send the whole list again:\n- " + "\n- ".join(errors[:30]))
    return result


def with_instructions(items: list[Item], decisions: Decisions) -> list[tuple[Item, str]]:
    """Every message with a standing instruction, for grouping by meaning across sessions."""
    return [(item, decisions[item.turn.id]["instruction"]) for item in items if decisions.get(item.turn.id, {}).get("instruction")]


def parse_groups(text: str, items: list[Item], decisions: Decisions) -> list[dict[str, Any]]:
    """Reads lines such as `Keep replies short: 2, 31, 58`, or `none`. Each message can be in one group only."""
    lines = lines_in(text)
    if not lines:
        raise CoachError('Send one line for each group, or "none".')
    if [line.lower() for line in lines] == ["none"]:
        return []
    known = {item.number: item for item, _ in with_instructions(items, decisions)}
    used: set[int] = set()
    groups = []
    for line in lines:
        match = re.fullmatch(r"(.*\S)\s*:\s*(#?[0-9]{1,9}(?:\s*,\s*#?[0-9]{1,9})*)", line)
        if not match:
            raise CoachError(f'"{snippet(line, 60)}" must look like: Keep replies short: 2, 31, 58')
        numbers = [int(number) for number in re.findall(r"[0-9]+", match[2])]
        for number in numbers:
            if number not in known:
                raise CoachError(f"#{number} has no instruction to group.")
            if number in used:
                raise CoachError(f"#{number} is in two groups.")
            used.add(number)
        groups.append({"label": snippet(match[1], LABEL_LIMIT), "turns": [known[number].turn.id for number in numbers]})
    return groups
