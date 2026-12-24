"""Puts what Claude Code's own tools found next to the 8 cards.

These notes explain a card or point to a next step. They are made after every level is worked out, and nothing here is
passed back to the metrics, so a tool that fails, or changes what it prints, can never move a score. The one thing a metric
takes from here is `misunderstood_sessions`, which only decides which of its examples is shown first.
"""
from __future__ import annotations

import re
from typing import Any, Iterable

from .goals import AUTOMATION, CONTEXT, MEMORY, PLANNING, PROMPTING, RESULTS, STEERING
from .insights import Facet
from .logs import Session
from .redact import snippet

LINE_LIMIT = 300
MAX_EXAMPLES = 2
MAX_LINES = 5
WEEK = "Last 7 days, all your projects"
NEW_CHAT = "A new chat today, outside your projects"
MISUNDERSTOOD = ("misunderstood_request",)
# The kinds of problem /insights saves, by the card they explain. A kind not listed here (a tool that failed, say) is not a habit.
PROBLEMS = (
    (PROMPTING, MISUNDERSTOOD, "Claude misunderstood the request"),
    (STEERING, ("wrong_approach",), "Claude took a wrong approach"),
    (PLANNING, ("buggy_code", "excessive_changes"), "Claude wrote code with a bug, or changed more than was asked,"),
)
OUTCOMES = (("fully_achieved", "fully"), ("mostly_achieved", "mostly"), ("partially_achieved", "partly"), ("not_achieved", "not at all"))

Note = "dict[str, Any]"


def _note(tool: str, period: str, text: str, lines: Iterable[str] = ()) -> Note:
    return {"tool": tool, "period": period, "text": text, "lines": list(lines)}


def _chats(count: int) -> str:
    return f"{count} chat{'' if count == 1 else 's'}"


def _covered(sessions: Iterable[Session], facets: dict[str, Facet]) -> list[tuple[Session, Facet]]:
    """Each chat /insights read, with its note. A chat that went on after that has an old note, which may no longer be true."""
    return [(session, facets[session.id]) for session in sessions if session.id in facets and session.last_at <= facets[session.id].saved_at]


def misunderstood_sessions(sessions: Iterable[Session], facets: dict[str, Facet]) -> set[str]:
    """The IDs of the sessions where /insights noted that Claude misunderstood a request."""
    return {session.id for session, facet in _covered(sessions, facets) if any(facet.problems.get(kind) for kind in MISUNDERSTOOD)}


def _from_insights(sessions: list[Session], facets: dict[str, Facet], mistakes: set[str]) -> dict[str, list[Note]]:
    covered = _covered(sorted(sessions, key=lambda session: -session.last_at), facets)
    notes: dict[str, list[Note]] = {}
    if not covered:
        return notes
    period = f"Covers {len(covered)} of your {_chats(len(sessions))}"

    def examples(found: list[tuple[Session, Facet]]) -> list[str]:
        return [f"{session.name}: {snippet(facet.friction, LINE_LIMIT)}" for session, facet in found if facet.friction.strip()][:MAX_EXAMPLES]

    for card, kinds, what in PROBLEMS:
        found = [(session, facet) for session, facet in covered if any(facet.problems.get(kind) for kind in kinds)]
        if found:
            notes[card] = [_note("/insights", period, f"{what} in {len(found)} of the {_chats(len(covered))} it covers.", examples(found))]
    again = examples([(session, facet) for session, facet in covered if session.id in mistakes])
    if again:
        notes[MEMORY] = [_note("/insights", period, "What went wrong in chats where a mistake came back:", again)]
    counts = {label: sum(facet.outcome == key for _, facet in covered) for key, label in OUTCOMES}
    known = sum(counts.values())
    if known:
        listed = ", ".join(f"{count} {label}" for label, count in counts.items() if count)
        notes[RESULTS] = [_note("/insights", period, f"Whether {_chats(known)} reached the goal: {listed}.")]
    return notes


def _usage_line(found: dict[str, Any]) -> str:
    return f"{found['share']}% of usage: {found['text']}{f' ({tip})' if (tip := found['tip']) else ''}"


def _thousands(tokens: int) -> str:
    return f"{tokens / 1000:.1f}k" if tokens >= 1000 else str(tokens)


def tool_notes(checks: dict[str, dict[str, Any]], sessions: list[Session], facets: dict[str, Facet],
               reviews: Iterable[tuple[str, dict[str, Any]]], needs_work: set[str]) -> dict[str, Any]:
    """`reviews` pairs each reviewed chat's session ID with its review. `needs_work` holds the IDs of the metrics below target.

    Returns the notes for each card by its name, and `setup`: findings about the computer or the plan, which are not habits
    and so have no card, level or target."""
    mistakes = {session for session, review in reviews if review.get("mistake")}
    cards = _from_insights(sessions, facets, mistakes)
    setup: list[Note] = []

    def add(card: str, note: Note) -> None:
        cards.setdefault(card, []).append(note)

    ran = {key: check for key, check in checks.items() if check["status"] == "ran"}
    if "usage" in ran:
        groups: dict[str, list[str]] = {CONTEXT: [], AUTOMATION: [], "": []}
        for found in ran["usage"]["findings"]:
            card = AUTOMATION if re.search(r"\b(subagents?|models?)\b", found["text"], re.IGNORECASE) else \
                CONTEXT if re.search(r"\b(fresh|context|long)\b", found["text"], re.IGNORECASE) else ""
            groups[card].append(_usage_line(found))
        for card, lines in groups.items():
            if lines:
                note = _note("/usage", WEEK, "What drives your usage. The shares overlap, so they don't add up.", lines[:MAX_LINES])
                add(card, note) if card else setup.append(note)
    if "context" in ran:
        found = ran["context"]
        biggest = ", ".join(f"{part['name'].lower()} {_thousands(part['tokens'])}" for part in found["parts"][:3])
        add(CONTEXT, _note("/context", NEW_CHAT, f"A new chat holds about {_thousands(found['tokens'])} tokens before you type. The biggest parts: {biggest}. "
                                                 "A project's own CLAUDE.md, skills and tools add to this."))
    if needs_work & {"overlong", "coldRestarts"}:
        add(CONTEXT, _note("explain-usage", "One chat", 'To see where one costly chat\'s tokens went, open it in the Claude app and say "explain my usage". In a terminal, type /context.'))
    if "skills" in ran and ran["skills"]["skills"]:
        skills = ran["skills"]["skills"]
        unused = [skill for skill in skills if skill["uses"] == 0]
        costly = max(skills, key=lambda skill: skill["weekTokens"] or 0)
        lines = [f"Never used: {skill['name']}" + (f", about {skill['contextTokens']} tokens in every chat" if skill["contextTokens"] else "") for skill in unused[:MAX_LINES]]
        if len(unused) > MAX_LINES:
            lines.append(f"And {len(unused) - MAX_LINES} more never used")
        if costly["weekTokens"]:
            lines.append(f"Used the most tokens in the last 7 days: {costly['name']}, {_thousands(costly['weekTokens'])}")
        text = f"You have never used {len(unused)} of the {len(skills)} skills you added. Turn off the ones you don't need in /skills." if unused else \
            "You have used every skill you added at least once."
        add(AUTOMATION, _note("/skill-doctor", "Uses since each skill was added", text, lines))
    if "memoryHealth" in needs_work:
        add(MEMORY, _note("/doctor", "Your setup now", "Type /doctor in Claude Code to check your CLAUDE.md files and settings. It suggests fixes, and changes nothing until you approve."))
    if "doctor" in ran:
        problems = ran["doctor"]["problems"]
        setup.append(_note("claude doctor", "Your setup now",
                           "Type /doctor in Claude Code for the full check, which can also fix these." if problems else "No installation problems found.",
                           [f"{found['text']}{f'. Fix: {fix}' if (fix := found['fix']) else ''}" for found in problems[:MAX_LINES]]))
    return {"cards": cards, "setup": setup}
