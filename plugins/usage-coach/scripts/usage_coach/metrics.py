"""Turns the logs and Claude's reviews into numbers, levels and a ranked list. All of it is worked out in code."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Callable

from .activity import SUBAGENTS, is_top_model
from .goals import CHATS, LEVEL, LEVELS, METRICS, SHARE, Metric, goal_for, level_for, progress_for, round_half_up
from .logs import Session
from .review import RATED, REPEATS, Chat, Item
from .setup import MAX_LINES, MCP, Setup, is_connector

MINUTE_MS = 60 * 1000
HABIT_CHATS = 2
SETUP_SHARE = 0.1  # no chat shows what a setup problem costs, so it gets a small fixed weight
MAX_NAMES = 5
QUICK_MESSAGES = 3
QUICK_FILES = 2
WRONG_TURNS = ("steering", "loop", "plan")  # notes about work that went the wrong way while the person could still stop it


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
        return self.goal["enough"] and not self.goal["met"] and not self.metric.trend


@dataclass
class Analysis:
    results: list[Result]
    totals: dict[str, int]
    rules: list[str]  # rules typed in two or more chats

    @property
    def ranked(self) -> list[Result]:
        return sorted((x for x in self.results if x.needs_work and not x.metric.supports), key=lambda x: (-x.metric.urgent, -x.priority, -len(x.evidence)))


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


def _listed(names: list[str]) -> str:
    return ", ".join(names[:MAX_NAMES]) + (" and more" if len(names) > MAX_NAMES else "")


def _count(sessions: list[Session], projects: list[dict[str, Any]], setup: Setup) -> dict[str, tuple[int, float | None, float, str]]:
    """Every metric that needs no judgement: how many things were looked at, the percentage, the share of chats it touches, and why."""
    total = len(sessions)

    def percent(part: float, whole: float) -> float | None:
        return part * 100 / whole if whole else None

    def in_sessions(found: list[Session], why: str) -> tuple[int, float | None, float, str]:
        return total, percent(len(found), total), len(found) / total if total else 0, f"In {len(found)} of {total} sessions, {why}"

    secret = [session for session in sessions if session.secret_files]
    names = list(dict.fromkeys(found["file"] for session in secret for found in session.secret_files))

    too_wide: dict[str, list[str]] = defaultdict(list)
    for rule in setup.rules:
        if rule["tooWide"]:
            too_wide[f'{rule["file"]} for {rule["where"]}'].append(rule["rule"])

    used = {(key, folder) for session in sessions for key in session.servers for folder in (session.project, None)}
    unused = [server for server in setup.servers if (server["key"], server["folder"]) not in used]

    unhealthy = []
    for file in setup.memory_files:
        problems = ([f"has {file['lines']} lines"] if file["lines"] > MAX_LINES else []) + ([f'repeats "{file["repeated"][0]}"'] if file["repeated"] else [])
        if problems:
            unhealthy.append(f"{file['file']} for {file['where']} {' and '.join(problems)}")

    own_servers = {server["key"] for server in setup.servers}
    features = {*setup.features, *(feature for session in sessions for feature in session.features)}
    if any(key in own_servers or is_connector(key) for session in sessions for key in session.servers):
        features.add(MCP)
    tried, untried = [x for x in setup.applies if x in features], [x for x in setup.applies if x not in features]

    uncovered = {project["folder"]: project["name"] for project in projects if not project["covered"]}
    sent, cached = sum(session.tokens_sent for session in sessions), sum(session.tokens_cached for session in sessions)
    return {
        "messagesPerChat": (total, sum(len(session.turns) for session in sessions) / total if total else None, 0, ""),
        "overlong": in_sessions([x for x in sessions if x.auto_compactions], "the chat got so long that Claude had to shorten it by itself."),
        "coldRestarts": in_sessions([x for x in sessions if x.cold_restarts], "you went on after a break of more than an hour, and Claude had to read the whole chat again."),
        "cacheBreaks": in_sessions([x for x in sessions if x.cache_breaks], "the model was changed partway, and Claude had to read the whole chat again."),
        "cacheEfficiency": (sum(session.requests for session in sessions), percent(cached, sent), 0, "Claude had to read more of your chats again than it should."),
        "unusedServers": (len(setup.servers), percent(len(unused), len(setup.servers)) or 0, SETUP_SHARE,
                          f"No chat in this period used: {_listed([server['name'] + ' (' + server['where'] + ')' for server in unused])}."),
        "memoryCoverage": (len(projects), percent(len(projects) - len(uncovered), len(projects)),
                           # A missing file is a chance to save time, not a problem that was seen, so it counts half.
                           sum(session.project in uncovered for session in sessions) / total / 2 if total else 0, f"No CLAUDE.md in: {', '.join(uncovered.values())}."),
        "memoryHealth": (len(setup.memory_files), percent(len(unhealthy), len(setup.memory_files)), SETUP_SHARE, f"{'; '.join(unhealthy)}."),
        "powerFeatures": (len(setup.applies), percent(len(tried), len(setup.applies)), SETUP_SHARE,
                          f"You used {len(tried)} of {len(setup.applies)}: {', '.join(tried) or 'none'}. Not used yet: {', '.join(untried)}."),
        "subagentUse": in_sessions([x for x in sessions if SUBAGENTS in x.features], "Claude started a subagent."),
        "riskyRules": (len(setup.rules), percent(sum(map(len, too_wide.values())), len(setup.rules)) or 0, 1,
                       "These rules let Claude run any command without asking: " + "; ".join(f"{', '.join(found)} in {place}" for place, found in too_wide.items()) + "."),
        "secretFiles": in_sessions(secret, f"Claude opened or changed a file that usually holds secrets: {_listed(names)}."),
        "skipPermissions": in_sessions([x for x in sessions if x.unchecked_turns], "all permission checks were off, so Claude could run anything without asking."),
    }


def analyse(chats: list[Chat], reviews: dict[str, dict[str, Any]], projects: list[dict[str, Any]], previous: dict[str, Any] | None = None,
            setup: Setup | None = None) -> Analysis:
    """`previous` holds last month's number and target for each metric, if there was one. `setup` is how Claude Code is set up."""
    previous = previous or {}
    by_turn = {item.turn.id: item for chat in chats for item in chat.items}
    sessions = list(dict.fromkeys(chat.session for chat in chats))
    total = len(sessions)
    uncovered = {project["folder"]: project["name"] for project in projects if not project["covered"]}
    counted = _count(sessions, projects, setup or Setup())
    repeated = {kind: _repeated(chats, reviews, kind, by_turn) for kind in REPEATS}

    wrong: dict[Session, list[Evidence]] = defaultdict(list)
    for chat in chats:
        for note in reviews[chat.key]["notes"]:
            if note["topic"] in WRONG_TURNS:
                wrong[chat.session].append(Evidence(by_turn[note["turn"]], note["happened"]))
    # Stopping Claude is a wrong turn too. Reviews often have no note about it, because the stop put it right at once.
    stopped = {session for session in sessions if any(turn.interrupted for turn in session.turns)}
    unstopped = [session for session in wrong if session not in stopped]
    demanding = {chat.session for chat in chats if reviews[chat.key]["work"] != "simple"}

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

            # A long loop is also a correction that took too long.
            topics = ("steering", "loop") if metric.topic == "steering" else (metric.topic,)
            own = notes(lambda review, note: note["topic"] in topics)
            # Trouble along the way may be explained by notes on other topics only.
            return own or (notes(lambda review, note: review["steering"] < LEVELS.index("Advanced")) if metric.topic == "steering" else [])
        if metric.id == "earlyStops":
            return [found for session in unstopped for found in wrong[session]]
        if metric.id == "modelFit":
            return [Evidence(chat.items[0], f'Quick, simple work, done by {" and ".join(chat.session.models)}.') for chat in chats
                    if chat.session not in demanding and chat.session.models and all(map(is_top_model, chat.session.models))
                    and len(chat.session.turns) <= QUICK_MESSAGES and chat.session.files_changed <= QUICK_FILES]
        if metric.id == "overlong":
            return [Evidence(next(chat.items[0] for chat in chats if chat.session is session),
                             f"This chat grew to {len(session.turns)} messages, and Claude had to shorten it {session.auto_compactions} time{'' if session.auto_compactions == 1 else 's'}.") for session in sessions if session.auto_compactions]
        if metric.id == "secretFiles":
            return [Evidence(by_turn[found["turn"]], f'Claude {found["happened"]} {found["file"]}.') for session in sessions for found in session.secret_files]
        if metric.id == "skipPermissions":
            return [Evidence(by_turn[turn], "Claude worked on this with all permission checks off.") for session in sessions for turn in session.unchecked_turns]
        if metric.id == "coldRestarts":
            return [Evidence(by_turn[turn], "You went on after a break of more than an hour, so Claude had to read the whole chat again.") for session in sessions for turn in session.cold_restarts]
        if metric.id == "cacheBreaks":
            return [Evidence(by_turn[found["turn"]], f'The model changed from {found["before"]} to {found["after"]}, so Claude had to read the whole chat again.') for session in sessions for found in session.cache_breaks]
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
                   "loop": f"In {touched} chats, one request took 3 or more corrections.",
                   None: f"In {touched} chats, the work was quick and simple, but a top model did it.",
                   "check": f"In {touched} chats, you found a mistake that Claude could have found by checking its own work.",
                   }.get(metric.topic) or "; ".join(f'"{label}" in {len({item.session for item in items})} chats' for label, items in repeated[metric.topic].items()) + "."
        elif metric.kind == SHARE:
            count = len(stopped) + len(unstopped)
            value = len(stopped) * 100 / count if count else None
            why = f"In {len(unstopped)} of the {count} chats with a wrong turn, you let Claude finish before you corrected it."
        else:
            count, value, share, why = counted[metric.id]
        goal = goal_for(metric, value, count, (previous.get(metric.id) or {}).get("nextValue"))
        needs_work = goal["enough"] and not goal["met"] and not metric.trend
        return Result(metric, value, goal, level_for(metric, value, count), progress_for(metric, value if goal["enough"] else None, previous.get(metric.id)),
                      why if needs_work else "", _one_for_each_chat_first(evidence) if needs_work else [], share * metric.ease if needs_work else 0)

    return Analysis([result(metric) for metric in METRICS], {
        "sessions": total, "messages": len(by_turn), "projects": len({session.name for session in sessions}),
        "activeMinutes": round_half_up(sum(item.turn.active_ms for item in by_turn.values()) / MINUTE_MS),
    }, list(repeated["rule"]))
