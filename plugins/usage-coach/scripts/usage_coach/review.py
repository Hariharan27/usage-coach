"""Shows whole chats to Claude for review, and checks the answers.

Claude answers in plain lines, not JSON: Claude Code asks for permission when a command contains
braces with quotes, which would interrupt every page.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from .goals import LEVELS, TOPICS
from .insights import Facet
from .logs import Session, Turn
from .redact import snippet
from .store import CoachError

# Raise this when the review guide changes, so old reviews are not mixed with new ones.
REVIEW_VERSION = 4
# Not raised for the clearer definition of a correction (2026-12-18): the person chose to keep the saved reviews and
# apply it from the next run, so one month may count draft edits that later months leave out.
# Raised to 4 (2026-12-21): the goal and the finish line are judged for every request that starts a new task, with
# `task N: goal yes, done no` lines instead of `goal:` and `done:` lines for the first message. The person chose to review
# every chat again. Not raised again for the `done` part: no real run had used version 4 yet.
RATINGS = {name.lower(): value for value, name in enumerate(LEVELS)}
RATED = {"prompting": "prompt", "steering": "steering"}  # each rating, and the topic that belongs to it
WORK = ("simple", "demanding")  # whether a smaller model could have done it just as well
REPEATS = ("rule", "routine", "mistake")
YES_NO = ("yes", "no")
YES_NO_NONE = ("yes", "no", "none")
ASKS = {"restart": YES_NO_NONE}
# What a task line says about the request that starts the task: `task 12: goal yes, done no`, in either order.
TASK = re.compile(r"(?:(goal|done)\s*[:=]?\s*(yes|no)\s*(?:,|;|\s)\s*)(goal|done)\s*[:=]?\s*(yes|no)", re.IGNORECASE)
TASK_EXAMPLE = "task 12: goal yes, done no"
STYLE = re.compile(r"example\s*[:=]?\s*(yes|no)", re.IGNORECASE)  # `style 12: example no`: a format or style ask, and whether it points to one
STYLE_EXAMPLE = "style 12: example no"
MISSED = re.compile(r"missed\s*[:=]?\s*(yes|no)", re.IGNORECASE)  # `bundled 12: missed yes`: Claude skipped or half-did one of the asks
BUNDLED_EXAMPLE = "bundled 12: missed no"
CORRECTION = ("clear", "vague")
# Claude Code cuts command output at 30,000 characters.
PAGE_CHARACTERS = 18000
PROMPT_LIMIT = 700
BEFORE_LIMIT = 220
LABEL_LIMIT = 90
NOTE_LIMIT = 250
MAX_NOTES = 8
CONTEXT_MESSAGES = 3

Review = "dict[str, Any]"


@dataclass(eq=False)
class Item:
    """A numbered message, so Claude can point to it instead of copying text."""
    number: int
    turn: Turn
    session: Session


@dataclass(eq=False)
class Chat:
    """What is reviewed in one go: a whole chat, or one part of a very long one."""
    number: int
    session: Session
    items: list[Item]
    before: list[Item]  # the last messages of the part before this one
    part: int
    parts: int = 1

    @property
    def key(self) -> str:
        """Changes when the chat goes on, so only new work is reviewed again."""
        return f"{self.items[0].turn.id}:{self.items[-1].turn.id}"


def lines_in(text: str) -> list[str]:
    return [line.strip() for line in text.split("\n") if line.strip()]


def _cost(item: Item) -> int:
    return min(len(item.turn.text), PROMPT_LIMIT) + min(len(item.turn.before), BEFORE_LIMIT) + 40


def chats_from(sessions: list[Session]) -> list[Chat]:
    """Numbers every message, and cuts a chat that is too long for one page into parts."""
    chats: list[Chat] = []
    number = 0
    for session in sessions:
        items = [Item(number + index, turn, session) for index, turn in enumerate(session.turns, 1)]
        number += len(items)
        parts: list[list[Item]] = []
        size = 0
        for item in items:
            if not parts or size + _cost(item) > PAGE_CHARACTERS:
                parts.append([])
                size = 0
            parts[-1].append(item)
            size += _cost(item)
        for index, part in enumerate(parts):
            chats.append(Chat(len(chats) + 1, session, part, parts[index - 1][-CONTEXT_MESSAGES:] if index else [], index + 1, len(parts)))
    return chats


def pages(chats: list[Chat], reviews: dict[str, Review]) -> list[list[Chat]]:
    """The chats that still need a review, in groups small enough to print."""
    result: list[list[Chat]] = []
    size = 0
    for chat in chats:
        if chat.key in reviews:
            continue
        cost = sum(map(_cost, [*chat.before, *chat.items])) + 300
        if not result or size + cost > PAGE_CHARACTERS:
            result.append([])
            size = 0
        result[-1].append(chat)
        size += cost
    return result


def print_page(page: list[Chat], reviews: dict[str, Review], facets: dict[str, Facet]) -> str:
    lines: list[str] = []
    for kind in REPEATS:
        known = list(dict.fromkeys(entry["label"] for review in reviews.values() for entry in review.get(kind, [])))
        if known:
            lines.append(f"{kind.capitalize()}s found so far: {'; '.join(known)}")
    for chat in page:
        part = f", part {chat.part} of {chat.parts}" if chat.parts > 1 else ""
        lines += ["", f"# Chat {chat.number}{part} · project {snippet(chat.session.name, 60)}"]
        facet = facets.get(chat.session.id)
        if facet and chat.session.last_at <= facet.saved_at:
            lines += [f"/insights noted {what}: {snippet(text, 300)}" for what, text in (("the goal", facet.goal), ("a problem", facet.friction)) if text]
        for item in [*chat.before, *chat.items]:
            if item.turn.before:
                lines.append(f"   Claude had said: {snippet(item.turn.before, BEFORE_LIMIT)}")
            flags = (" (from the part before, only for context)" if item in chat.before else "") + (" (sent after stopping Claude)" if item.turn.interrupted else "")
            lines.append(f"{item.number}{flags}: {snippet(item.turn.text, PROMPT_LIMIT)}")
    return "\n".join(lines).strip()


def parse_reviews(text: str, page: list[Chat]) -> dict[str, Review]:
    """Reads one block for each chat, as shown in the review guide. Everything is checked before anything is saved."""
    wanted = {chat.number: chat for chat in page}
    errors: list[str] = []
    result: dict[int, Review] = {}
    chat, review = None, None
    for line in lines_in(text):
        heading = re.fullmatch(r"#+\s*(?:chat\s*)?([0-9]{1,9})\b.*", line, re.IGNORECASE)
        if heading:
            number = int(heading[1])
            chat, review = wanted.get(number), {"about": "", "notes": [], "corrections": [], "bundled": [], "tasks": [], "styles": [], **{kind: [] for kind in REPEATS}}
            if not chat:
                errors.append(f"chat {number} is not on this page")
            elif number in result:
                errors.append(f"chat {number} is there twice")
            else:
                result[number] = review
            continue
        field = re.fullmatch(r"(about|prompting|steering|work|restart)\s*:\s*(.+)", line, re.IGNORECASE)
        moment = re.fullmatch(r"(note|rule|routine|mistake|correction|task|style|bundled)\s+#?([0-9]{1,9})(?:\s+([a-z]+))?\s*:\s*(.+)", line, re.IGNORECASE)
        unnumbered = re.match(r"(note|rule|routine|mistake|correction|bundled|task|style)\b", line, re.IGNORECASE)
        if review is not None and re.match(r"(goal|done)\s*:", line, re.IGNORECASE):
            errors.append(f'there is no {line.split(":")[0].strip().lower()} line any more: write "{TASK_EXAMPLE}" for each message that starts a new task')
            continue
        if review is not None and re.match(r"example\s*:", line, re.IGNORECASE):
            errors.append(f'there is no example line any more: write "{STYLE_EXAMPLE}" for each message that asks for a format or style')
            continue
        if review is not None and re.fullmatch(r"bundled\s+#?([0-9]{1,9})\s*", line, re.IGNORECASE):
            errors.append(f'"{snippet(line, 60)}" must say whether Claude missed part of it, such as "{BUNDLED_EXAMPLE}"')
            continue
        if review is not None and unnumbered and not moment:
            example = {"note": "note 12 prompt: ...", "correction": "correction 12: clear", "bundled": BUNDLED_EXAMPLE, "task": TASK_EXAMPLE, "style": STYLE_EXAMPLE}.get(
                unnumbered[1].lower(), f"{unnumbered[1].lower()} 12: ...")
            errors.append(f'"{snippet(line, 60)}" needs the number of its message, such as "{example}"')
            continue
        if review is None or not (field or moment):
            errors.append(f'"{snippet(line, 60)}" is not a line from the review guide')
        elif field:
            name, value = field[1].lower(), field[2]
            if name == "about":
                review["about"] = snippet(value, LABEL_LIMIT)
            elif name == "work":
                if value.strip().lower() in WORK:
                    review["work"] = value.strip().lower()
                else:
                    errors.append(f"work must be {' or '.join(WORK)}")
            elif name in ASKS:
                if value.strip().lower() in ASKS[name]:
                    review[name] = value.strip().lower()
                else:
                    errors.append(f"{name} must be {', '.join(ASKS[name])}")
            elif value.strip().lower() in RATINGS:
                review[name] = RATINGS[value.strip().lower()]
            else:
                errors.append(f"{name} must be {', '.join(RATINGS)}")
        elif chat:
            kind, number, topic = moment[1].lower(), int(moment[2]), (moment[3] or "").lower()
            turn = next((item.turn.id for item in chat.items if item.number == number), None)
            if turn is None:
                errors.append(f"message {number} is not in chat {chat.number}")
            elif kind in REPEATS:
                review[kind].append({"turn": turn, "label": snippet(moment[4], LABEL_LIMIT)})
            elif kind == "bundled":
                answer = MISSED.fullmatch(moment[4].strip())
                if answer:
                    review["bundled"].append({"turn": turn, "missed": answer[1].lower() == "yes"})
                else:
                    errors.append(f'bundled {number} must say whether Claude missed part of it, such as "{BUNDLED_EXAMPLE}"')
            elif kind == "task":
                answer = TASK.fullmatch(moment[4].strip())
                said = {answer[1].lower(): answer[2].lower(), answer[3].lower(): answer[4].lower()} if answer else {}
                if set(said) == {"goal", "done"}:
                    review["tasks"].append({"turn": turn, "goal": said["goal"] == "yes", "done": said["done"] == "yes"})
                else:
                    errors.append(f'task {number} must say goal and done, such as "{TASK_EXAMPLE}"')
            elif kind == "style":
                answer = STYLE.fullmatch(moment[4].strip())
                if answer:
                    review["styles"].append({"turn": turn, "example": answer[1].lower() == "yes"})
                else:
                    errors.append(f'style {number} must say whether an example was given, such as "{STYLE_EXAMPLE}"')
            elif kind == "correction":
                quality = moment[4].strip().lower()
                if quality in CORRECTION:
                    review["corrections"].append({"turn": turn, "clear": quality == "clear"})
                else:
                    errors.append(f"correction {number} must be {' or '.join(CORRECTION)}")
            elif topic not in TOPICS:
                errors.append(f"note {number}: the topic must be one of {', '.join(TOPICS)}")
            else:
                review["notes"].append({"turn": turn, "topic": topic, "happened": snippet(moment[4], NOTE_LIMIT)})
    for number in wanted:
        errors += _missing(number, result.get(number))
    if errors:
        raise CoachError("Nothing was saved. Fix these and send the whole page again:\n- " + "\n- ".join(errors[:30]))
    return {wanted[number].key: review for number, review in result.items()}


def _missing(number: int, review: Review | None) -> list[str]:
    if review is None:
        return [f"chat {number} is missing"]
    errors = [] if review["about"] else [f"chat {number} needs an about line"]
    for ask in ASKS:
        if ask not in review:
            errors.append(f"chat {number} needs {'an' if ask[0] in 'aeiou' else 'a'} {ask} line")
    for kind in ("corrections", "bundled", "tasks", "styles"):
        turns = [entry["turn"] if isinstance(entry, dict) else entry for entry in review[kind]]
        if len(turns) != len(set(turns)):
            errors.append(f"chat {number} marks the same message as {kind if kind == 'bundled' else kind[:-1]} twice")
    if "work" not in review:
        errors.append(f"chat {number} needs a work line")
    for rating, topic in RATED.items():
        if rating not in review:
            errors.append(f"chat {number} needs a {rating} line")
        elif review[rating] < RATINGS["advanced"] and not any(topic in (note["topic"], "steering") for note in review["notes"]):
            # Trouble along the way can have any cause, so any note explains a steering rating.
            errors.append(f'chat {number}: {rating} is below advanced, so add a {"" if topic == "steering" else f"{topic} "}note that shows why')
    if len(review["notes"]) > MAX_NOTES:
        errors.append(f"chat {number} has more than {MAX_NOTES} notes. Keep the most useful ones")
    return errors
