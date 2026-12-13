"""Computes every number in code. Claude's decisions are only inputs."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable

from .goals import METRICS, Metric, goal_for, level_for, progress_for, round_half_up
from .judge import Item

MINUTE_MS = 60 * 1000
REPEAT_SESSIONS = 3


@dataclass(eq=False)
class Task:
    first: Item
    clear: bool | None
    corrections: list[Item] = field(default_factory=list)


@dataclass(frozen=True)
class Evidence:
    item: Item
    weight: int
    label: str | None = None


@dataclass
class Result:
    """One metric for this person and period."""
    metric: Metric
    total: int
    value: float | None
    goal: dict[str, Any]
    level: dict[str, Any] | None
    progress: dict[str, str] | None
    saving: str | None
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

    @property
    def ranked(self) -> list[Result]:
        return sorted((x for x in self.results if x.needs_work), key=lambda x: (-x.priority, -len(x.evidence)))


def tasks_from(items: list[Item], decisions: dict[str, dict[str, Any]]) -> list[Task]:
    """Splits each session into tasks, using the saved decisions."""
    tasks: list[Task] = []
    for item in items:
        decision = decisions[item.turn.id]
        if item.first or decision["start"]:
            tasks.append(Task(item, decision.get("clear")))
        if decision.get("correction"):
            tasks[-1].corrections.append(item)
    return tasks


def _percent(part: int, whole: int) -> float | None:
    return part * 100 / whole if whole else None


def _minutes(items: Iterable[Item]) -> float:
    return sum(item.turn.active_ms for item in items) / MINUTE_MS


def _over_target(value: float, target: float) -> float:
    """The share of the cost that lies beyond the target."""
    return (value - target) / value if value > target else 0


def analyse(items: list[Item], decisions: dict[str, dict[str, Any]], groups: list[dict[str, Any]],
            projects: list[dict[str, Any]], previous: dict[str, Any] | None = None) -> Analysis:
    previous = previous or {}
    tasks = tasks_from(items, decisions)
    sessions = list(dict.fromkeys(item.session for item in items))
    by_turn = {item.turn.id: item for item in items}
    asked = [task for task in tasks if task.clear is not None]
    unclear = [task for task in asked if not task.clear]
    corrections = [item for task in tasks for item in task.corrections]
    overlong = [session for session in sessions if session.auto_compactions]
    uncovered = [project["name"] for project in projects if not project["covered"]]
    repeated = []
    for group in groups:
        members = [by_turn[turn] for turn in group["turns"] if turn in by_turn]
        count = len({item.session for item in members})
        if count >= REPEAT_SESSIONS:
            repeated.append((group["label"], count, members))
    repeated.sort(key=lambda group: -group[1])
    repeated_items = [item for _, _, members in repeated for item in members]

    values: dict[str, tuple[float | None, int]] = {
        "clearPrompts": (_percent(len(asked) - len(unclear), len(asked)), len(asked)),
        "corrections": (len(corrections) / len(tasks) if tasks else None, len(tasks)),
        "overlong": (_percent(len(overlong), len(sessions)), len(sessions)),
        "repeatedInstructions": (_percent(len({item.session for item in repeated_items}), len(sessions)), len(sessions)),
        "memoryCoverage": (_percent(len(projects) - len(uncovered), len(projects)), len(projects)),
    }

    # Each message is counted on one card only: repeated instruction, then unclear first prompt, then corrections.
    claimed = set(repeated_items)
    after_unclear = [item for task in unclear for item in task.corrections if item not in claimed]
    claimed.update(after_unclear)
    other_corrections = [item for item in corrections if item not in claimed]
    avoidable = {
        "repeatedInstructions": _minutes(repeated_items),
        "clearPrompts": _minutes(after_unclear) * _over_target(100 - (100 if values["clearPrompts"][0] is None else values["clearPrompts"][0]), 30),
        "corrections": _minutes(other_corrections) * _over_target(values["corrections"][0] or 0, 1.5),
    }
    active = _minutes(items)

    evidence = {
        "clearPrompts": [Evidence(task.first, len(task.corrections)) for task in unclear],
        "corrections": [Evidence(item, len(task.corrections)) for task in tasks for item in task.corrections],
        "overlong": [Evidence(next(item for item in items if item.session is session), session.auto_compactions) for session in overlong],
        "repeatedInstructions": [Evidence(item, count, label) for label, count, members in repeated for item in members],
    }
    why = {
        "clearPrompts": f"{len(unclear)} of {len(asked)} first prompts missed what you wanted, the context or what a good result looks like.",
        "corrections": f"{len(corrections)} corrections in {len(tasks)} tasks.",
        "overlong": f"{len(overlong)} of {len(sessions)} sessions got so long that Claude had to shorten them by itself.",
        "repeatedInstructions": "; ".join(f'"{label}" in {count} sessions' for label, count, _ in repeated) + ".",
        "memoryCoverage": f"No CLAUDE.md in: {', '.join(uncovered)}.",
    }

    def result(metric: Metric) -> Result:
        value, total = values[metric.id]
        goal = goal_for(metric, value, total, (previous.get(metric.id) or {}).get("nextValue"))
        level, progress = level_for(metric, value, total), progress_for(metric, value, previous.get(metric.id))
        if not goal["enough"] or goal["met"]:
            return Result(metric, total, value, goal, level, progress, None, "", [], 0)
        cost = avoidable.get(metric.id, 0)
        if metric.saving == "setup":
            saving, impact = "Setup", 0.02
        else:
            impact = cost * 0.5 / active if active else 0
            if metric.saving == "usage":
                saving = "Saves usage (not estimated yet)"
            else:
                # About half of the cost is avoidable, shown as a range because it is an estimate.
                saving = f"{round_half_up(cost * 0.25)}–{round_half_up(cost * 0.75)} min" if cost >= 1 else "Under 1 min"
        strongest = sorted(evidence.get(metric.id, []), key=lambda x: (-x.weight, -x.item.turn.at))
        return Result(metric, total, value, goal, level, progress, saving, why[metric.id], strongest, impact * metric.confidence * metric.ease)

    return Analysis([result(metric) for metric in METRICS], {
        "sessions": len(sessions), "tasks": len(tasks), "messages": len(items), "corrections": len(corrections), "activeMinutes": round_half_up(active),
    })
