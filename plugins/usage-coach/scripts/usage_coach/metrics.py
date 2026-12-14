"""Turns the logs and Claude's reviews into numbers, levels and a ranked list. All of it is worked out in code."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Callable, Iterable

from .goals import CHATS, LEVEL, LEVELS, METRICS, Metric, goal_for, level_for, progress_for, round_half_up
from .logs import Session
from .review import RATED, REPEATS, Chat, Item

MINUTE_MS = 60 * 1000
HABIT_CHATS = 2


@dataclass(frozen=True)
class Evidence:
    item: Item
    happened: str


@dataclass
class Result:
    """One metric for this person and period."""
    metric: Metric
    value: float | None
    goal: dict[str, Any]
    level: dict[str, Any] | None
    progress: dict[str, str] | None
    why: str
    evidence: list[Evidence]
    priority: float

    @property
    def needs_work(self) -> bool:
        return self.goal["enough"] and not self.goal["met"]


@dataclass
class Analysis:
    results: list[Result]
    totals: dict[str, int]
    rules: list[str]  # rules typed in two or more chats

    @property
    def ranked(self) -> list[Result]:
        return sorted((x for x in self.results if x.needs_work), key=lambda x: (-x.metric.urgent, -x.priority, -len(x.evidence)))


def _one_for_each_chat_first(evidence: list[Evidence]) -> list[Evidence]:
    """The newest first, but a second example from the same chat only after one from every chat."""
    seen: dict[Session, int] = defaultdict(int)
    order = []
    for found in sorted(evidence, key=lambda x: -x.item.turn.at):
        order.append((seen[found.item.session], found))
        seen[found.item.session] += 1
    return [found for _, found in sorted(order, key=lambda x: x[0])]


def _repeated(chats: list[Chat], reviews: dict[str, dict[str, Any]], kind: str, by_turn: dict[str, Item]) -> dict[str, list[Item]]:
    """Rules or routines that came up in two or more chats, by their label."""
    names: dict[str, str] = {}
    found: dict[str, list[Item]] = defaultdict(list)
    for chat in chats:
        for entry in reviews[chat.key][kind]:
            label = entry["label"].rstrip(".").casefold()
            names.setdefault(label, entry["label"].rstrip("."))
            found[label].append(by_turn[entry["turn"]])
    repeated = {names[label]: items for label, items in found.items() if len({item.session for item in items}) >= HABIT_CHATS}
    return dict(sorted(repeated.items(), key=lambda pair: -len({item.session for item in pair[1]})))


def analyse(chats: list[Chat], reviews: dict[str, dict[str, Any]], projects: list[dict[str, Any]], previous: dict[str, Any] | None = None,
            rules: Iterable[dict[str, Any]] = ()) -> Analysis:
    """`previous` holds last month's number and target for each metric, if there was one. `rules` are the allow rules in the settings."""
    previous = previous or {}
    by_turn = {item.turn.id: item for chat in chats for item in chat.items}
    sessions = list(dict.fromkeys(chat.session for chat in chats))
    total = len(sessions)
    uncovered = {project["folder"]: project["name"] for project in projects if not project["covered"]}
    overlong = [session for session in sessions if session.auto_compactions > 0]
    rules = list(rules)
    too_wide = [rule for rule in rules if rule["tooWide"]]
    repeated = {kind: _repeated(chats, reviews, kind, by_turn) for kind in REPEATS}

    def ratings(topic: str) -> list[float]:
        """One rating for each chat. A chat that was read in parts gets the average of its parts."""
        name = next(rating for rating, of in RATED.items() if of == topic)
        parts: dict[Session, list[int]] = defaultdict(list)
        for chat in chats:
            parts[chat.session].append(reviews[chat.key][name])
        return [sum(values) / len(values) for values in parts.values()]

    def evidence_for(metric: Metric) -> list[Evidence]:
        if metric.topic in repeated:
            return [Evidence(item, f'You asked for this in {len({x.session for x in items})} chats: "{label}".') for label, items in repeated[metric.topic].items() for item in items]
        if metric.topic:
            def notes(fits: Callable[[dict[str, Any], dict[str, Any]], bool]) -> list[Evidence]:
                return [Evidence(by_turn[note["turn"]], note["happened"]) for chat in chats for note in reviews[chat.key]["notes"] if fits(reviews[chat.key], note)]

            own = notes(lambda review, note: note["topic"] == metric.topic)
            # Trouble along the way may be explained by notes on other topics only.
            return own or (notes(lambda review, note: review["steering"] < LEVELS.index("Advanced")) if metric.topic == "steering" else [])
        if metric.id == "overlong":
            return [Evidence(next(chat.items[0] for chat in chats if chat.session is session),
                             f"This chat grew to {len(session.turns)} messages, and Claude had to shorten it {session.auto_compactions} time{'' if session.auto_compactions == 1 else 's'}.") for session in overlong]
        if metric.id == "secretFiles":
            return [Evidence(by_turn[found["turn"]], f'Claude {found["happened"]} {found["file"]}.') for session in sessions for found in session.secret_files]
        if metric.id == "skipPermissions":
            return [Evidence(by_turn[turn], "Claude worked on this with all permission checks off.") for session in sessions for turn in session.unchecked_turns]
        return []

    def result(metric: Metric) -> Result:
        evidence, count = evidence_for(metric), total
        touched = len({found.item.session for found in evidence})
        share = touched / total if total else 0
        if metric.kind == LEVEL:
            rated = ratings(metric.topic)
            value: float | None = sum(rated) / total if total else None
            share = (2 - value) / 2 if value is not None else 0
            below = sum(rating < LEVELS.index("Advanced") for rating in rated)
            why = {"prompt": f"In {below} of {total} chats, a request left out something Claude needed.",
                   "steering": f"In {below} of {total} chats, it took several messages to put something right."}[metric.topic]
        elif metric.kind == CHATS:
            value = touched
            why = {"paste": f"You pasted long text in {touched} chats where Claude could open the file itself.",
                   "plan": f"In {touched} chats, bigger work started without a plan and had to change later.",
                   "check": f"In {touched} chats, you found a mistake that Claude could have found by checking its own work.",
                   }.get(metric.topic) or "; ".join(f'"{label}" in {len({item.session for item in items})} chats' for label, items in repeated[metric.topic].items()) + "."
        elif metric.id == "overlong":
            value, why = (touched * 100 / total if total else None), f"{touched} of {total} sessions got so long that Claude had to shorten them by itself."
        elif metric.id == "riskyRules":
            count, value, share = len(rules), (len(too_wide) * 100 / len(rules) if rules else 0), float(bool(too_wide))
            places: dict[str, list[str]] = defaultdict(list)
            for rule in too_wide:
                places[f'{rule["file"]} for {rule["where"]}'].append(rule["rule"])
            why = "These rules let Claude run any command without asking: " + "; ".join(f"{', '.join(found)} in {place}" for place, found in places.items()) + "."
        elif metric.id == "secretFiles":
            names = list(dict.fromkeys(found["file"] for session in sessions for found in session.secret_files))
            value, why = (touched * 100 / total if total else None), f"In {touched} of {total} sessions, Claude opened or changed a file that usually holds secrets: {', '.join(names[:5])}{' and more' if len(names) > 5 else ''}."
        elif metric.id == "skipPermissions":
            value, why = (touched * 100 / total if total else None), f"In {touched} of {total} sessions, all permission checks were off, so Claude could run anything without asking."
        else:
            count, value = len(projects), ((len(projects) - len(uncovered)) * 100 / len(projects) if projects else None)
            # A missing file is a chance to save time, not a problem that was seen, so it counts half.
            share = sum(session.project in uncovered for session in sessions) / total / 2 if total else 0
            why = f"No CLAUDE.md in: {', '.join(uncovered.values())}."
        goal = goal_for(metric, value, count, (previous.get(metric.id) or {}).get("nextValue"))
        needs_work = goal["enough"] and not goal["met"]
        return Result(metric, value, goal, level_for(metric, value, count), progress_for(metric, value, previous.get(metric.id)),
                      why if needs_work else "", _one_for_each_chat_first(evidence) if needs_work else [], share * metric.ease if needs_work else 0)

    return Analysis([result(metric) for metric in METRICS], {
        "sessions": total, "messages": len(by_turn), "projects": len({session.name for session in sessions}),
        "activeMinutes": round_half_up(sum(item.turn.active_ms for item in by_turn.values()) / MINUTE_MS),
    }, list(repeated["rule"]))
