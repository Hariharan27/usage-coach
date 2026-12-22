"""Measures the four DORA delivery metrics for one git project, by the rules the person chose for it. Reads only.

What counts as a release, a failure and a restore comes from the project's setup (see dora_config.py). Git is read with
read-only commands; GitHub, when chosen, through github.py. Only dates and counts leave this module: commit messages,
issue titles, names and email addresses are looked at in memory and never returned.
"""
from __future__ import annotations

import fnmatch
import os
import re
import statistics
from collections import Counter
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from typing import Any, Callable, Sequence

from . import github, pipeline
from .goals import RESTORE_MINIMUM, number_text
from .insights import Runner, run
from .jenkins import DEPLOYED_THEN_BROKE, MAX_STAGE_CALLS, Jenkins

DELIVERY_DAYS = 90
FAILURE_WINDOW_DAYS = 7
GIT_LIMIT_SECONDS = 20
DAY_SECONDS = 24 * 60 * 60
HOUR_SECONDS = 60 * 60
SAME_TIME_SECONDS = 60  # written and committed within a minute: the commit doesn't show when its work began
CLAUDE_COMMIT_SECONDS = 120  # a commit this close to one Claude made in a chat is that commit
CLAUDE_EDIT_SECONDS = DAY_SECONDS  # a commit of yours touching a file Claude changed this long before was helped by Claude
SPLIT_MINIMUM = 3  # releases a "you" column needs before it shows numbers
WEEKS = DELIVERY_DAYS / 7
DEPLOY_TOOLS = ("githubDeployment", "githubActions", "jenkins")  # answers read from a deploy tool's run history
PRODUCTION = frozenset({"production", "prod", "prd", "live"})
# origin/HEAD comes first and is read separately; these are tried in order when it is missing.
MAIN_REFS = ("refs/remotes/origin/main", "refs/remotes/origin/master", "refs/heads/main", "refs/heads/master")
_SEPARATOR = "\x1f"
_SHA = re.compile(r"[0-9a-f]{4,64}")
# "hotfixes" counts too; "fix" alone and words like "photofix" do not.
_HOTFIX = re.compile(r"\bhotfix(?:es)?\b", re.IGNORECASE)
# The branch a merge commit brought in, as git and GitHub write it.
_MERGED_BRANCH = re.compile(r"^Merge (?:pull request #\d+ from [^/\s]+/(?P<pr>\S+)|(?:remote-tracking )?branch '(?P<branch>[^']+)')")
# The line `git revert` writes, naming the commit it undoes. A revert of a merge adds ", reversing changes made to ...".
_REVERTS = re.compile(r"This reverts commit ([0-9a-f]{7,64})")
# A conventional-commit fix, such as "fix: ..." or "fix(login)!: ...". Never a failure by itself; only counted for a hint.
_CONVENTIONAL_FIX = re.compile(r"fix(?:\([^)]*\))?!?:", re.IGNORECASE)
MAX_REVERT_READS = 200  # revert messages read in one project, one git call each
CHANGE_FAILURE_MINIMUM = 5  # releases needed before change failure rate is a rate
FIX_HINT_MINIMUM = 3  # commits starting with "fix:" before the report suggests counting them
# How a failed release was found, strongest first. A release is counted once, by the first signal that finds it.
SIGNALS = ("deploy", "rollback", "revert", "incident", "rule")

NOT_A_REPO = "not a git repository"
NO_MAIN = "no main branch"
NO_BRANCH = "the production branch was not found"
NO_BRANCHES = "git could not list the branches"
NO_TAGS = "git could not list the tags"
NO_HISTORY = "git could not read the history"
NO_RANGE = "git could not read the commits of a release"


class GitFailed(Exception):
    """A git call failed; the message is the note shown for the skipped project."""


@dataclass(frozen=True)
class Change:
    """One commit a release shipped, for lead time. Times are in seconds.

    `authored` is when it was written: its author time, which a rebase keeps, or for a squash merge read from GitHub its
    PR's first commit. `landed` is when it reached the production branch: the commit time of the first-parent commit that
    brought it in."""
    authored: int
    landed: int
    mine: bool = False  # a commit of yours
    assisted: bool = False  # a commit of yours that Claude helped with


@dataclass(frozen=True)
class Release:
    """One release to production. Times are in seconds.

    `fix_at` is when the first fix it shipped was committed, by the project's fix rule, or None when it shipped no fix.
    `changes` are the commits it was the first to ship, for lead time; merge commits carry no work of their own and are
    not among them."""
    at: int
    fix_at: int | None
    changes: tuple[Change, ...] = ()
    mine: bool = False  # it shipped a commit of yours
    with_claude: bool = False  # it shipped a commit of yours that Claude helped with
    broken: bool = False  # it deployed, then a later step of the same run failed: a failed deployment
    recovered_at: int | None = None  # for a broken release, when the next good deploy finished
    fix_only: bool = False  # every commit it brought to the branch was a fix by the rule: it shipped no new work
    shas: frozenset[str] = frozenset()  # every commit it carried, merges included: which release shipped a commit
    revert_commits: tuple[str, ...] = ()  # commits it was the first to ship whose subject says "revert"
    reverts: tuple[tuple[str, str], ...] = ()  # (the commit a revert names, the revert itself), see link_reverts
    fix_commits: tuple[str, ...] = ()  # commits it was the first to ship that are fixes by the rule, merges left out: who fixed
    rolled_back_at: int | None = None  # when a later deploy put an older commit back, undoing this release
    yours: tuple[tuple[str, bool], ...] = ()  # your commits it was the first to ship, merges left out: (commit, Claude helped)
    fixes_named: int = 0  # commits it was the first to ship whose subject starts with "fix:": only for the setup hint

    @property
    def fix(self) -> bool:
        return self.fix_at is not None


@dataclass(frozen=True)
class Commit:
    sha: str
    parents: tuple[str, ...]
    committed: int
    authored: int
    subject: str  # only looked at here, never kept
    email: str = ""  # the author's, only compared here, never kept
    claude_line: bool = False  # the message has a Co-Authored-By: Claude line


@dataclass(frozen=True)
class ClaudeWork:
    """What Claude did in one repository in the person's chats, from the logs: when it committed, and which files
    (relative to the repository) it changed when. Times in seconds."""
    commits: tuple[int, ...] = ()
    edits: dict[str, tuple[int, ...]] = field(default_factory=dict)

    @classmethod
    def from_json(cls, data: Any) -> ClaudeWork:
        """Never raises: anything unexpected is left out."""
        if not isinstance(data, dict):
            return cls()
        def times(values: Any) -> tuple[int, ...]:
            return tuple(sorted(value for value in values if isinstance(value, int) and not isinstance(value, bool))) if isinstance(values, list) else ()
        edits = data.get("edits") if isinstance(data.get("edits"), dict) else {}
        return cls(times(data.get("commits")), {path: times(at) for path, at in edits.items() if isinstance(path, str) and times(at)})

    def to_json(self) -> dict[str, Any]:
        return {"commits": list(self.commits), "edits": {path: list(at) for path, at in self.edits.items()}}


# ---------- What counts as a fix ----------

def merged_branch(subject: str) -> str | None:
    """The branch a merge commit brought in, from its subject, or None."""
    match = _MERGED_BRANCH.match(subject.strip())
    if not match:
        return None
    branch = match["pr"] or match["branch"]
    return branch[len("origin/"):] if branch.startswith("origin/") else branch


def is_fix(subject: str) -> bool:
    """A revert or a hotfix, including a merge of a revert branch such as GitHub's "revert-12-login"."""
    text = subject.lstrip()
    branch = merged_branch(text) or ""
    return text.lower().startswith("revert") or bool(_HOTFIX.search(text)) or branch.lower().startswith("revert-")


def fix_rule(setup: dict[str, Any]) -> Callable[[str], bool]:
    """Whether a commit subject is a fix, by the project's failure answer. Incidents come from GitHub, not commits."""
    failure = setup.get("failure")
    if failure == "hotfixBranch":
        prefix = str(setup.get("hotfixPrefix") or "hotfix/").lower()
        return lambda subject: (merged_branch(subject) or "").lower().startswith(prefix)
    if failure == "keywords":
        words = [re.compile(rf"(?<!\w){re.escape(word)}(?!\w)", re.IGNORECASE) for word in setup.get("keywords") or []]
        return lambda subject: any(word.search(subject) for word in words)
    if failure == "incidentLabel":
        return lambda subject: False
    return is_fix


# ---------- Reading git ----------

def _git(runner: Runner, repo: str, *args: str) -> tuple[bool, str]:
    return runner(["git", "-C", repo, *args], GIT_LIMIT_SECONDS)


def short_ref(ref: str) -> str:
    for prefix in ("refs/remotes/", "refs/heads/"):
        if ref.startswith(prefix):
            return ref[len(prefix):]
    return ref


def _refs(repo: str, runner: Runner) -> set[str]:
    ok, output = _git(runner, repo, "for-each-ref", "--format=%(refname)", "refs/remotes/origin", "refs/heads")
    if not ok:
        raise GitFailed(NO_BRANCHES)
    return {line.strip() for line in output.splitlines() if line.strip()}


def main_branch(repo: str, runner: Runner) -> str | None:
    """The full ref name of the main branch, or None. Raises GitFailed when the branches cannot be listed."""
    existing = _refs(repo, runner)
    ok, output = _git(runner, repo, "symbolic-ref", "-q", "refs/remotes/origin/HEAD")
    target = output.strip() if ok else ""
    if target and target in existing:
        return target
    return next((ref for ref in MAIN_REFS if ref in existing), None)


def branch_ref(repo: str, name: str, runner: Runner) -> str | None:
    """The full ref of a branch the person named, such as "main" or "production": the remote's copy first."""
    existing = _refs(repo, runner)
    name = name.strip()
    if name.startswith("origin/"):
        name = name[len("origin/"):]
    return next((ref for ref in (f"refs/remotes/origin/{name}", f"refs/heads/{name}") if ref in existing), None)


def _parse_line(line: str) -> Commit | None:
    parts = line.split(_SEPARATOR, 6)
    if len(parts) != 7 or not _SHA.fullmatch(parts[0]):
        return None
    parents = tuple(parts[1].split())
    if not all(_SHA.fullmatch(parent) for parent in parents):
        return None
    try:
        committed, authored = int(parts[2]), int(parts[3])
    except ValueError:
        return None
    claude_line = any("claude" in value.lower() for value in parts[5].split("\x1e"))
    return Commit(parts[0], parents, committed, authored, parts[6], parts[4].strip().lower(), claude_line)


def _log(repo: str, runner: Runner, *revisions: str, first_parent: bool = True) -> list[Commit]:
    """Commits reachable from `revisions`, newest first. Raises GitFailed."""
    # No --since: git stops walking at the first commit older than it, so a commit with a skewed or rewritten date would
    # hide every release behind it. Periods are applied by the callers instead.
    options = ["--first-parent"] if first_parent else []
    ok, output = _git(runner, repo, "log", *options, "--no-color", "--format=%H%x1f%P%x1f%ct%x1f%at%x1f%ae%x1f%(trailers:key=Co-authored-by,valueonly,separator=%x1e)%x1f%s", *revisions, "--")
    if not ok:
        raise GitFailed(NO_HISTORY if len(revisions) == 1 else NO_RANGE)
    return [commit for commit in map(_parse_line, output.splitlines()) if commit is not None]


class Attribution:
    """Which commits are the person's, and which of those Claude helped with. Without an email nothing is theirs."""

    def __init__(self, repo: str, email: str, work: ClaudeWork, runner: Runner) -> None:
        self.repo, self.email, self.work, self.runner = repo, email.strip().lower(), work, runner
        self._assisted: dict[str, bool] = {}

    def mark(self, commits: Sequence[Commit]) -> tuple[bool, bool]:
        """(any commit is yours, any of yours was helped by Claude)."""
        mine = [commit for commit in commits if self.yours(commit)]
        return bool(mine), any(self.assisted(commit) for commit in mine)

    def yours(self, commit: Commit) -> bool:
        return bool(self.email) and commit.email == self.email

    def assisted(self, commit: Commit) -> bool:
        if commit.sha not in self._assisted:
            self._assisted[commit.sha] = self._helped(commit)
        return self._assisted[commit.sha]

    def _helped(self, commit: Commit) -> bool:
        # A rebase or cherry-pick gives a commit a new commit time but keeps when it was written, so either time matches.
        if commit.claude_line or any(min(abs(commit.committed - at), abs(commit.authored - at)) <= CLAUDE_COMMIT_SECONDS for at in self.work.commits):
            return True
        recent = {path for path, times in self.work.edits.items()
                  if any(0 <= commit.committed - at <= CLAUDE_EDIT_SECONDS for at in times)}
        return bool(recent) and bool(recent & self._files(commit))

    def _files(self, commit: Commit) -> set[str]:
        if len(commit.parents) >= 2:  # a merge's own changes are its branch's commits, marked one by one
            return set()
        ok, output = _git(self.runner, self.repo, "diff-tree", "--no-commit-id", "--name-only", "-r", "--root", commit.sha)
        return {line.strip() for line in output.splitlines() if line.strip()} if ok else set()


def _marked(attribution: Attribution | None, commits: Sequence[Commit]) -> tuple[bool, bool]:
    return attribution.mark(commits) if attribution else (False, False)


def _first_fix(commits: Sequence[Commit], is_a_fix: Callable[[str], bool]) -> int | None:
    times = [commit.committed for commit in commits if is_a_fix(commit.subject)]
    return min(times) if times else None


def _is_revert(subject: str) -> bool:
    return subject.lstrip().lower().startswith("revert")


@dataclass(frozen=True)
class _Firsts:
    """What a release was the first to ship, for change failure rate: see the Release fields of the same names."""
    yours: tuple[tuple[str, bool], ...] = ()
    fixes_named: int = 0
    revert_commits: tuple[str, ...] = ()
    fix_commits: tuple[str, ...] = ()

    def fields(self) -> dict[str, Any]:
        return {"yours": self.yours, "fixes_named": self.fixes_named, "revert_commits": self.revert_commits,
                "fix_commits": self.fix_commits}


def _firsts(commits: Sequence[Commit], seen: set[str], attribution: Attribution | None,
            is_a_fix: Callable[[str], bool] = lambda subject: False) -> _Firsts:
    """The commits in `commits` no earlier release shipped (call it before `_shipped` adds them to `seen`). Merges carry
    no work of their own, so only a merge's subject can make it a revert (GitHub's "revert-12-login" branch is a plain
    merge, and the revert commit inside it names the commit)."""
    new = list({commit.sha: commit for commit in commits if commit.sha not in seen}.values())
    work = [commit for commit in new if len(commit.parents) < 2]
    yours = tuple((commit.sha, attribution.assisted(commit)) for commit in work if attribution and attribution.yours(commit))
    named = sum(1 for commit in work if _CONVENTIONAL_FIX.match(commit.subject.lstrip()))
    reverts = tuple(commit.sha for commit in work if _is_revert(commit.subject))
    fixes = tuple(commit.sha for commit in work if is_a_fix(commit.subject))
    return _Firsts(yours, named, reverts, fixes)


def _all_fixes(commits: Sequence[Commit], is_a_fix: Callable[[str], bool]) -> bool:
    return bool(commits) and all(is_a_fix(commit.subject) for commit in commits)


MAX_SQUASH_LOOKUPS = 200  # GitHub calls are two for each commit looked up


class SquashStarts:
    """When a squash-merged commit's work began: its PR's first commit, read from GitHub. Only made for a project whose
    answers already read GitHub (so nothing new goes over the network), and at most MAX_SQUASH_LOOKUPS times a run.

    `unresolved` counts commits that may be squash merges and were counted from their own author time."""

    def __init__(self, hub: github.GitHub | None = None, target: github.Target | None = None) -> None:
        self.hub, self.target = hub, target
        self.lookups = 0
        self.stopped = hub is None or target is None
        self.unresolved = 0
        self._found: dict[str, int | None] = {}

    def start(self, sha: str) -> int | None:
        """The earliest author time in the merged PR that brought `sha` in, or None when it can't be read or has none."""
        if sha in self._found:
            return self._found[sha]
        if self.stopped or self.lookups >= MAX_SQUASH_LOOKUPS or self.hub is None or self.target is None:
            self.stopped = True
            return None
        self.lookups += 1
        ok, found = self.hub.pull_start(self.target, sha)
        if not ok:
            self.stopped = True  # GitHub failed or limited the calls: the rest use their own author time
            return None
        self._found[sha] = found
        return found


def _shipped(items: Sequence[tuple[Commit, int]], attribution: Attribution | None, starts: SquashStarts | None,
             keep_at_once: bool, seen: set[str]) -> tuple[tuple[Change, ...], bool, bool]:
    """The changes in what a release shipped, as (commit, when it landed on the production branch); and whether the
    release shipped a commit of yours, and one of yours Claude helped with.

    A commit alone in its landing whose author and landing times are within a minute was either written straight on the
    branch or squash-merged. Its PR's first commit is looked up when `starts` can; otherwise it keeps its own author
    time when `keep_at_once` (a deploy or tag follows it, so the wait still shows), and is left out when not (it shows
    nothing about when its work began). A commit already shipped by an earlier release (in `seen`) is not counted again."""
    marks = {commit.sha: _marked(attribution, [commit]) for commit, _ in items}
    mine, helped = any(mark[0] for mark in marks.values()), any(mark[1] for mark in marks.values())
    landings = Counter(landed for commit, landed in items if len(commit.parents) < 2)
    changes = []
    for commit, landed in items:
        if len(commit.parents) >= 2 or commit.sha in seen:
            continue
        seen.add(commit.sha)
        start = commit.authored
        if landed - commit.authored < SAME_TIME_SECONDS and landings[landed] == 1:
            found = starts.start(commit.sha) if starts else None
            if found is not None:
                start = min(start, found)
            elif not keep_at_once:
                continue
            elif starts is not None:
                starts.unresolved += 1
        changes.append(Change(start, landed, *marks[commit.sha]))
    return tuple(sorted(changes, key=lambda change: (change.landed, change.authored))), mine, helped


def branch_releases(repo: str, ref: str, since: int, until: int, is_a_fix: Callable[[str], bool], runner: Runner,
                    attribution: Attribution | None = None, starts: SquashStarts | None = None) -> list[Release]:
    """Each merge or push event on `ref` committed in [since, until] is a release, oldest first.

    An event is a merge commit, or first-parent commits that share one commit time: GitHub gives every commit of a PR it
    merges by rebase or squash the time of the merge. So a PR of five commits is one release, not five.

    Each commit it brought in is a change: a merge's branch commits, or the rebased or squashed commits themselves. A
    commit written and committed at once, straight on the branch, shows nothing about when its work began, so it is left
    out unless GitHub gives its PR's first commit (see `_shipped`)."""
    events: list[list[Commit]] = []
    for commit in _log(repo, runner, ref):  # newest first
        if not since <= commit.committed <= until:
            continue
        if events and events[-1][-1].committed == commit.committed:
            events[-1].append(commit)
        else:
            events.append([commit])
    releases = []
    seen: set[str] = set()
    for event in reversed(events):  # oldest first, so a commit counts in the first release that shipped it
        at = event[0].committed
        shipped: list[tuple[Commit, int]] = []
        for commit in event:
            shipped.append((commit, at))
            if len(commit.parents) >= 2:
                shipped += [(item, at) for item in _log(repo, runner, *commit.parents[1:], f"^{commit.parents[0]}", first_parent=False)]
        fixed = at if any(is_a_fix(commit.subject) for commit in event) else None
        firsts = _firsts([commit for commit, _ in shipped], seen, attribution, is_a_fix)
        changes, mine, helped = _shipped(shipped, attribution, starts, False, seen)
        releases.append(Release(at, fixed, changes, mine, helped, fix_only=_all_fixes(event, is_a_fix),
                                shas=frozenset(commit.sha for commit, _ in shipped), **firsts.fields()))
    releases.sort(key=lambda release: release.at)  # stable, so equal times keep git's order
    return releases


Point = Sequence[Any]  # (commit, released at) or (commit, released at, broken)


def _new_code_only(points: Sequence[Point]) -> list[tuple[str, int, bool]]:
    """The points oldest first, as (commit, at, broken), without a point that released the same commit as the one before
    it: a re-run or re-tag ships nothing new. A failed deploy followed by a good re-run of its commit stays one release."""
    ordered = sorted(((str(point[0]), int(point[1]), bool(point[2]) if len(point) > 2 else False) for point in points),
                     key=lambda point: point[1])
    kept: list[tuple[str, int, bool]] = []
    for point in ordered:
        if kept and kept[-1][0] == point[0]:
            continue
        kept.append(point)
    return kept


def _landings(repo: str, runner: Runner, mainline: Sequence[Commit]) -> dict[str, int]:
    """When each commit a range shipped reached the production branch: a first-parent commit when it was committed, and
    a commit from a merged branch when the earliest merge in the range that brought it in was committed."""
    landed = {commit.sha: commit.committed for commit in mainline}
    for merge in sorted((commit for commit in mainline if len(commit.parents) >= 2), key=lambda commit: commit.committed):
        for commit in _log(repo, runner, *merge.parents[1:], f"^{merge.parents[0]}", first_parent=False):
            landed.setdefault(commit.sha, merge.committed)
    return landed


def ranged_releases(repo: str, points: Sequence[Point], since: int, until: int, is_a_fix: Callable[[str], bool],
                    runner: Runner, attribution: Attribution | None = None, starts: SquashStarts | None = None,
                    rollbacks: bool = False) -> list[Release]:
    """Releases that each point at a commit, such as tags, deployments or pipeline runs: (commit, released at[, broken]),
    in any order. Only new code counts: a point whose commit was already released (the same commit again, or an older
    one, as in a rollback) is not a release.

    Each release ships the commits since the release before it, each counted once. Points before the period still mark
    where the first release in it begins. The very first release ever has no changes, since everything before it would
    count. With `rollbacks` (a deploy tool's history), a point whose commit is older than the one deployed before it put
    that older code back: the release it replaced gets `rolled_back_at`."""
    ordered = _new_code_only(points)
    releases: list[Release] = []
    made: dict[int, int] = {}  # index in `ordered` -> index in `releases`
    seen: set[str] = set()
    for index, (sha, at, broken) in enumerate(ordered):
        if not since <= at <= until:
            continue
        previous = ordered[index - 1][0] if index else None
        if previous is None:
            shipped = _log(repo, runner, "-n", "1", sha)
            made[index] = len(releases)
            releases.append(Release(at, at if _first_fix(shipped, is_a_fix) is not None else None, (), *_marked(attribution, shipped),
                                    broken=broken, fix_only=_all_fixes(shipped, is_a_fix), shas=frozenset(commit.sha for commit in shipped),
                                    **_firsts(shipped, seen, attribution, is_a_fix).fields()))
            continue
        mainline = _log(repo, runner, sha, f"^{previous}")
        if not mainline:  # nothing new reached production: the commit is older than the one deployed before it
            undone = made.get(index - 1)
            if rollbacks and undone is not None and releases[undone].rolled_back_at is None:
                releases[undone] = replace(releases[undone], rolled_back_at=at)
            continue
        every = _log(repo, runner, sha, f"^{previous}", first_parent=False)
        landed = _landings(repo, runner, mainline)
        fixed = _first_fix(mainline, is_a_fix)
        firsts = _firsts(every, seen, attribution, is_a_fix)
        changes, mine, helped = _shipped([(commit, min(landed.get(commit.sha, commit.committed), at)) for commit in reversed(every)],
                                         attribution, starts, True, seen)
        made[index] = len(releases)
        releases.append(Release(at, min(fixed, at) if fixed is not None else None, changes, mine, helped, broken=broken,
                                fix_only=_all_fixes(mainline, is_a_fix), shas=frozenset(commit.sha for commit in every), **firsts.fields()))
    return releases


def tag_points(repo: str, pattern: str, runner: Runner) -> list[tuple[str, int]]:
    """Tags whose name matches `pattern` (* and ? as in a shell), as (commit, when tagged). Raises GitFailed."""
    ok, output = _git(runner, repo, "for-each-ref", "--format=%(refname:strip=2)%1f%(objectname)%1f%(*objectname)%1f%(creatordate:unix)",
                      "refs/tags")
    if not ok:
        raise GitFailed(NO_TAGS)
    points = []
    for line in output.splitlines():
        parts = line.split(_SEPARATOR)
        if len(parts) != 4 or not fnmatch.fnmatchcase(parts[0], pattern) or not parts[3].strip().isdigit():
            continue
        commit = parts[2] or parts[1]  # an annotated tag points at a tag object; *objectname is its commit
        if _SHA.fullmatch(commit):
            points.append((commit, int(parts[3])))
    return points


def tag_commit(repo: str, tag: str, runner: Runner) -> str | None:
    """The commit a tag points at, if the tag is in this copy of the repository."""
    if not tag or tag.startswith("-") or any(character.isspace() for character in tag):
        return None
    ok, output = _git(runner, repo, "rev-parse", "--verify", "--quiet", f"refs/tags/{tag}^{{commit}}")
    sha = output.strip()
    return sha if ok and _SHA.fullmatch(sha) else None


def has_commit(repo: str, sha: str, runner: Runner) -> bool:
    ok, _ = _git(runner, repo, "cat-file", "-e", f"{sha}^{{commit}}")
    return ok


# ---------- Failures and restores ----------

@dataclass(frozen=True)
class Failure:
    """A release that caused a failure (D3) and its restore (D4). Times in seconds.

    `signal` is the strongest signal that found it (one of SIGNALS), and `commit`, for a revert, the commit it named.
    `restore` is the seconds from the failed release's deploy to the deploy (or incident close) that brought service
    back, the earliest among its signals, or None while it is still broken. `restored_by` is the signal that ended it.
    `fixed_in` is the index of the release that shipped the revert or fix that restored it, and `fixers` those commits;
    both are empty when a rollback, a good re-deploy or an incident close restored it, since no fix commit did."""
    restore: int | None
    signal: str
    commit: str | None = None
    restored_by: str | None = None
    fixed_in: int | None = None
    fixers: tuple[str, ...] = ()


def link_reverts(repo: str, releases: Sequence[Release], runner: Runner) -> list[Release]:
    """Each release with the commits its reverts name, read from the reverts' messages ("This reverts commit <sha>").

    One read-only git call per revert, at most MAX_REVERT_READS in all; a message that can't be read names nothing, so
    that revert is judged by the fix rule like any other fix. Only the named commits are kept, never the message."""
    reads = 0
    linked = []
    for release in releases:
        named: list[tuple[str, str]] = []
        for sha in release.revert_commits:
            if reads >= MAX_REVERT_READS:
                break
            reads += 1
            ok, body = _git(runner, repo, "show", "-s", "--no-color", "--format=%B", sha)
            if ok:
                named += [(commit, sha) for commit in dict.fromkeys(_REVERTS.findall(body))]
        linked.append(replace(release, reverts=tuple(named)) if named else release)
    return linked


def _shipped_by(named: str, owner: dict[str, int]) -> tuple[int | None, str | None]:
    """The release that first shipped the commit a revert names (full or abbreviated), and its full name."""
    if named in owner:
        return owner[named], named
    matches = [sha for sha in owner if sha.startswith(named)]
    return (owner[matches[0]], matches[0]) if len(matches) == 1 else (None, None)


def _found(found: dict[int, Failure], index: int, candidate: Failure) -> None:
    """Adds what one signal says about a failed release. The first signal to find it (the strongest, since signals are
    added strongest first) names the failure; the restore is the earliest that any of its signals gives."""
    current = found.get(index)
    if current is None:
        found[index] = candidate
    elif candidate.restore is not None and (current.restore is None or candidate.restore < current.restore):
        found[index] = replace(current, restore=candidate.restore, restored_by=candidate.restored_by,
                               fixed_in=candidate.fixed_in, fixers=candidate.fixers)


def _restored(signal: str, start: int, end: int | None, fixed_in: int | None = None, fixers: tuple[str, ...] = (),
              commit: str | None = None) -> Failure:
    if end is None:
        return Failure(None, signal, commit)
    return Failure(max(0, end - start), signal, commit, signal, fixed_in, fixers)


def change_failures(releases: Sequence[Release], incidents: Sequence[tuple[int, int | None]] | None = None) -> dict[int, Failure]:
    """Which releases (oldest first) caused a failure, by their index, and when service was back. A release counts
    once, named by its strongest signal:

    1. deploy: it deployed, then a later step of the same run failed. Restored by the next good deploy.
    2. rollback: a later deploy put older code back. Restored by that deploy.
    3. revert: a revert names a commit this release was the first to ship. Restored by the release that shipped the
       revert. A revert shipped in the same release as the commit it undoes blames nothing: nothing broken went out.
    4. incident: with `incidents` (the incident-label answer), an issue opened after it (see `incident_releases`).
       Restored when the issue closed.
    5. rule: without incidents, a fix by the project's rule, in a release whose reverts name nothing, blames the latest
       earlier release that shipped new work, not only fixes. Restored by the release that shipped the fix. A release
       that also ships a fix can still be blamed.

    Signals 2 to 5 count only within 7 days of the release they blame. When several signals find one release, its
    restore is the earliest they give. A fix committed but not yet shipped restores nothing."""
    window = FAILURE_WINDOW_DAYS * DAY_SECONDS
    found: dict[int, Failure] = {}
    for index, release in enumerate(releases):
        if release.broken:
            _found(found, index, _restored("deploy", release.at, release.recovered_at))
    for index, release in enumerate(releases):
        if release.rolled_back_at is not None and 0 <= release.rolled_back_at - release.at <= window:
            _found(found, index, _restored("rollback", release.at, release.rolled_back_at))
    owner: dict[str, int] = {}
    for index, release in enumerate(releases):
        for sha in release.shas:
            owner.setdefault(sha, index)
    for index, release in enumerate(releases):
        for named, revert in release.reverts:
            failed, sha = _shipped_by(named, owner)
            if failed is None or failed >= index or release.at - releases[failed].at > window:
                continue
            _found(found, failed, _restored("revert", releases[failed].at, release.at, index, (revert,), sha))
    if incidents is not None:
        for index, seconds in incident_releases(releases, incidents).items():
            _found(found, index, Failure(seconds, "incident", restored_by="incident" if seconds is not None else None))
        return found
    for index, release in enumerate(releases):
        if release.fix_at is None or release.reverts:
            continue
        failed = next((earlier for earlier in range(index - 1, -1, -1) if not releases[earlier].fix_only), None)
        if failed is None or release.at - releases[failed].at > window:
            continue
        _found(found, failed, _restored("rule", releases[failed].at, release.at, index, release.fix_commits))
    return found


def failures(releases: Sequence[Release], incidents: Sequence[tuple[int, int | None]] | None = None) -> tuple[int, list[int]]:
    """How many releases failed, and the seconds to each restore that is known."""
    found = change_failures(sorted(releases, key=lambda release: release.at), incidents)
    return len(found), [failure.restore for failure in found.values() if failure.restore is not None]


def incident_releases(releases: Sequence[Release], incidents: Sequence[tuple[int, int | None]]) -> dict[int, int | None]:
    """Failures from incidents, by the index of the release that failed (`releases` oldest first), with the seconds to
    its restore, or None while the issue is open.

    Each incident opened within 7 days after a release counts that release as failed, once. Service is back when the
    issue closed: the team's own call that it is."""
    failed: dict[int, int | None] = {}
    for opened, closed in sorted(incidents, key=lambda incident: incident[0]):
        before = [index for index, release in enumerate(releases) if release.at <= opened]
        if not before:
            continue
        index = before[-1]
        if index in failed or opened - releases[index].at > FAILURE_WINDOW_DAYS * DAY_SECONDS:
            continue
        failed[index] = max(0, closed - releases[index].at) if closed is not None else None
    return failed


def incident_failures(releases: Sequence[Release], incidents: Sequence[tuple[int, int | None]]) -> tuple[int, list[int]]:
    """How many releases incidents failed, and the seconds to each restore that is known."""
    return failures(releases, incidents)


WITH, WITHOUT = "withClaude", "withoutClaude"


def _side(marks: dict[str, bool], shas: Sequence[str] | None = None) -> str | None:
    """With Claude when every commit of yours among `shas` (all of yours when None) had Claude's help, without when none
    did; None when there is none of yours, or both kinds."""
    kinds = set(marks.values()) if shas is None else {marks[sha] for sha in shas if sha in marks}
    return WITH if kinds == {True} else WITHOUT if kinds == {False} else None


def failure_side(release: Release, failure: Failure | None) -> str | None:
    """Which of your two columns a release belongs to for change failure rate, or None.

    When a revert named the broken commit, that commit decides: yours with Claude, yours without, or not yours (left
    out). Otherwise the release is with Claude when every commit of yours it shipped had Claude's help, without when none
    did; a release with none of your commits, or both kinds, is left out."""
    marks = dict(release.yours)
    if failure is not None and failure.commit is not None:
        helped = marks.get(failure.commit)
        return None if helped is None else WITH if helped else WITHOUT
    return _side(marks)


NO_FIX = "noFix"


def restore_side(releases: Sequence[Release], failure: Failure) -> str | None:
    """Which of your two columns a restore belongs to for time to restore: the side of the fix that brought service back.

    NO_FIX when no fix commit did (a rollback, a good re-deploy or an incident closed). Otherwise the revert or fix
    commits decide, as in `_side`; a fix found only by a merge's subject (a hotfix branch) is judged by every commit of
    yours its release was the first to ship. None when the fix isn't yours, or mixes both kinds."""
    if failure.restore is None:
        return None
    if failure.fixed_in is None:
        return NO_FIX
    marks = dict(releases[failure.fixed_in].yours)
    return _side(marks, failure.fixers or None)


# ---------- One project ----------

def _hours(seconds: Sequence[int]) -> list[float]:
    return [round(value / HOUR_SECONDS, 2) for value in seconds]


def _git_release(setup: dict[str, Any]) -> dict[str, Any]:
    """The git release answer a project falls back to when its deploy tool or GitHub can't be read."""
    if setup.get("release") == "githubRelease":
        return {**setup, "release": "tag", "tagPattern": "*"}
    if setup.get("release") == "githubDeployment":
        return {**setup, "release": "branch"}
    if setup.get("release") in ("githubActions", "jenkins"):
        return {**setup, "release": "merge"}
    return dict(setup)


def _git_failure(setup: dict[str, Any]) -> dict[str, Any]:
    return {**setup, "failure": "revert"} if setup.get("failure") == "incidentLabel" else dict(setup)


NO_EMAIL = "git has no user.email for this project, so your own commits can't be found"


def your_email(repo: str, runner: Runner) -> str:
    """The person's git email in this repository, or "". Only compared with commit authors; never kept."""
    ok, output = _git(runner, repo, "config", "user.email")
    return output.strip().lower() if ok else ""


def measure_project(path: str, setup: dict[str, Any], until: int, runner: Runner = run,
                    hub: github.GitHub | None = None, work: ClaudeWork | None = None, jenkins: Jenkins | None = None) -> dict[str, Any]:
    """The 90 days up to `until` (ms) of one project, by its setup. Never raises.

    Returns the readings, or {"name", "skipped": reason}. "used" is the setup that was applied: when a deploy tool or GitHub
    was chosen but could not be read, it is the git fallback, and "githubNote" or "jenkinsNote" says why. "evidence" says
    how solid the release count is (see `evidence`). "you" splits the person's own releases into those Claude helped with
    and the rest (`work` is what Claude did in this repository, from the logs); it is None, with "youNote", when the
    person's commits can't be told apart."""
    name = os.path.basename(path.rstrip("/\\")) or path
    if setup.get("release") == "none":
        return {"name": name, "skipped": "you said this project is not deployed"}
    ok, _ = _git(runner, path, "rev-parse", "--git-dir")
    if not ok:
        return {"name": name, "skipped": NOT_A_REPO}
    until_seconds = int(until) // 1000
    since_seconds = until_seconds - DELIVERY_DAYS * DAY_SECONDS
    hub = hub or github.GitHub(runner)
    email = your_email(path, runner)
    attribution = Attribution(path, email, work or ClaudeWork(), runner) if email else None
    # The old "restore" answer is no longer used: service is back when the deploy (or incident close) that undid the
    # failure happened, which the evidence shows.
    used = {key: value for key, value in setup.items() if key != "restore"}
    note, jenkins_note, target, left_out = None, None, None, 0
    if github.needs_github(setup):
        target, problem = hub.target(path)
        if target is None:
            used, note = _git_failure(_git_release(used)), problem
    # Squash merges' PRs are only looked up for a project whose answers already read GitHub.
    starts = SquashStarts(hub, target)
    incidents = None
    if used.get("failure") == "incidentLabel" and target is not None:
        incidents = hub.incidents(target, str(used.get("incidentLabel") or "incident"), since_seconds, until_seconds)
        if incidents is None:
            used, note = _git_failure(used), hub.last_problem or github.FAILED
    try:
        releases: list[Release] | None = None
        if used.get("release") == "jenkins":
            reader = jenkins or Jenkins()
            found = jenkins_releases(path, used, since_seconds, until_seconds, runner, reader, attribution, starts)
            if found is None:
                used, jenkins_note = _git_release(used), reader.last_problem or "Jenkins could not be read"
            else:
                releases, left_out = found
        if releases is None:
            releases = _releases(path, used, since_seconds, until_seconds, runner, hub, target, attribution, starts)
        if releases is None:  # GitHub failed while its releases, deployments or runs were read
            used, note = _git_release(used), hub.last_problem or github.FAILED
            starts = SquashStarts()
            releases = _releases(path, used, since_seconds, until_seconds, runner, hub, None, attribution, starts)
    except GitFailed as failure:
        return {"name": name, "skipped": str(failure)}
    releases = link_reverts(path, sorted(releases, key=lambda release: release.at), runner)
    found = change_failures(releases, incidents)
    failed = {index: failure.restore for index, failure in found.items()}
    proof = evidence(path, setup, used, runner, left_out)
    if "restore" in setup:
        proof["notes"].append(f"Restore time now ends when the fix reached {used.get('environment') or 'production'}; your earlier "
                              "answer to when service is restored is no longer used.")
    still_broken = sorted(releases[index].at for index, failure in found.items() if failure.restore is None)
    if starts.unresolved:
        proof["notes"].append("Squash-merged changes may read shorter than they were, since their PR's first commit wasn't read "
                              "from GitHub.")
    split = proof["level"] == 1
    you = _your_columns(releases, found, split) if attribution else None
    matched = incidents is not None and bool(incidents) or any(
        release.fix_at is not None or release.reverts or release.broken or release.rolled_back_at is not None for release in releases)
    return {"name": name, "used": used, "githubNote": note, "jenkinsNote": jenkins_note, "evidence": proof,
            **_group(releases, failed, lambda release: True, lambda change: True, split),
            "failedBy": {signal: count for signal in SIGNALS if (count := sum(failure.signal == signal for failure in found.values()))},
            "restoredBy": {signal: count for signal in SIGNALS
                           if (count := sum(failure.restored_by == signal for failure in found.values()))},
            "openHours": _hours([max(0, until_seconds - at) for at in still_broken]), "openSince": still_broken,
            "ruleMatched": matched, "fixesNamed": sum(release.fixes_named for release in releases),
            "you": you, "youNote": None if attribution else NO_EMAIL}


def _your_columns(releases: Sequence[Release], found: dict[int, Failure], split: bool) -> dict[str, Any]:
    """Your releases with and without Claude. Deploys and lead time follow D1 and D2: a release is with Claude when any of
    your commits in it had Claude's help, and each commit counts on its own side. Change failure rate follows
    `failure_side`, so "failureReleases" and "failed" may count other releases than "releases". Time to restore follows
    `restore_side`, the side of the fix that brought service back; "restoreNoFix" counts the restores no fix commit made
    (rollbacks, good re-deploys, incidents closed), which are in neither column."""
    failed = {index: failure.restore for index, failure in found.items()}
    columns = {WITH: _group(releases, failed, lambda release: release.with_claude, lambda change: change.assisted, split),
               WITHOUT: _group(releases, failed, lambda release: release.mine and not release.with_claude,
                               lambda change: change.mine and not change.assisted, split)}
    sides = [failure_side(release, found.get(index)) for index, release in enumerate(releases)]
    for group, column in columns.items():
        picked = [index for index, side in enumerate(sides) if side == group]
        column["failureReleases"] = len(picked)
        column["failed"] = sum(index in found for index in picked)
    restores = [(restore_side(releases, failure), failure.restore) for failure in found.values() if failure.restore is not None]
    for group, column in columns.items():
        column["restoreHours"] = _hours([seconds for side, seconds in restores if side == group])
    columns["restoreNoFix"] = sum(1 for side, _ in restores if side == NO_FIX)
    columns["mixed"] = sum(1 for index, (release, side) in enumerate(zip(releases, sides))
                           if side is None and len(set(dict(release.yours).values())) == 2)
    return columns


def jenkins_releases(path: str, setup: dict[str, Any], since: int, until: int, runner: Runner, reader: Jenkins,
                     attribution: Attribution | None = None, starts: SquashStarts | None = None) -> tuple[list[Release], int] | None:
    """Releases from a Jenkins job's builds, and how many UNSTABLE builds in the period were left out. None when Jenkins
    can't be read. Raises GitFailed.

    A SUCCESS build is a deploy. An UNSTABLE build is a deploy that failed when its deploy stages finished and only a later
    stage broke; any other UNSTABLE build is left out, since it can't be told whether it deployed. Other results never
    count. Each deploy ships the commits since the deploy before it, by the commit Jenkins built."""
    builds = reader.builds(str(setup.get("jenkinsUrl") or ""), str(setup.get("jenkinsJob") or ""))
    if builds is None:
        return None
    is_a_fix = fix_rule(setup)
    known: dict[str, bool] = {}

    def commit_of(shas: Sequence[str]) -> str | None:
        for sha in shas:  # a shared library's checkout is recorded too: take the first commit this repository has
            if sha not in known:
                known[sha] = has_commit(path, sha, runner)
            if known[sha]:
                return sha
        return None

    points: list[tuple[str | None, int, bool]] = []
    left_out = stage_calls = 0
    for build in builds:
        if build.finished > until:
            continue
        if build.result == "SUCCESS":
            broken = False
        elif build.result == "UNSTABLE" and build.finished >= since:
            stage_calls += 1
            if stage_calls > MAX_STAGE_CALLS or reader.unstable(str(setup["jenkinsUrl"]), str(setup["jenkinsJob"]), build.number) != DEPLOYED_THEN_BROKE:
                left_out += 1
                continue
            broken = True
        else:
            continue
        points.append((commit_of(build.shas), build.finished, broken))
    good = sorted(at for _, at, broken in points if not broken)
    marked = _in_period_and_one_before([point for point in points if point[0] is not None], since, until)
    releases = ranged_releases(path, marked, since, until, is_a_fix, runner, attribution, starts, rollbacks=True)
    # A build whose commit isn't in this copy of the repository still deployed: it counts, with no lead time.
    releases += [Release(at, None, broken=broken) for sha, at, broken in points if sha is None and since <= at <= until]
    releases = [replace(release, recovered_at=next((at for at in good if at > release.at), None)) if release.broken else release
                for release in releases]
    return sorted(releases, key=lambda release: release.at), left_out


def _is_production(setup: dict[str, Any]) -> bool:
    return str(setup.get("environment") or "production").strip().lower() in PRODUCTION


def evidence(path: str, setup: dict[str, Any], used: dict[str, Any], runner: Runner = run, left_out: int = 0) -> dict[str, Any]:
    """How solid the release count is, from the best source that could be read.

    Level 1: a deploy tool's run history. Level 2: the pipeline deploys on every push or PR merge, by its config, so those
    events in git stand for its deploys. Level 3: git and the person's answers only."""
    chosen, applied = setup.get("release"), used.get("release")
    notes: list[str] = []
    if chosen in DEPLOY_TOOLS and applied == chosen:
        if chosen == "jenkins":
            source = f"Jenkins deploy history ({setup.get('jenkinsJob')})"
        elif chosen == "githubActions":
            source = f"GitHub Actions runs of {setup.get('workflow')}"
        else:
            source = f"GitHub deployments to {setup.get('environment') or 'production'}"
        if not _is_production(setup):
            notes.append(f"Measured on {setup.get('environment')} deploys, not production.")
        if left_out:
            notes.append(f"{_plural(left_out, 'unstable build')} left out: Jenkins didn't show that the deploy finished before "
                         "a later step failed.")
        return {"level": 1, "source": source, "notes": notes}
    branch = str(used.get("branch") or "main")
    if chosen in ("githubActions", "jenkins"):
        try:
            ref = branch_ref(path, branch, runner) or main_branch(path, runner)
        except GitFailed:
            ref = None
        kind = pipeline.trigger(path, ref, setup, runner) if ref else pipeline.UNKNOWN
        if kind in (pipeline.PUSH, pipeline.MERGE):
            every = "push" if kind == pipeline.PUSH else "PR merge"
            return {"level": 2, "source": f"the pipeline's trigger (it deploys on every {every}) and merges on {branch} in git", "notes": notes}
        if kind == pipeline.MANUAL:
            notes.append("Deploys are started by hand, so real deploys are probably fewer, and real lead times longer, than shown.")
        elif kind == pipeline.SCHEDULE:
            notes.append("Deploys run on a schedule, so git can't tell when they happened. This counts merges instead.")
    if applied == "tag":
        source = f"tags matching {used.get('tagPattern') or '*'} in git, and your answers"
    elif applied == "githubRelease":
        source = "GitHub releases, and your answers"
    else:
        source = f"merges on {branch} in git, and your answers"
    return {"level": 3, "source": source, "notes": notes}


def _group(releases: Sequence[Release], failed: dict[int, int | None], keep: Callable[[Release], bool],
           keep_change: Callable[[Change], bool] = lambda change: True, split: bool = False) -> dict[str, Any]:
    """The readings of the releases `keep` picks, and the lead times of the changes `keep_change` picks in any release.
    A failed release counts in the group of the release that failed.

    Lead time is per change: from when it was written to the release that first shipped it. With `split` (a real deploy
    history), it is also told in two parts: written to merged, and merged to deployed."""
    picked = [index for index, release in enumerate(releases) if keep(release)]
    changes = [(release.at, change) for release in releases for change in release.changes if keep_change(change)]
    restores = [seconds for index in picked if index in failed and (seconds := failed[index]) is not None]
    group = {"releases": len(picked), "perWeek": round(len(picked) / WEEKS, 2),
             "leadHours": _hours([max(0, at - change.authored) for at, change in changes]),
             "leadReleases": len({at for at, _ in changes}),
             "failed": sum(1 for index in picked if index in failed), "restoreHours": _hours(restores)}
    if split:
        group["toMergeHours"] = _hours([max(0, change.landed - change.authored) for _, change in changes])
        group["toDeployHours"] = _hours([max(0, at - change.landed) for at, change in changes])
    return group


def _in_period_and_one_before(points: Sequence[Any], since: int, until: int) -> list[Any]:
    """The points in the period, and the last one before it, which marks where the first release in it begins."""
    ordered = sorted(points, key=lambda point: point[1])
    before = [point for point in ordered if point[1] < since][-1:]
    return before + [point for point in ordered if since <= point[1] <= until]


def _releases(path: str, setup: dict[str, Any], since: int, until: int, runner: Runner, hub: github.GitHub | None,
              target: github.Target | None, attribution: Attribution | None = None, starts: SquashStarts | None = None) -> list[Release] | None:
    """The releases by the setup's release answer. None when GitHub was needed and failed. Raises GitFailed."""
    is_a_fix = fix_rule(setup)
    release = setup.get("release")
    if release == "tag":
        return ranged_releases(path, tag_points(path, str(setup.get("tagPattern") or "*"), runner), since, until, is_a_fix, runner, attribution, starts)
    if release == "githubRelease" and hub is not None and target is not None:
        found = hub.releases(target)
        if found is None:
            return None
        resolved = [(tag_commit(path, tag, runner), at) for tag, at in _in_period_and_one_before(found, since, until)]
        return _with_unknown(ranged_releases(path, [(sha, at) for sha, at in resolved if sha], since, until, is_a_fix, runner, attribution, starts),
                             [at for sha, at in resolved if not sha and since <= at <= until])
    if release == "githubActions" and hub is not None and target is not None:
        found = hub.workflow_runs(target, str(setup.get("workflow") or ""), since, until)
        if found is None:
            return None
        resolved = [(sha if has_commit(path, sha, runner) else None, at) for sha, at in _in_period_and_one_before(found, since, until)]
        return _with_unknown(ranged_releases(path, [(sha, at) for sha, at in resolved if sha], since, until, is_a_fix, runner, attribution, starts,
                                             rollbacks=True),
                             [at for sha, at in resolved if not sha and since <= at <= until])
    if release == "githubDeployment" and hub is not None and target is not None:
        found = hub.deployments(target, str(setup.get("environment") or "production"), since, until)
        if found is None:
            return None
        resolved = [(sha if has_commit(path, sha, runner) else None, at) for sha, at in _in_period_and_one_before(found, since, until)]
        return _with_unknown(ranged_releases(path, [(sha, at) for sha, at in resolved if sha], since, until, is_a_fix, runner, attribution, starts,
                                             rollbacks=True),
                             [at for sha, at in resolved if not sha and since <= at <= until])
    # "merge" and "branch": every first-parent commit on the production branch is a release.
    wanted = str(setup.get("branch") or "").strip()
    ref = branch_ref(path, wanted, runner) if wanted else main_branch(path, runner)
    if ref is None:
        raise GitFailed(NO_BRANCH if wanted else NO_MAIN)
    return branch_releases(path, ref, since, until, is_a_fix, runner, attribution, starts)


def _with_unknown(releases: list[Release], unknown: Sequence[int]) -> list[Release]:
    """A release whose commit isn't in this copy of the repository still reached production: it counts, with no lead
    time and no fixes. Fetching the repository makes it complete."""
    return sorted([*releases, *(Release(at, None) for at in unknown)], key=lambda release: release.at)


# ---------- Turning the readings into the four metrics ----------

def _number(value: float) -> str:
    """One decimal under 10, whole numbers otherwise."""
    text = f"{value:.1f}" if value < 10 else f"{round(value):,}"
    return text[:-2] if text.endswith(".0") else text


def _plural(count: float, word: str, many: str = "") -> str:
    text = _number(count)
    return f"{text} {word}" if text == "1" else f"{text} {many or word + 's'}"


def _numbers(values: Any) -> list[float]:
    if not isinstance(values, list):
        return []
    return [float(value) for value in values if isinstance(value, (int, float)) and not isinstance(value, bool)]


def _count(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else 0


def releases_phrase(setup: dict[str, Any]) -> str:
    """What a release is for this project, in a few words."""
    release = setup.get("release")
    if release == "tag":
        return f"tags matching {setup.get('tagPattern') or '*'}"
    if release == "githubRelease":
        return "GitHub releases"
    if release == "githubDeployment":
        return f"successful GitHub deployments to {setup.get('environment') or 'production'}"
    if release == "githubActions":
        return f"successful runs of the {setup.get('workflow')} workflow, deploying to {setup.get('environment') or 'production'}"
    if release == "jenkins":
        return f"successful builds of the Jenkins job {setup.get('jenkinsJob')}, deploying to {setup.get('environment') or 'production'}"
    branch = setup.get("branch") or "main"
    return f"merges and pushes to {branch}" if release == "merge" else f"pushes to the {branch} branch"


def failures_phrase(setup: dict[str, Any]) -> str:
    failure = setup.get("failure")
    if failure == "hotfixBranch":
        return f"a merge of a {setup.get('hotfixPrefix') or 'hotfix/'} branch"
    if failure == "keywords":
        return "a commit mentioning " + " or ".join(f'"{word}"' for word in setup.get("keywords") or [])
    if failure == "incidentLabel":
        return f'a GitHub issue labelled "{setup.get("incidentLabel") or "incident"}"'
    return "a revert or a hotfix"


def project_metrics(reading: dict[str, Any]) -> dict[str, tuple[int, float | None, str]]:
    """The four DORA metrics of one project as (instances, value, why). Values are releases a week, hours, percent and hours."""
    setup = reading.get("used") or {}
    period = f"the last {DELIVERY_DAYS} days"
    what = releases_phrase(setup)
    releases, failed = _count(reading.get("releases")), _count(reading.get("failed"))
    leads, restores = _numbers(reading.get("leadHours")), _numbers(reading.get("restoreHours"))
    rates = _numbers([reading.get("perWeek")])
    if not releases:
        nothing = f"No releases ({what}) in {period}."
        # A project that released nothing is a real answer: none a week.
        return {"deployFrequency": (1, 0.0, nothing), "leadTime": (0, None, nothing),
                "changeFailure": (0, None, nothing), "timeToRestore": (0, None, nothing)}

    frequency = rates[0] if rates else releases / WEEKS
    frequency_why = f"{_plural(releases, 'release')} ({what}) in {period}: {_plural(frequency, 'time')} a week."

    lead = statistics.median(leads) if leads else None
    place = str(setup.get("environment") or "production")  # kept when a deploy tool fell back to git
    carried = _count(reading.get("leadReleases"))
    within = f" in {_plural(carried, 'release')}" if carried else ""
    lead_why = (f"Your changes typically reached {place} {number_text(lead, 'hours')} after they were written (the middle of "
                f"{_plural(len(leads), 'commit')}{within}, {period})."
                if lead is not None
                else f"No commit in {period} shows when its work began: each was written and committed straight on the branch at once.")
    to_merge, to_deploy = _numbers(reading.get("toMergeHours")), _numbers(reading.get("toDeployHours"))
    if lead is not None and to_merge and to_deploy:
        lead_why += (f" Writing to merged: {number_text(statistics.median(to_merge), 'hours')}. Merged to deployed: "
                     f"{number_text(statistics.median(to_deploy), 'hours')}. These are separate middles, so they need not add up "
                     "to the total.")

    judged = _count(reading.get("failureReleases")) if "failureReleases" in reading else releases
    failure, failure_why = change_failure(reading, setup, judged, failed)

    restore, restore_why = time_to_restore(reading, setup, restores, failed)

    return {"deployFrequency": (releases, frequency, frequency_why), "leadTime": (len(leads), lead, lead_why),
            "changeFailure": (judged, failure, failure_why), "timeToRestore": (len(restores), restore, restore_why)}


_RESTORE_WORDS = {"deploy": ("next good deploy", "next good deploys"), "rollback": ("rollback", "rollbacks"),
                  "revert": ("revert shipped", "reverts shipped"), "incident": ("incident closed", "incidents closed"),
                  "rule": ("fix shipped", "fixes shipped")}


def _span(hours: float) -> str:
    """How long, as a person would say it: hours under two days, days after."""
    return number_text(hours, "hours") if hours < 48 else number_text(hours / 24, "days")


def _day(seconds: int) -> str:
    when = datetime.fromtimestamp(seconds, timezone.utc)
    return f"{when.day} {when.strftime('%b')}"


def time_to_restore(reading: dict[str, Any], setup: dict[str, Any], restores: Sequence[float], failed: int) -> tuple[float | None, str]:
    """Time to restore service in hours, and why. The middle time needs RESTORE_MINIMUM restores; with fewer, each time
    is told and there is no value, so no level. Failures still broken are never in the middle: they are told on their
    own, with a warning when the oldest has already lasted longer than the middle time."""
    period = f"the last {DELIVERY_DAYS} days"
    restore = statistics.median(restores) if len(restores) >= RESTORE_MINIMUM else None
    if restore is not None:
        counts = reading.get("restoredBy") if isinstance(reading.get("restoredBy"), dict) else {}
        found = [f"{count} {_RESTORE_WORDS[signal][0 if count == 1 else 1]}" for signal in SIGNALS
                 if isinstance(count := counts.get(signal), int) and not isinstance(count, bool) and count > 0]
        why = (f"After a failed release, service was typically back in {number_text(restore, 'hours')} (the middle of "
               f"{_plural(len(restores), 'restore')} in {period})." + (f" Restored by: {', '.join(found)}." if found else ""))
    elif restores:
        times = [number_text(value, "hours") for value in sorted(restores)]
        listed = times[0] if len(times) == 1 else f"{', '.join(times[:-1])} and {times[-1]}"
        why = f"Restored in {listed}. Not enough failures yet for a typical time (needs {RESTORE_MINIMUM})."
    elif failed:
        why = f"{_plural(failed, 'release')} failed, and none is restored yet."
    elif reading.get("ruleMatched") is False:
        why = f"Your rule ({failures_phrase(setup)}) found no failures in {period}, so there is no restore time to show."
    else:
        why = f"No release failed in {period}, so there was nothing to restore."
    open_hours, since = _numbers(reading.get("openHours")), _numbers(reading.get("openSince"))
    if open_hours:
        oldest = max(open_hours)
        released = f" (release of {_day(int(min(since)))})" if since else ""
        why += (f" 1 failure is still not restored after {_span(oldest)}{released}." if len(open_hours) == 1 else
                f" {_plural(len(open_hours), 'failure')} are still not restored, the oldest after {_span(oldest)}{released}.")
        if restore is not None and oldest > restore:
            why += " That is longer than your typical restore, so the middle time looks better than it is."
    return restore, why


_SIGNAL_WORDS = {"deploy": ("deploy that broke after it went out", "deploys that broke after they went out"),
                 "rollback": ("rollback", "rollbacks"), "revert": ("revert", "reverts"), "incident": ("incident", "incidents"),
                 "rule": ("fix by your rule", "fixes by your rule")}


def change_failure(reading: dict[str, Any], setup: dict[str, Any], judged: int, failed: int) -> tuple[float | None, str]:
    """Change failure rate in percent, and why. None, with no level, when there is nothing to judge, or when the fix rule
    matched nothing at all in the period: then 0% would only mean the rule doesn't fit the project."""
    period = f"the last {DELIVERY_DAYS} days"
    if not judged:
        return None, "None of these releases can be told apart as with or without Claude."
    rate = failed * 100 / judged
    if judged < CHANGE_FAILURE_MINIMUM:
        return rate, (f"{failed} of {_plural(judged, 'release')} caused a failure. Not enough releases yet for a rate "
                      f"(needs {CHANGE_FAILURE_MINIMUM}).")
    if failed:
        counts = reading.get("failedBy") if isinstance(reading.get("failedBy"), dict) else {}
        found = [f"{count} {_SIGNAL_WORDS[signal][0 if count == 1 else 1]}" for signal in SIGNALS
                 if isinstance(count := counts.get(signal), int) and not isinstance(count, bool) and count > 0]
        return rate, (f"{failed} of {_plural(judged, 'release')} ({_number(rate)}%) caused a failure in {period}."
                      + (f" Found by: {', '.join(found)}." if found else ""))
    if reading.get("ruleMatched") is not False:
        return rate, f"No release caused a failure your rule ({failures_phrase(setup)}) could see in {period}."
    why = (f"Your rule ({failures_phrase(setup)}) found no failures. Nothing in {period} matched it, so it may not fit how "
           "this project marks fixes.")
    named = _count(reading.get("fixesNamed"))
    keywords = [str(word).lower() for word in setup.get("keywords") or []] if setup.get("failure") == "keywords" else []
    if named >= FIX_HINT_MINIMUM and not any(word.startswith("fix") for word in keywords):
        why += (f" {_plural(named, 'commit')} start{'s' if named == 1 else ''} with fix:. If some of them fixed a problem in a "
                "release, add keywords: fix: in setup.")
    return None, why
