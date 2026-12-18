"""Measures the four DORA delivery metrics from local git history. Reads only; never fetches or writes.

Every merge or commit on a repository's main branch counts as a release. Only dates and counts leave this
module: commit messages, names and email addresses are never returned.
"""
from __future__ import annotations

import os
import re
import statistics
from dataclasses import dataclass
from typing import Any, Sequence

from .insights import Runner, run

DELIVERY_DAYS = 90
FAILURE_WINDOW_DAYS = 7
GIT_LIMIT_SECONDS = 20
DAY_SECONDS = 24 * 60 * 60
HOUR_SECONDS = 60 * 60
SAME_TIME_SECONDS = 60  # written and committed within a minute: the commit doesn't show when its work began
WEEKS = DELIVERY_DAYS / 7
# origin/HEAD comes first and is read separately; these are tried in order when it is missing.
MAIN_REFS = ("refs/remotes/origin/main", "refs/remotes/origin/master", "refs/heads/main", "refs/heads/master")
_SEPARATOR = "\x1f"
# "hotfixes" counts too; "fix" alone and words like "photofix" do not.
_HOTFIX = re.compile(r"\bhotfix(?:es)?\b", re.IGNORECASE)

NOT_A_REPO = "not a git repository"
NO_MAIN = "no main branch"
NO_BRANCHES = "git could not list the branches"
NO_HISTORY = "git could not read the history"
NO_MERGE = "git could not read the commits of a merge"


@dataclass(frozen=True)
class Release:
    parents: tuple[str, ...]
    committed: int  # seconds
    authored: int  # seconds
    fix: bool


class _GitFailed(Exception):
    """A git call failed; the message is the note shown for the skipped repository."""


def is_fix(subject: str) -> bool:
    """A revert or a hotfix. The subject is only looked at here and never kept."""
    return subject.lstrip().lower().startswith("revert") or bool(_HOTFIX.search(subject))


def _git(runner: Runner, repo: str, *args: str) -> tuple[bool, str]:
    return runner(["git", "-C", repo, *args], GIT_LIMIT_SECONDS)


def _short(ref: str) -> str:
    for prefix in ("refs/remotes/", "refs/heads/"):
        if ref.startswith(prefix):
            return ref[len(prefix):]
    return ref


def main_branch(repo: str, runner: Runner) -> str | None:
    """The full ref name of the main branch, or None. Raises _GitFailed when the branches cannot be listed."""
    ok, output = _git(runner, repo, "for-each-ref", "--format=%(refname)", "refs/remotes/origin", "refs/heads")
    if not ok:
        raise _GitFailed(NO_BRANCHES)
    existing = {line.strip() for line in output.splitlines() if line.strip()}
    ok, output = _git(runner, repo, "symbolic-ref", "-q", "refs/remotes/origin/HEAD")
    target = output.strip() if ok else ""
    if target and target in existing:
        return target
    return next((ref for ref in MAIN_REFS if ref in existing), None)


def _parse_line(line: str) -> tuple[tuple[str, ...], int, int, str] | None:
    parts = line.split(_SEPARATOR)
    if len(parts) != 5 or not re.fullmatch(r"[0-9a-f]{4,64}", parts[0]):
        return None
    parents = tuple(parts[1].split())
    if not all(re.fullmatch(r"[0-9a-f]{4,64}", parent) for parent in parents):
        return None
    try:
        committed, authored = int(parts[2]), int(parts[3])
    except ValueError:
        return None
    return parents, committed, authored, parts[4]


def read_releases(repo: str, ref: str, since: int, until: int, runner: Runner) -> list[Release]:
    """First-parent commits on `ref` committed in [since, until] (seconds), oldest first."""
    # No --since: git stops walking at the first commit older than it, so a commit with a skewed or rewritten
    # date would hide every release behind it. The period is applied below instead.
    ok, output = _git(runner, repo, "log", ref, "--first-parent", "--no-color",
                      "--format=%H%x1f%P%x1f%ct%x1f%at%x1f%s", "--")
    if not ok:
        raise _GitFailed(NO_HISTORY)
    releases = []
    for line in output.splitlines():
        parsed = _parse_line(line)
        if parsed is None:
            continue
        parents, committed, authored, subject = parsed
        if since <= committed <= until:
            releases.append(Release(parents, committed, authored, is_fix(subject)))
    releases.reverse()  # git lists newest first
    releases.sort(key=lambda release: release.committed)  # stable, so equal times keep git's order
    return releases


def shows_start(release: Release) -> bool:
    """Whether a release shows when its work began: it is a merge, or it was written well before it reached main."""
    return len(release.parents) >= 2 or release.committed - release.authored >= SAME_TIME_SECONDS


def lead_seconds(release: Release, repo: str, runner: Runner) -> int:
    """Commit time minus when the work it brought to main was first written. Never negative."""
    start = release.authored
    if len(release.parents) >= 2:
        ok, output = _git(runner, repo, "log", "--format=%at", *release.parents[1:], f"^{release.parents[0]}", "--")
        if not ok:
            raise _GitFailed(NO_MERGE)
        times = [int(line) for line in output.split() if line.isdigit()]
        if times:
            start = min(times)
    return max(0, release.committed - start)


def failures(releases: Sequence[Release]) -> tuple[int, list[int]]:
    """How many releases failed, and the seconds from each failed release to its first fix.

    Each fix belongs to the most recent earlier release that was not itself a fix, if that release
    is at most 7 days older.
    """
    restored: dict[int, int] = {}
    last_good: int | None = None
    for index, release in enumerate(releases):
        if not release.fix:
            last_good = index
            continue
        if last_good is None or last_good in restored:
            continue
        gap = release.committed - releases[last_good].committed
        if gap <= FAILURE_WINDOW_DAYS * DAY_SECONDS:
            restored[last_good] = max(0, gap)
    return len(restored), list(restored.values())


def _hours(seconds: Sequence[int]) -> list[float]:
    return [round(value / HOUR_SECONDS, 2) for value in seconds]


def _read_repo(repo: str, since: int, until: int, runner: Runner) -> dict[str, Any]:
    ref = main_branch(repo, runner)
    if ref is None:
        raise _GitFailed(NO_MAIN)
    releases = read_releases(repo, ref, since, until, runner)
    # Lead time needs to know when the work began: a merge shows it by its branch's first commit, and a squashed or
    # rebased commit by the time it was written. A commit written and committed at once, straight on main, doesn't
    # show it and would always give 0 hours, so it is left out of lead time; it still counts as a release.
    leads = [lead_seconds(release, repo, runner) for release in releases if shows_start(release)]
    failed, restores = failures(releases)
    return {"name": os.path.basename(repo.rstrip("/\\")) or repo, "branch": _short(ref), "releases": len(releases),
            "perWeek": round(len(releases) / WEEKS, 2), "leadHours": _hours(leads), "failed": failed,
            "restoreHours": _hours(restores)}


def read_delivery(repos: Sequence[str], until: int, runner: Runner = run) -> dict[str, Any]:
    """Releases, lead times and failures on each repository's main branch over the 90 days up to `until` (ms).

    Never raises: a repository that cannot be read is listed under "skipped" with the reason.
    """
    until_seconds = int(until) // 1000
    since_seconds = until_seconds - DELIVERY_DAYS * DAY_SECONDS
    read, skipped, seen = [], [], set()
    for repo in repos:
        if not isinstance(repo, str) or not repo.strip():
            continue
        key = os.path.normcase(os.path.realpath(repo))
        if key in seen:
            continue
        seen.add(key)
        name = os.path.basename(repo.rstrip("/\\")) or repo
        ok, _ = _git(runner, repo, "rev-parse", "--git-dir")
        if not ok:
            skipped.append({"name": name, "why": NOT_A_REPO})
            continue
        try:
            read.append(_read_repo(repo, since_seconds, until_seconds, runner))
        except _GitFailed as failure:
            skipped.append({"name": name, "why": str(failure)})
    return {"days": DELIVERY_DAYS, "repos": read, "skipped": skipped}


# ---------- Turning the readings into the four metrics ----------

def _number(value: float) -> str:
    """One decimal under 10, whole numbers otherwise."""
    text = f"{value:.1f}" if value < 10 else f"{round(value):,}"
    return text[:-2] if text.endswith(".0") else text


def _plural(count: float, word: str, many: str = "") -> str:
    text = _number(count)
    return f"{text} {word}" if text == "1" else f"{text} {many or word + 's'}"


def duration(hours: float) -> str:
    """A length of time in the unit a person would use."""
    if hours < 1:
        minutes = max(1, round(hours * 60))
        return _plural(minutes, "minute")
    if hours > 48:
        return _plural(hours / 24, "day")
    return _plural(hours, "hour")


def _repos_phrase(count: int) -> str:
    return "In your one repository" if count == 1 else f"Across {count} repositories"


def _which(count: int) -> str:
    return "it" if count == 1 else ("the middle one" if count % 2 else "the typical one")


def _numbers(values: Any) -> list[float]:
    if not isinstance(values, list):
        return []
    return [float(value) for value in values if isinstance(value, (int, float)) and not isinstance(value, bool)]


def _count(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else 0


def delivery_metrics(data: dict[str, Any]) -> dict[str, tuple[int, float | None, str]]:
    """The four DORA metrics as (instances, value, why). Values are releases a week, hours, percent and hours."""
    repos = [repo for repo in data.get("repos", []) if isinstance(repo, dict)] if isinstance(data, dict) else []
    days = data.get("days", DELIVERY_DAYS) if isinstance(data, dict) else DELIVERY_DAYS
    period = f"the last {days} days"
    releases = sum(_count(repo.get("releases")) for repo in repos)
    failed = sum(_count(repo.get("failed")) for repo in repos)
    rates = [rate for repo in repos if _count(repo.get("releases")) for rate in _numbers([repo.get("perWeek")])]
    leads = [hours for repo in repos for hours in _numbers(repo.get("leadHours"))]
    restores = [hours for repo in repos for hours in _numbers(repo.get("restoreHours"))]

    if not repos:
        nothing = "No git repository with a main branch was found, so delivery could not be measured."
        return {"deployFrequency": (0, None, nothing), "leadTime": (0, None, nothing),
                "changeFailure": (0, None, nothing), "timeToRestore": (0, None, nothing)}
    if not releases:
        nothing = f"No merges or commits reached main in {period}."
        # Repositories that released nothing are a real answer: none a week.
        return {"deployFrequency": (len(repos), 0.0, nothing), "leadTime": (0, None, nothing),
                "changeFailure": (0, None, nothing), "timeToRestore": (0, None, nothing)}

    frequency = statistics.median(rates) if rates else None
    frequency_why = (f"{_repos_phrase(len(rates))}, {_which(len(rates))} released "
                     f"{_plural(frequency or 0, 'time')} a week (merges or commits to main in {period}).")

    lead = statistics.median(leads) if leads else None
    lead_why = (f"The typical change reached main {duration(lead)} after its first commit "
                f"(the middle of {_plural(len(leads), 'change')} in {period})." if lead is not None
                else f"No change in {period} shows when its work began: each was written and committed straight on main at once.")

    failure = failed * 100 / releases
    failure_why = (f"{failed} of {_plural(releases, 'release')} {'was' if failed == 1 or releases == 1 else 'were'} followed "
                   f"within {FAILURE_WINDOW_DAYS} days by a revert or a hotfix.")

    restore = statistics.median(restores) if restores else None
    restore_why = (f"After a failed release, the fix typically landed {duration(restore)} later "
                   f"(the middle of {_plural(len(restores), 'fix', 'fixes')} in {period})." if restore is not None
                   else f"No release needed a revert or a hotfix in {period}, so there was nothing to restore.")

    return {"deployFrequency": (releases, frequency, frequency_why), "leadTime": (len(leads), lead, lead_why),
            "changeFailure": (releases, failure, failure_why), "timeToRestore": (len(restores), restore, restore_why)}
