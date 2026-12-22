"""/usage-coach:dora: finds the git projects the person worked in, and turns each project's readings into its report section.

Each project is measured on its own, by its own answers, so there is no total across projects.
"""
from __future__ import annotations

import os
import time
from typing import Any, Iterable

from . import github
from .delivery import DAY_SECONDS, DELIVERY_DAYS, SPLIT_MINIMUM, ClaudeWork, GitFailed, main_branch, project_metrics, short_ref
from .dora_config import describe, suggest
from .goals import DORA_CARD, DORA_METRICS, Metric, card_level, goal_for, level_for, progress_for
from .insights import Runner, run
from .pipeline import pipeline_files
from .logs import Session, git_checkout
from .report import next_shown

GIT_LIMIT_SECONDS = 20
THIN_RELEASES = 5


def _git(runner: Runner, repo: str, *args: str) -> tuple[bool, str]:
    return runner(["git", "-C", repo, *args], GIT_LIMIT_SECONDS)


def repositories(folders: Iterable[str]) -> list[str]:
    """The git repositories behind the folders, once each. A worktree counts as the repository it belongs to."""
    found: dict[str, str] = {}
    for folder in folders:
        _, repo = git_checkout(folder)
        if repo and os.path.isdir(repo):
            found.setdefault(os.path.normcase(os.path.realpath(repo)), repo)
    return list(found.values())


def _key(path: str) -> str:
    return os.path.normcase(os.path.realpath(path))


def claude_work(sessions: Iterable[Session], repos: list[str]) -> dict[str, ClaudeWork]:
    """What Claude did in each repository in the person's chats: when it committed, and which files it changed when.

    A commit belongs to the repository of the chat's folder; a changed file to the repository it is in, by its path from
    its own checkout, so the same file in a worktree counts too."""
    wanted = {_key(repo): repo for repo in repos}
    commits: dict[str, set[int]] = {}
    edits: dict[str, dict[str, set[int]]] = {}
    for session in sessions:
        work = session.work if isinstance(session.work, dict) else {}
        if session.project:
            _, repo = git_checkout(session.project)
            key = _key(repo) if repo else None
            if key in wanted:
                commits.setdefault(key, set()).update(at // 1000 for at in (work.get("commits") or []) if isinstance(at, int) and not isinstance(at, bool))
        for path, at in (work.get("editedAt") or {}).items():
            if not isinstance(path, str) or not isinstance(at, int) or not os.path.isabs(path):
                continue
            checkout, repo = git_checkout(os.path.dirname(path))
            key = _key(repo) if repo and checkout else None
            if key in wanted:
                relative = os.path.relpath(path, checkout).replace(os.sep, "/")
                if not relative.startswith("../"):
                    edits.setdefault(key, {}).setdefault(relative, set()).add(at // 1000)
    return {repo: ClaudeWork(tuple(sorted(commits.get(key, ()))), {path: tuple(sorted(at)) for path, at in edits.get(key, {}).items()})
            for key, repo in wanted.items()}


def _names(paths: list[str]) -> dict[str, str]:
    """Each repository's folder name, with its parent folder added when two share a name."""
    base = {path: os.path.basename(path.rstrip("/\\")) or path for path in paths}
    counts: dict[str, int] = {}
    for name in base.values():
        counts[name.lower()] = counts.get(name.lower(), 0) + 1
    def parent(path: str) -> str:
        return os.path.basename(os.path.dirname(path.rstrip("/\\"))) or path

    return {path: name if counts[name.lower()] == 1 else f"{name} ({parent(path)})" for path, name in base.items()}


def branch_name(ref: str) -> str:
    """The branch as the person would type it: "main", not "origin/main" or "refs/heads/main"."""
    for prefix in ("refs/remotes/origin/", "refs/heads/"):
        if ref.startswith(prefix):
            return ref[len(prefix):]
    return short_ref(ref)


def _recent_tags(repo: str, since: int, runner: Runner) -> list[str]:
    ok, output = _git(runner, repo, "for-each-ref", "--format=%(refname:strip=2)%1f%(creatordate:unix)", "refs/tags")
    if not ok:
        return []
    tags = []
    for line in output.splitlines():
        name, _, when = line.partition("\x1f")
        if when.strip().isdigit() and int(when) >= since:
            tags.append(name)
    return tags


def _commits_on(repo: str, ref: str, since: int, runner: Runner) -> int | None:
    ok, output = _git(runner, repo, "rev-list", "--count", "--first-parent", f"--since={since}", ref, "--")
    return int(output.strip()) if ok and output.strip().isdigit() else None


def describe_projects(paths: list[str], saved: dict[str, Any], until: int, runner: Runner = run,
                      hub: github.GitHub | None = None, work: dict[str, ClaudeWork] | None = None) -> list[dict[str, Any]]:
    """What the person needs to answer the questions for each project: its main branch, how much reached it lately,
    whether it tags releases, whether gh can read it, its saved answers and a suggestion. Never raises."""
    hub = hub or github.GitHub(runner)
    since = int(until) // 1000 - DELIVERY_DAYS * DAY_SECONDS
    names = _names(paths)
    projects = []
    for path in paths:
        ok, _ = _git(runner, path, "rev-parse", "--git-dir")
        if not ok:
            continue
        try:
            ref = main_branch(path, runner)
        except GitFailed:
            ref = None
        tags = _recent_tags(path, since, runner)
        target, problem = hub.target(path)
        remote = target or github.parse_remote(_git(runner, path, "remote", "get-url", "origin")[1])
        entry = saved.get(path) or {}
        main = branch_name(ref) if ref else None
        projects.append({
            "name": names[path], "path": path, "mainBranch": main,
            "commitsOnMainIn90Days": _commits_on(path, ref, since, runner) if ref else None, "tagsIn90Days": len(tags),
            "github": str(remote) if remote else None, "gh": "ready" if target else problem,
            "saved": entry.get("setup"), "savedText": describe(entry["setup"]) if entry.get("setup") else None,
            "claudeCommits": len((work or {}).get(path, ClaudeWork()).commits), "claudeChangedFiles": len((work or {}).get(path, ClaudeWork()).edits),
            "suggested": suggest(main, tags),
            "pipelines": pipeline_files(path, ref, runner) if ref else {"githubWorkflows": [], "jenkinsfile": None},
        })
    return projects


def _previous_project(snapshots: list[dict[str, Any]], path: str, used: dict[str, Any]) -> dict[str, Any]:
    """The newest earlier month for this project, if it was measured by the same rules and definitions."""
    for snapshot in reversed(snapshots):
        entry = (snapshot.get("projects") or {}).get(path)
        if entry and entry.get("setup") == used:
            return entry.get("metrics") or {}
        if entry:
            return {}  # the rules changed, so the months can't be compared
    return {}


def section(path: str, name: str, reading: dict[str, Any], guide: dict[str, Any], snapshots: list[dict[str, Any]]) -> dict[str, Any]:
    """One project's part of the report: its card level, the four metrics with now, next month and target, and notes."""
    if "skipped" in reading:
        return {"name": name, "skipped": reading["skipped"]}
    used = reading["used"]
    previous = _previous_project(snapshots, path, used)
    values = project_metrics(reading)
    metrics, levels, saved = [], [], {}
    for metric in DORA_METRICS:
        count, value, why = values[metric.id]
        goal = goal_for(metric, value, count, (previous.get(metric.id) or {}).get("nextValue"))
        level = level_for(metric, value, count)
        levels.append(level)
        if goal["enough"]:
            saved[metric.id] = {"value": value, "nextValue": goal["nextValue"]}
        entry = guide["entries"][metric.id]
        metrics.append({
            "id": metric.id, "name": metric.name, "measure": metric.measure, "counted": metric.counted, "why": why,
            **{key: goal[key] for key in ("enough", "now", "next", "target", "met")}, "nextShown": next_shown(goal), "level": level,
            "progress": progress_for(metric, value if goal["enough"] else None, previous.get(metric.id)),
            "feature": entry["feature"], "how": entry["how"], "docs": entry["docs"],
        })
    split, compared = _split(reading, values)
    notes = []
    mixed = (reading.get("you") or {}).get("mixed")
    if isinstance(mixed, int) and not isinstance(mixed, bool) and mixed > 0:
        notes.append(f"{mixed} of your releases mixed commits with and without Claude, so "
                     f"{'it is' if mixed == 1 else 'they are'} not in the change failure comparison.")
    no_fix = (reading.get("you") or {}).get("restoreNoFix")
    if isinstance(no_fix, int) and not isinstance(no_fix, bool) and no_fix > 0:
        notes.append(f"{no_fix} restore{' was' if no_fix == 1 else 's were'} made by no fix commit (a rollback, a good re-deploy "
                     "or an incident closed), so "
                     f"{'it is' if no_fix == 1 else 'they are'} not in the time to restore comparison.")
    if reading.get("jenkinsNote"):
        notes.append(f"Jenkins was not used ({reading['jenkinsNote']}), so this project was measured from git: {describe(used)}")
    if reading.get("githubNote"):
        notes.append(f"GitHub data was not used ({reading['githubNote']}), so this project was measured from git: {describe(used)}")
    proof = reading.get("evidence") or {}
    notes += [note for note in proof.get("notes", []) if isinstance(note, str)]
    if not reading["releases"]:
        notes.append(f"No release in {DELIVERY_DAYS} days. If this project does release, check what counts as a release for it "
                     f"with /usage-coach:dora setup {name}.")
    elif reading["releases"] < THIN_RELEASES:
        notes.append(f"Only {reading['releases']} release{'' if reading['releases'] == 1 else 's'} in {DELIVERY_DAYS} days, "
                     "so these numbers can move a lot from month to month.")
    return {"name": name, "rule": describe(used), "evidence": evidence_line(proof), "card": card_level(DORA_CARD, levels),
            "metrics": metrics, "notes": notes,
            "split": split, "compared": compared, "youNote": reading.get("youNote"),
            "releases": reading["releases"], "snapshot": {"setup": used, "metrics": saved}}


EVIDENCE_WORDS = {1: "best: the deploy history", 2: "good: the pipeline's trigger and git", 3: "an estimate: git and your answers"}


def evidence_line(proof: dict[str, Any]) -> str:
    """How solid the release count is, in one line, such as "Releases counted from Jenkins deploy history (evidence 1 of 3: best ...)"."""
    level = proof.get("level")
    if level not in EVIDENCE_WORDS:
        return ""
    return f"Releases counted from {proof.get('source')} (evidence level {level} of 3, {EVIDENCE_WORDS[level]})."


NOT_ENOUGH = "Not enough data yet"
WITH, WITHOUT = "withClaude", "withoutClaude"


def _shown(metric: Metric, count: int, value: float | None, releases: int) -> str:
    # Lead time is per commit, change failure rate per judged release and time to restore per restore, each with its own
    # minimum; deployment frequency needs SPLIT_MINIMUM releases.
    if metric.id == "deployFrequency" and releases < SPLIT_MINIMUM:
        return NOT_ENOUGH
    return goal_for(metric, value, count)["now"]


def _split(reading: dict[str, Any], team: dict[str, tuple[int, float | None, str]]) -> tuple[list[dict[str, Any]], list[str]]:
    """The team's number next to yours with and without Claude, for each metric, with no levels or targets; and a line for
    each metric where both of your columns have enough data."""
    you = reading.get("you")
    if not you:
        return [], []
    used = reading["used"]
    columns = {group: project_metrics({**you[group], "used": used}) for group in (WITH, WITHOUT)}
    rows, compared = [], []
    for metric in DORA_METRICS:
        count, value, _ = team[metric.id]
        row = {"id": metric.id, "name": metric.name, "team": goal_for(metric, value, count)["now"]}
        enough = True
        for group in (WITH, WITHOUT):
            count, value, _ = columns[group][metric.id]
            row[group] = _shown(metric, count, value, you[group]["releases"])
            enough = enough and goal_for(metric, value, count)["enough"] and row[group] != NOT_ENOUGH
        rows.append(row)
        if enough:
            compared.append(_compare(metric, columns[WITH][metric.id][1], columns[WITHOUT][metric.id][1], row))
    return rows, compared


def _compare(metric: Metric, helped: float, alone: float, row: dict[str, str]) -> str:
    """One plain line: which of your two columns did better on this metric."""
    better = helped > alone if metric.higher else helped < alone
    verdict = "the same" if abs(helped - alone) < 1e-9 else ("better with Claude" if better else "better without Claude")
    if metric.id == "deployFrequency":
        return f"You shipped {row[WITH]} with Claude and {row[WITHOUT]} without: {verdict}."
    if metric.id == "leadTime":
        return f"Your commits with Claude reached production in {row[WITH]}, without Claude in {row[WITHOUT]}: {verdict}."
    if metric.id == "changeFailure":
        return f"{row[WITH]} of your releases with Claude caused a failure, {row[WITHOUT]} without: {verdict}."
    return f"Your fixes made with Claude brought service back in {row[WITH]}, without Claude in {row[WITHOUT]}: {verdict}."


def report_data(sections: list[dict[str, Any]], created_ms: int | None = None) -> dict[str, Any]:
    created = created_ms if created_ms is not None else int(time.time() * 1000)
    return {"created": created, "days": DELIVERY_DAYS,
            "projects": [{key: value for key, value in part.items() if key != "snapshot"} for part in sections if "skipped" not in part],
            "skipped": [part for part in sections if "skipped" in part]}
