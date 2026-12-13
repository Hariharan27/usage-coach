"""Metrics, targets, levels and progress, from requirements v4 sections 3.3, 4.1 and 4.2."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

# Raise this when a definition below changes, so months are only compared with the same definitions.
METRIC_VERSION = 1
CLOSE_POINTS = 5
EPSILON = 1e-9


@dataclass(frozen=True)
class Metric:
    id: str
    name: str
    group: str
    measure: str
    counted: str
    target: float
    saving: str  # "time", "usage" or "setup"
    source: str = "Judged by Claude"
    confidence: float = 0.6
    ease: float = 1.0
    is_percent: bool = True
    higher: bool = False  # a higher number is better
    strict: bool = False  # the target is "under", not "or less"
    direct: bool = False  # go straight to the final target
    minimum: int = 5  # instances needed before there is a number
    area: str | None = None
    practicing: float = 0


METRICS = (
    Metric("clearPrompts", "Clear first prompts", "Prompts and corrections", "First prompts that are clear",
           "Each task's first prompt is clear when it says what you want, gives the context, and says what a good result looks like. Open questions are left out.",
           70, "time", ease=0.7, higher=True, area="Prompting", practicing=35),
    Metric("corrections", "Corrections per task", "Prompts and corrections", "Average corrections in a task",
           "Messages that reject or redirect what Claude just did, divided by the number of tasks.",
           1.5, "time", ease=0.7, is_percent=False, strict=True, area="Steering", practicing=3),
    Metric("overlong", "Overlong sessions", "Long chats and wasted usage", "Sessions that hit automatic compaction",
           "Sessions where Claude had to shorten the chat by itself, divided by all sessions.",
           10, "usage", source="Counted exactly", confidence=1, ease=0.7, strict=True, area="Context", practicing=30),
    Metric("repeatedInstructions", "Repeated instructions", "Repeated work", "Sessions where a known instruction was typed again",
           "Sessions that contain an instruction you gave in 3 or more sessions, divided by all sessions.", 0, "time"),
    Metric("memoryCoverage", "CLAUDE.md coverage", "Repeated work", "Active projects with a CLAUDE.md",
           "Projects you worked in this period that have a CLAUDE.md, divided by all projects you worked in.",
           100, "setup", source="Counted exactly", confidence=1, higher=True, direct=True, minimum=1, area="Project memory", practicing=50),
)


def round_half_up(value: float) -> int:
    """Python's round() sends halves to the even number, which looks wrong in a report."""
    return math.floor(value + 0.5)


def _round(metric: Metric, value: float) -> float:
    return round_half_up(value) if metric.is_percent else round_half_up(value * 10) / 10


def _show(metric: Metric, value: float) -> str:
    return f"{_round(metric, value)}%" if metric.is_percent else f"{_round(metric, value):.1f}"


def _or_better(metric: Metric, value: float) -> str:
    return f"{_show(metric, value)} or {'more' if metric.higher else 'less'}"


def reached(metric: Metric, value: float, goal: float | None = None) -> bool:
    """Whether a value meets a goal. Only the final target can be strict."""
    goal = metric.target if goal is None else goal
    if metric.higher:
        return value >= goal - EPSILON
    return value < goal if metric.strict and goal == metric.target else value <= goal + EPSILON


def final_label(metric: Metric) -> str:
    if metric.strict:
        return f"Under {_show(metric, metric.target)}"
    if metric.target == (100 if metric.higher else 0):
        return _show(metric, metric.target)
    return _or_better(metric, metric.target)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def goal_for(metric: Metric, value: float | None, total: int, previous: Any = None) -> dict[str, Any]:
    """Current number, next month's target and the final target.

    `total` is how many instances stand behind the value. `previous` is the target set last month.
    """
    target = final_label(metric)
    if value is None or total < metric.minimum:
        return {"enough": False, "now": "Not enough data yet", "next": None, "nextValue": None, "target": target, "met": False}
    if not _is_number(value) or value < 0 or (metric.is_percent and value > 100):
        raise ValueError(f"Invalid value for {metric.id}")

    def result(next_value: float, label: str | None = None, met: bool = False) -> dict[str, Any]:
        label = label or (target if next_value == metric.target else _or_better(metric, next_value))
        return {"enough": True, "now": _show(metric, value), "next": label, "nextValue": next_value, "target": target, "met": met}

    if reached(metric, value):
        return result(metric.target, "Keep it", True)
    # A missed target stays the same for another month. It never gets easier.
    if _is_number(previous) and not reached(metric, value, previous):
        return result(previous)
    start = _round(metric, value)
    small_gap = 10 if metric.is_percent else metric.target * 0.2
    if metric.direct or abs(start - metric.target) <= small_gap + EPSILON:
        return result(metric.target)
    middle = (start + metric.target) / 2
    if not metric.is_percent:
        return result(math.floor(middle * 10 + EPSILON) / 10)
    return result(math.ceil(middle) if metric.higher else math.floor(middle))


def level_for(metric: Metric, value: float | None, total: int) -> dict[str, Any] | None:
    """Basic, Practicing or Advanced for one area. Never combined into an overall level."""
    if not metric.area or value is None or total < metric.minimum:
        return None
    name = "Advanced" if reached(metric, value) else "Practicing" if reached(metric, value, metric.practicing) else "Basic"
    close_to = None
    if metric.is_percent and not (metric.higher and value == 100):
        if abs(value - metric.target) <= CLOSE_POINTS:
            close_to = "Practicing" if name == "Advanced" else "Advanced"
        elif abs(value - metric.practicing) <= CLOSE_POINTS:
            close_to = "Practicing" if name == "Basic" else "Basic"
    return {"area": metric.area, "name": name, "closeTo": close_to}


def progress_for(metric: Metric, value: float | None, previous: Any) -> dict[str, str] | None:
    """How this month compares with last month's number and target."""
    if value is None or not isinstance(previous, dict) or not _is_number(previous.get("value")) or not _is_number(previous.get("nextValue")):
        return None
    before, goal = previous["value"], previous["nextValue"]
    gain = (1 if metric.higher else -1) * (_round(metric, value) - _round(metric, before))
    margin = (5 if metric.is_percent else 0.2) + EPSILON
    status = "Target met" if reached(metric, value, goal) else "Improved" if gain > margin else "Slipped" if gain < -margin else "No change yet"
    label = final_label(metric) if goal == metric.target else _or_better(metric, goal)
    return {"name": metric.name, "change": f"{_show(metric, before)} to {_show(metric, value)}", "target": label, "status": status}
