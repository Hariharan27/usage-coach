"""Reads releases, deployments, Actions runs and incident issues from GitHub with the person's own `gh`. Read-only; never raises.

Every call is a GET through `gh api`, so it uses the person's existing sign-in and sends nothing but the request. Only
dates, commit ids and tag names are returned: issue titles and bodies are never asked for.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from .insights import Runner, run

GH_LIMIT_SECONDS = 60
GIT_LIMIT_SECONDS = 20
MAX_DEPLOYMENTS = 200  # each needs one more call for its status
FAILED = "GitHub could not be read"
NOT_INSTALLED = "gh is not installed"
NO_REMOTE = "the project has no origin remote"
NOT_GITHUB = "the origin remote is not on GitHub"
_NAME = re.compile(r"[A-Za-z0-9_.-]{1,100}")
_HOST = re.compile(r"[A-Za-z0-9.-]{1,253}(?::[0-9]{1,5})?")
_SHA = re.compile(r"[0-9a-f]{40}")
_REMOTES = (
    re.compile(r"^https?://(?:[^@/]+@)?(?P<host>[^/]+)/(?P<owner>[^/]+)/(?P<name>[^/]+?)(?:\.git)?/?$"),
    re.compile(r"^ssh://(?:[^@/]+@)?(?P<host>[^/:]+)(?::\d+)?/(?P<owner>[^/]+)/(?P<name>[^/]+?)(?:\.git)?/?$"),
    re.compile(r"^(?:[^@/]+@)?(?P<host>[^:/]+):(?P<owner>[^/]+)/(?P<name>[^/]+?)(?:\.git)?/?$"),
)


@dataclass(frozen=True)
class Target:
    host: str
    owner: str
    name: str

    @property
    def path(self) -> str:
        return f"repos/{self.owner}/{self.name}"

    def __str__(self) -> str:
        return f"{self.owner}/{self.name}"


def needs_github(setup: dict[str, Any]) -> bool:
    return setup.get("release") in ("githubRelease", "githubDeployment", "githubActions") or setup.get("failure") == "incidentLabel"


def parse_remote(url: str) -> Target | None:
    """The GitHub repository a remote URL points at, or None when it is not on GitHub."""
    url = url.strip()
    for pattern in _REMOTES:
        match = pattern.match(url)
        if not match:
            continue
        host, owner, name = match["host"].lower(), match["owner"], match["name"]
        if "github" not in host or not _HOST.fullmatch(host) or not _NAME.fullmatch(owner) or not _NAME.fullmatch(name):
            return None
        return Target(host, owner, name)
    return None


def seconds(stamp: Any) -> int | None:
    """An ISO time from GitHub, such as 2026-12-01T10:00:00Z, in seconds."""
    if not isinstance(stamp, str) or not stamp:
        return None
    try:
        moment = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return int(moment.timestamp())


def _iso(at: int) -> str:
    return datetime.fromtimestamp(at, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _problem(target: Target, ok: bool, output: str, missing: str | None = None) -> str:
    """Why a gh call failed, from the error GitHub sent back. gh prints GitHub's JSON error on standard output.

    `missing` is what a 404 means for this call, when it is more than the repository."""
    if not ok:
        status = re.search(r'"status"\s*:\s*"?(\d{3})', output)
        code = status[1] if status else ""
        if code == "404":
            return missing or f"GitHub has no {target} that your gh account can see"
        if code in ("401", "403"):
            return f"your gh account has no access to {target}, or hit GitHub's rate limit"
    return f"{FAILED} for {target}"


def _rows(output: str) -> list[dict[str, Any]] | None:
    """One JSON object a line, as `--jq '... | tojson'` prints them. None when a line is not one."""
    rows = []
    for line in output.splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            return None
        if not isinstance(row, dict):
            return None
        rows.append(row)
    return rows


class GitHub:
    """One reader for a whole run: whether gh is signed in is checked once for each host."""

    def __init__(self, runner: Runner = run) -> None:
        self.runner = runner
        self._ready: dict[str, str | None] = {}
        self.last_problem: str | None = None

    def _gh(self, host: str, *args: str) -> tuple[bool, str]:
        return self.runner(["gh", "api", "--hostname", host, "-X", "GET", *args], GH_LIMIT_SECONDS)

    def problem(self, host: str) -> str | None:
        """None when gh can read `host`, otherwise why not."""
        if host not in self._ready:
            ok, _ = self.runner(["gh", "--version"], GH_LIMIT_SECONDS)
            if not ok:
                self._ready[host] = NOT_INSTALLED
            else:
                signed_in, _ = self.runner(["gh", "auth", "status", "--hostname", host], GH_LIMIT_SECONDS)
                self._ready[host] = None if signed_in else f"gh is not signed in to {host}"
        return self._ready[host]

    def target(self, repo: str) -> tuple[Target | None, str]:
        """The project's GitHub repository when gh can read it, or None and why not."""
        ok, output = self.runner(["git", "-C", repo, "remote", "get-url", "origin"], GIT_LIMIT_SECONDS)
        if not ok or not output.strip():
            return None, NO_REMOTE
        target = parse_remote(output)
        if target is None:
            return None, NOT_GITHUB
        problem = self.problem(target.host)
        return (None, problem) if problem else (target, "")

    def _read(self, target: Target, *args: str, missing: str | None = None) -> list[dict[str, Any]] | None:
        ok, output = self._gh(target.host, *args)
        rows = _rows(output) if ok else None
        if rows is None:
            self.last_problem = _problem(target, ok, output, missing)
        return rows

    def releases(self, target: Target) -> list[tuple[str, int]] | None:
        """Published releases, drafts and pre-releases left out, as (tag, published at), oldest first. None on failure."""
        rows = self._read(target, "--paginate", f"{target.path}/releases", "-f", "per_page=100", "--jq",
                          ".[] | select(.draft | not) | select(.prerelease | not) | {tag: .tag_name, at: .published_at} | tojson")
        if rows is None:
            return None
        found = [(row["tag"], at) for row in rows if isinstance(row.get("tag"), str) and (at := seconds(row.get("at"))) is not None]
        return sorted(found, key=lambda release: release[1])

    def deployments(self, target: Target, environment: str, since: int, until: int) -> list[tuple[str, int]] | None:
        """Deployments to `environment` whose latest status is success, as (commit, created at), oldest first.

        The one just before `since` is kept too, so the first deployment in the period knows what it shipped. None on failure."""
        rows = self._read(target, "--paginate", f"{target.path}/deployments", "-f", f"environment={environment}", "-f", "per_page=100",
                          "--jq", ".[] | {id: .id, sha: .sha, at: .created_at} | tojson")
        if rows is None:
            return None
        listed = sorted(((row["id"], row["sha"], at) for row in rows
                         if isinstance(row.get("id"), int) and isinstance(row.get("sha"), str) and _SHA.fullmatch(row["sha"])
                         and (at := seconds(row.get("at"))) is not None and at <= until), key=lambda deployment: deployment[2])
        before = [deployment for deployment in listed if deployment[2] < since]
        wanted = [deployment for deployment in listed if deployment[2] >= since][-MAX_DEPLOYMENTS:]
        found = []
        # Walk back from the newest before the period until one succeeded: that is where the first one in it begins.
        for deployment in [*wanted, *reversed(before)]:
            ok, output = self._gh(target.host, f"{target.path}/deployments/{deployment[0]}/statuses", "-f", "per_page=1", "--jq", ".[0].state // \"\"")
            if not ok:
                self.last_problem = _problem(target, ok, output)
                return None
            if output.strip() == "success":
                found.append((deployment[1], deployment[2]))
                if deployment[2] < since:
                    break
        return sorted(found, key=lambda deployment: deployment[1])

    def workflow_runs(self, target: Target, workflow: str, since: int, until: int) -> list[tuple[str, int]] | None:
        """Successful runs of one workflow, as (commit, finished at), oldest first. None on failure.

        The newest successful run before `since` is kept too, so the first run in the period knows what it shipped."""
        path = f"{target.path}/actions/workflows/{workflow}/runs"
        missing = f"GitHub has no workflow {workflow} in {target}, or your gh account can't see it"
        jq = ".workflow_runs[] | {sha: .head_sha, at: .updated_at} | tojson"
        rows = self._read(target, "--paginate", path, "-f", "status=success", "-f", f"created={_iso(since)}..{_iso(until)}",
                          "-f", "per_page=100", "--jq", jq, missing=missing)
        if rows is None:
            return None
        before = self._read(target, path, "-f", "status=success", "-f", f"created=<{_iso(since)}", "-f", "per_page=1", "--jq", jq,
                            missing=missing)
        if before is None:
            return None
        found = {(row["sha"], at) for row in [*before, *rows] if isinstance(row.get("sha"), str) and _SHA.fullmatch(row["sha"])
                 and (at := seconds(row.get("at"))) is not None and at <= until}
        return sorted(found, key=lambda run: run[1])

    def pull_start(self, target: Target, sha: str) -> tuple[bool, int | None]:
        """When the work in the merged PR that brought `sha` in began: the earliest author time of its commits.

        (True, None) when the commit came in through no merged PR; (False, None) when GitHub failed."""
        if not _SHA.fullmatch(sha):
            return True, None
        pulls = self._read(target, f"{target.path}/commits/{sha}/pulls", "-f", "per_page=100", "--jq",
                           ".[] | select(.merged_at != null) | {number: .number, merge: .merge_commit_sha} | tojson")
        if pulls is None:
            return False, None
        numbers = [row["number"] for row in pulls if isinstance(row.get("number"), int) and not isinstance(row.get("number"), bool)]
        if not numbers:
            return True, None
        # The PR this commit is the merge of, when there is one; otherwise the first merged PR GitHub lists for it.
        number = next((row["number"] for row in pulls if row.get("merge") == sha and row.get("number") in numbers), numbers[0])
        commits = self._read(target, "--paginate", f"{target.path}/pulls/{number}/commits", "-f", "per_page=100", "--jq",
                             ".[] | {at: .commit.author.date} | tojson")
        if commits is None:
            return False, None
        times = [at for row in commits if (at := seconds(row.get("at"))) is not None]
        return True, (min(times) if times else None)

    def incidents(self, target: Target, label: str, since: int, until: int) -> list[tuple[int, int | None]] | None:
        """Issues (not pull requests) with `label` opened in the period, as (opened, closed or None). None on failure."""
        rows = self._read(target, "--paginate", f"{target.path}/issues", "-f", f"labels={label}", "-f", "state=all", "-f", f"since={_iso(since)}",
                          "-f", "per_page=100", "--jq", ".[] | select(.pull_request == null) | {opened: .created_at, closed: .closed_at} | tojson")
        if rows is None:
            return None
        found = []
        for row in rows:
            opened = seconds(row.get("opened"))
            if opened is not None and since <= opened <= until:
                found.append((opened, seconds(row.get("closed"))))
        return sorted(found, key=lambda incident: incident[0])
