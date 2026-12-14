"""Metrics, targets, levels and progress, from requirements v4 sections 2.6, 3.3, 4.1 and 4.2."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

# Raise this when a definition below changes, so months are only compared with the same definitions.
METRIC_VERSION = 2
LEVELS = ("Basic", "Practicing", "Advanced")
CLOSE_POINTS = 5
CLOSE_RATING = 0.2
EPSILON = 1e-9
CLOSE_SHARE = 10
CLOSE_TREND = 0.1
PERCENT, LEVEL, CHATS, SHARE, AVERAGE = "percent", "level", "chats", "share", "average"


@dataclass(frozen=True)
class Metric:
    """`percent` and `average` are counted by code. `level`, `chats` and `share` come from Claude's review of each chat, so
    they show no exact score. An `average` only shows a trend: it has no target, because fewer is not always better."""
    id: str
    name: str
    group: str
    measure: str
    counted: str
    kind: str
    saving: str
    target: float = 1  # for `chats`: once is an accident, twice is a habit
    topic: str | None = None  # the notes or repeats in a review that belong here
    ease: float = 1.0  # 1 when one fix lasts, less when a habit has to change
    higher: bool = False  # a higher number is better
    strict: bool = False  # the target is "under" or "over", so reaching it exactly is not enough
    direct: bool = False  # go straight to the final target
    minimum: int = 5  # instances needed before there is a number
    area: str | None = None
    practicing: float = 0
    whole: bool = False  # counts whole features, so next month's target is one more feature, not half of one
    supports: str = ""  # the metrics that hold the advice; this one only shows whether they work
    mixed: bool = False  # Claude's review, put together with something counted in the logs
    urgent: int = 0  # safety comes before every saving, the highest first

    @property
    def source(self) -> str:
        if self.exact:
            return "Counted exactly"
        return "Claude's review of each chat" + (", together with what your logs show" if self.mixed else "")

    @property
    def exact(self) -> bool:
        return self.kind in (PERCENT, AVERAGE)

    @property
    def trend(self) -> bool:
        return self.kind == AVERAGE


# The report's groups, in the order it shows them. They only arrange the page: no number depends on them.
PROMPT = "Prompt: how you ask and steer"
CONTEXT = "Context: what Claude carries in the chat"
SETUP = "Setup: features and model"
SAFETY = "Safety"
GROUPS = (PROMPT, CONTEXT, SETUP, SAFETY)


def _level(id: str, name: str, measure: str, counted: str, area: str, topic: str) -> Metric:
    return Metric(id, name, PROMPT, measure, counted, LEVEL, "Saves time", target=2, topic=topic, ease=0.7, higher=True, area=area, practicing=1)


METRICS = (
    _level("clearPrompts", "Clear prompts", "How often Claude had what it needed the first time",
           "Claude reads each chat and rates how well it was briefed. The level is the average of all your chats.", "Prompting", "prompt"),
    _level("corrections", "Corrections", "How quickly problems were put right",
           "Claude reads each chat and rates how quickly wrong turns were fixed. The level is the average of all your chats.", "Steering", "steering"),
    Metric("longLoops", "Long loops", PROMPT, "Chats where one request took 3 or more corrections",
           "Chats with at least one such moment in Claude's review.", CHATS, "Saves time", topic="loop", supports="Corrections"),
    Metric("earlyStops", "Early stops", PROMPT, "Chats with a wrong turn where you stopped Claude early",
           "Chats where you stopped Claude while it was working, out of all chats where you stopped it or Claude's review found a wrong turn.", SHARE, "Saves time",
           target=50, higher=True, supports="Corrections", mixed=True),
    Metric("messagesPerChat", "Messages per chat", PROMPT, "Average messages you sent in a chat",
           "All messages you typed, divided by all chats. It only shows a trend: a long chat can be good work.", AVERAGE, "Trend only"),
    Metric("overlong", "Overlong sessions", CONTEXT, "Sessions that hit automatic compaction",
           "Sessions where Claude had to shorten the chat by itself, divided by all sessions.", PERCENT, "Saves usage",
           target=10, ease=0.7, strict=True, area="Context", practicing=30),
    Metric("coldRestarts", "Cold restarts", CONTEXT, "Sessions resumed after the cache expired",
           "Sessions where you went on after a break of more than an hour and Claude had to read most of the chat again, divided by all sessions.", PERCENT, "Saves usage",
           target=0, ease=0.7),
    Metric("cacheBreaks", "Cache breaks", CONTEXT, "Sessions where a model switch reset the cache",
           "Sessions where the model was changed partway and Claude had to read most of the chat again, divided by all sessions.", PERCENT, "Saves usage",
           target=0, ease=0.7),
    Metric("cacheEfficiency", "Cache efficiency", CONTEXT, "Input read from the cache",
           "Tokens read from the cache, divided by all tokens sent to Claude in your chats. Subagents are not included.", PERCENT, "Saves usage",
           target=90, higher=True, supports="Cold restarts and Cache breaks"),
    Metric("unusedServers", "Unused MCP servers", CONTEXT, "Connected servers never used",
           "MCP servers you set up on this computer that no chat used, divided by all you set up. Connectors from your Claude account and plugins are not counted.", PERCENT, "Setup",
           target=0, direct=True, minimum=0),
    Metric("pastedBulk", "Long pasted text", CONTEXT, "Chats where a long text was pasted instead of opening the file",
           "Chats with at least one such moment in Claude's review.", CHATS, "Saves usage", topic="paste"),
    Metric("planning", "Big work without a plan", PROMPT, "Chats where bigger work had to change because it started without a plan",
           "Chats with at least one such moment in Claude's review.", CHATS, "Saves time", topic="plan", ease=0.7),
    Metric("checking", "Mistakes you had to find", PROMPT, "Chats where you found a mistake Claude could have found itself",
           "Chats with at least one such moment in Claude's review.", CHATS, "Saves time", topic="check", ease=0.7),
    Metric("repeatedInstructions", "Repeated instructions", CONTEXT, "Chats where you typed a rule you also gave in another chat",
           "Chats that contain a rule you gave in 2 or more chats.", CHATS, "Saves time", topic="rule"),
    Metric("pastedProcedures", "Repeated steps", SETUP, "Chats where you asked for the same steps as in another chat",
           "Chats that contain a set of steps you asked for in 2 or more chats.", CHATS, "Saves time", topic="routine"),
    Metric("memoryCoverage", "CLAUDE.md coverage", CONTEXT, "Active projects with a CLAUDE.md",
           "Projects you worked in this period that have a CLAUDE.md, divided by all projects you worked in.", PERCENT, "Setup",
           target=100, higher=True, direct=True, minimum=1, area="Project memory", practicing=50),
    Metric("memoryHealth", "CLAUDE.md health", CONTEXT, "CLAUDE.md files that are too long or repeat lines",
           "CLAUDE.md files with more than 200 lines, or with the same rule twice, divided by all your CLAUDE.md files.", PERCENT, "Setup",
           target=0, direct=True, minimum=1),
    Metric("powerFeatures", "Power features used", SETUP, "Power features used, out of those that apply",
           "How many of these you used: plan mode, CLAUDE.md, skills, hooks, subagents, worktrees, MCP servers, allow rules, /compact and headless runs. Worktrees count only if you use git.",
           PERCENT, "Setup", target=200 / 3, higher=True, whole=True, area="Features", practicing=100 / 3),
    Metric("subagentUse", "Subagent use", CONTEXT, "Sessions that used a subagent",
           "Sessions where Claude started a subagent, divided by all sessions. Using one once is enough.", PERCENT, "Setup",
           target=0, higher=True, strict=True, direct=True, supports="Power features used"),
    Metric("modelFit", "Model fit", SETUP, "Chats with only quick, simple work on a top model",
           "Chats with 3 messages or fewer and 2 changed files or fewer, where every answer came from an Opus, Fable or Mythos model and Claude's review calls the work simple.",
           CHATS, "Saves usage", ease=0.7, mixed=True),
    Metric("riskyRules", "Risky allow rules", SAFETY, "Allow rules that are too wide",
           "Allow rules that let Claude run any shell command without asking, such as Bash(*), divided by all allow rules in your own settings and the projects you worked in.",
           PERCENT, "Safety", target=0, direct=True, minimum=0, urgent=2),
    Metric("secretFiles", "Secret files touched", SAFETY, "Sessions that opened a secret file",
           "Sessions where Claude showed or changed a key, password or .env file, divided by all sessions. Listing or copying one doesn't count, and a file opened inside a script can be missed.",
           PERCENT, "Safety", target=0, direct=True, minimum=1, urgent=1),
    Metric("skipPermissions", "Skip-permissions mode", SAFETY, "Sessions with permission checks off",
           "Sessions with a message sent in the mode that turns all permission checks off, divided by all sessions. Auto mode and accept-edits mode don't count.",
           PERCENT, "Safety", target=0, direct=True, minimum=1, urgent=3),
)
TOPICS = tuple(metric.topic for metric in METRICS if metric.topic and metric.topic not in ("rule", "routine"))


def round_half_up(value: float) -> int:
    """Python's round() sends halves to the even number, which looks wrong in a report."""
    return math.floor(value + 0.5)


def _whole(metric: Metric, value: float) -> int:
    """An average exactly between two levels counts as the lower one: Advanced means more than half of the way there."""
    if metric.kind == LEVEL:
        return math.ceil(value - 0.5 - EPSILON)
    # Something that was seen never rounds down to "0%".
    if 0 < value < 1:
        return 1
    whole = round_half_up(value)
    # Just below a target never looks like the target.
    return whole - 1 if metric.higher and value < metric.target - EPSILON and whole >= metric.target else whole


def _show(metric: Metric, value: float) -> str:
    if metric.kind == AVERAGE:
        average = f"{value:.1f}".removesuffix(".0")
        return f"{average} message{'' if average == '1' else 's'}"
    if metric.kind == SHARE:
        return "Half or more" if reached(metric, value) else "Under half" if value else "None"
    whole = _whole(metric, value)
    if metric.kind == LEVEL:
        return LEVELS[whole]
    return f"{whole}%" if metric.kind == PERCENT else f"{whole} chat{'' if whole == 1 else 's'}"


def _or_better(metric: Metric, value: float) -> str:
    if metric.kind == LEVEL:
        return _show(metric, value)
    return f"{_show(metric, value)} or {'more' if metric.higher else 'less'}"


def reached(metric: Metric, value: float, goal: float | None = None) -> bool:
    """Whether a value meets a goal. Only the final target can be strict."""
    goal = metric.target if goal is None else goal
    if metric.kind == LEVEL:
        return _whole(metric, value) >= goal
    if metric.strict and goal == metric.target:
        return value > goal if metric.higher else value < goal
    return value >= goal - EPSILON if metric.higher else value <= goal + EPSILON


def final_label(metric: Metric) -> str:
    if metric.kind == CHATS:
        return "1 chat or fewer"  # once is an accident, twice is a habit
    if metric.trend:
        return "Trend only"
    if metric.kind == SHARE:
        return _show(metric, metric.target)
    if metric.strict:
        return f"{'Over' if metric.higher else 'Under'} {_show(metric, metric.target)}"
    if metric.target == (100 if metric.higher else 0):
        return _show(metric, metric.target)
    return _or_better(metric, metric.target)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def goal_for(metric: Metric, value: float | None, total: int, previous: Any = None) -> dict[str, Any]:
    """Where the person is now, next month's target and the final target.

    `total` is how many instances stand behind the value. `previous` is the target set last month.
    """
    target = final_label(metric)
    if value is None or total < metric.minimum:
        return {"enough": False, "now": "Not enough data yet", "next": None, "nextValue": None, "target": target, "met": False}
    highest = {PERCENT: 100, SHARE: 100, LEVEL: 2, CHATS: total, AVERAGE: math.inf}[metric.kind]
    if not _is_number(value) or not 0 <= value <= highest:
        raise ValueError(f"Invalid value for {metric.id}")
    now = _show(metric, value)
    if metric.kind == CHATS:
        now = f"In {round_half_up(value)} of {total} chats" if value else "Not seen"
    if metric.kind == SHARE:
        now = f"In {round_half_up(value * total / 100)} of {total} chats"
    if metric.trend:
        return {"enough": True, "now": now, "next": "No target", "nextValue": None, "target": target, "met": False}

    def result(next_value: float, label: str | None = None, met: bool = False) -> dict[str, Any]:
        label = label or (target if next_value == metric.target else _or_better(metric, next_value))
        return {"enough": True, "now": now, "next": label, "nextValue": next_value, "target": target, "met": met}

    if reached(metric, value):
        return result(metric.target, "Keep it", True)
    if metric.kind == LEVEL:
        return result(_whole(metric, value) + 1)
    if metric.kind in (CHATS, SHARE):
        return result(metric.target)
    # A missed target stays the same for another month. It never gets easier.
    if _is_number(previous) and not reached(metric, value, previous):
        return result(previous)
    if metric.whole:
        needed = math.ceil(metric.target * total / 100 - EPSILON)
        step = math.ceil((round_half_up(value * total / 100) + needed) / 2)
        return result(metric.target if step >= needed else step * 100 / total)
    start = round_half_up(value)
    if metric.direct or abs(start - metric.target) <= 10:
        return result(metric.target)
    middle = (start + metric.target) / 2
    return result(math.ceil(middle) if metric.higher else math.floor(middle))


def level_for(metric: Metric, value: float | None, total: int) -> dict[str, Any] | None:
    """Basic, Practicing or Advanced for one area. Never combined into an overall level."""
    if not metric.area or value is None or total < metric.minimum:
        return None
    name = "Advanced" if reached(metric, value) else "Practicing" if reached(metric, value, metric.practicing) else "Basic"
    # A rating changes level halfway between two levels, and a percentage on its threshold.
    edges, close = ((1.5, 0.5), CLOSE_RATING) if metric.kind == LEVEL else ((metric.target, metric.practicing), CLOSE_POINTS)
    close_to = None
    if metric.kind == LEVEL or not (metric.higher and value == 100):
        if abs(value - edges[0]) <= close + EPSILON:
            close_to = "Practicing" if name == "Advanced" else "Advanced"
        elif abs(value - edges[1]) <= close + EPSILON:
            close_to = "Practicing" if name == "Basic" else "Basic"
    return {"area": metric.area, "name": name, "closeTo": close_to}


def progress_for(metric: Metric, value: float | None, previous: Any) -> dict[str, str] | None:
    """How this month compares with last month's number and target."""
    if value is None or not isinstance(previous, dict) or not _is_number(previous.get("value")):
        return None
    if metric.trend:
        before = previous["value"]
        change = value - before
        status = "About the same" if abs(change) <= before * CLOSE_TREND else "Up" if change > 0 else "Down"
        return {"name": metric.name, "change": f"{_show(metric, before)} to {_show(metric, value)}", "target": "", "status": status}
    if not _is_number(previous.get("nextValue")):
        return None
    before, goal = previous["value"], previous["nextValue"]
    gain = (1 if metric.higher else -1) * (_whole(metric, value) - _whole(metric, before))
    margin = {PERCENT: CLOSE_POINTS, SHARE: CLOSE_SHARE}.get(metric.kind, 0)
    status = "Target met" if reached(metric, value, goal) else "Improved" if gain > margin else "Slipped" if gain < -margin else "No change yet"
    label = final_label(metric) if goal == metric.target else _or_better(metric, goal)
    return {"name": metric.name, "change": f"{_show(metric, before)} to {_show(metric, value)}", "target": label, "status": status}
