"""R1 Work committed: whether a chat's changes to files in a git project were committed afterwards.

Read-only. Git is asked which changed files it ignores, and which commits touched them; no file contents or commit
messages are read or kept. A commit counts when Claude made it in the chat after the last change, or when the person
(their git email) made one that touches those files within a day of the last change."""
from __future__ import annotations

import os
import subprocess
from datetime import datetime, timezone
from typing import Any

from .logs import git_root

LATER_MS = 24 * 60 * 60 * 1000  # how long after the chat the person's own commit still counts
GIT_TIMEOUT = 20  # seconds for one git call
PATH_LIMIT = 500  # files named in one git log call: a chat that changed more is checked on its latest 500


def _git(root: str, *words: str, given: str | None = None) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(["git", "-C", root, *words], input=given, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=GIT_TIMEOUT, check=False)
    except (OSError, subprocess.SubprocessError):
        return None


def _git_time(at: int) -> str:
    return datetime.fromtimestamp(at / 1000, timezone.utc).strftime("%Y-%m-%d %H:%M:%S +0000")


def _not_ignored(root: str, files: dict[str, int]) -> dict[str, int] | None:
    """The files git would track (committed or new), by path relative to the repository. None when git can't say."""
    relative = {os.path.relpath(path, root): at for path, at in files.items()}
    done = _git(root, "check-ignore", "--stdin", given="\n".join(relative) + "\n")
    if done is None or done.returncode not in (0, 1):  # 1: none ignored; anything else: not a repository any more, or no git
        return None
    ignored = set(done.stdout.splitlines())
    return {path: at for path, at in relative.items() if path not in ignored}


def _you_committed(root: str, files: dict[str, int], last: int) -> bool:
    email = _git(root, "config", "user.email")
    if email is None or not email.stdout.strip():
        return False
    latest = sorted(files, key=files.__getitem__, reverse=True)[:PATH_LIMIT]
    done = _git(root, "log", "--all", "--fixed-strings", f"--author={email.stdout.strip()}", f"--since={_git_time(last)}",
                f"--until={_git_time(last + LATER_MS)}", "--format=%H", "--", *latest)
    return done is not None and done.returncode == 0 and bool(done.stdout.strip())


def git_work(work: dict[str, Any]) -> dict[str, Any] | None:
    """{"files", "lastEditAt", "by"} for a chat that changed files git tracks, or None. "by" is "chat" when Claude committed
    after the last change, "you" when the person did within a day, and "" when nobody did."""
    by_root: dict[str, dict[str, int]] = {}
    for path, at in (work.get("editedAt") or {}).items():
        root = git_root(os.path.dirname(path)) if os.path.isabs(path) else None
        if root:
            by_root.setdefault(root, {})[path] = at
    kept = {root: files for root, files in ((root, _not_ignored(root, files)) for root, files in by_root.items()) if files}
    if not kept:
        return None
    commits = work.get("commits") or []
    committed = {"chat"}
    for root, files in kept.items():
        last = max(files.values())
        if any(at >= last for at in commits):
            continue
        committed.add("you" if _you_committed(root, files, last) else "")
    by = "" if "" in committed else "you" if "you" in committed else "chat"
    return {"files": sum(map(len, kept.values())), "lastEditAt": max(at for files in kept.values() for at in files.values()), "by": by}
