"""Runs Claude Code's own /insights, and reads what it saves."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable, Sequence

from .redact import snippet

DAY_SECONDS = 24 * 60 * 60
RUN_LIMIT_SECONDS = 5 * 60
CHECK_LIMIT_SECONDS = 20
REASON_LIMIT = 200
SIGN_IN = "Run `claude auth login` in a terminal to fix it"

Runner = Callable[[Sequence[str], float], "tuple[bool, str]"]


def find_claude(home: Path | None = None) -> str | None:
    """`claude` can be installed and still not be on the PATH, so look in the usual folders too."""
    home = home or Path.home()
    usual = (home / ".local" / "bin", home / ".claude" / "local", Path("/opt/homebrew/bin"), Path("/usr/local/bin"))
    folders = os.pathsep.join([os.environ.get("PATH", ""), *map(str, usual)])
    return shutil.which("claude.exe" if sys.platform == "win32" else "claude", path=folders)


def run(command: Sequence[str], limit: float, folder: Path | None = None) -> tuple[bool, str]:
    """Runs a program without a shell, from `folder` if given. Never raises: a failure is a result."""
    try:
        done = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              timeout=limit, encoding="utf-8", errors="replace", check=False, cwd=folder)
        return done.returncode == 0, done.stdout
    except (OSError, subprocess.SubprocessError):
        return False, ""


@dataclass(frozen=True)
class Facet:
    goal: str
    friction: str
    saved_at: float  # milliseconds
    outcome: str = ""  # such as "mostly_achieved"
    problems: dict[str, int] = field(default_factory=dict)  # how often each kind came up, such as "wrong_approach"


def read_facets(folder: Path) -> dict[str, Facet]:
    """What /insights saved for each session. Its format is not documented, so anything unexpected is skipped."""
    facets = {}
    for path in sorted((folder / "facets").glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            saved_at = path.stat().st_mtime * 1000
        except (OSError, ValueError, RecursionError):
            continue
        if isinstance(data, dict) and isinstance(data.get("session_id"), str):
            goal, friction, outcome = (data.get(key) if isinstance(data.get(key), str) else "" for key in ("underlying_goal", "friction_detail", "outcome"))
            counts = data.get("friction_counts")
            problems = {kind: count for kind, count in counts.items() if isinstance(count, int) and count > 0} if isinstance(counts, dict) else {}
            facets[data["session_id"]] = Facet(goal, friction, saved_at, outcome, problems)
    return facets


def failure_reason(output: str, seconds: float) -> str:
    """Why a run of /insights failed, in words the person can act on. A run stopped at the limit prints nothing."""
    try:
        result = json.loads(output)
    except (ValueError, RecursionError):
        result = None
    if isinstance(result, dict):
        message = result.get("result") if isinstance(result.get("result"), str) else ""
        # `claude auth status` only says that a sign-in is saved, not that Claude still accepts it.
        if result.get("api_error_status") == 401 or result.get("api_error_type") == "authentication_error":
            return f"the sign-in saved for the claude command is no longer accepted. {SIGN_IN}"
        if message.strip():
            return f"the run failed with: {snippet(message, REASON_LIMIT).rstrip('.')}"
    if seconds >= RUN_LIMIT_SECONDS:
        return f"the run took over {RUN_LIMIT_SECONDS // 60} minutes"
    return "the run failed without giving a reason"


def undo_failed_run(folder: Path, before: set[Path], backup: Path | None) -> None:
    """A failed run still writes an empty report over the last one, and a dated copy of it. Puts things back as they were."""
    report = folder / "report.html"
    if report.exists():
        failed = report.read_bytes()
        for copy in set(folder.glob("report-*.html")) - before:
            if copy.read_bytes() == failed:  # anything else is from another run
                copy.unlink(missing_ok=True)
    if backup:
        shutil.copy2(backup, report)
    else:  # left here, it would pass for a recent result the next time
        report.unlink(missing_ok=True)


def refresh_insights(folder: Path, last_activity: int, claude: str | None, runner: Runner = run) -> dict[str, str]:
    """Makes sure there are recent /insights results. The coach works without them.

    Returns a status and a note for the person: "ran", "recent", "saved" (no new run, but earlier results
    are there to use) or "unavailable".
    """
    report = folder / "report.html"
    if report.exists():
        saved = report.stat().st_mtime
        if time.time() - saved < DAY_SECONDS and saved * 1000 >= last_activity:
            return {"status": "recent", "note": "Used the /insights results from the last 24 hours."}

    def not_refreshed(reason: str) -> dict[str, str]:
        # Earlier results still help: a note older than its chat's last message is left out when the chats are read.
        facets = read_facets(folder)
        if facets:
            newest = datetime.fromtimestamp(max(facet.saved_at for facet in facets.values()) / 1000).strftime("%Y-%m-%d")
            return {"status": "saved", "note": f"/insights could not be refreshed: {reason}. Used the results saved up to {newest} instead."}
        return {"status": "unavailable", "note": f"/insights was not used: {reason}. This report comes from the logs alone."}

    if not claude:
        return not_refreshed("the claude command was not found")
    ok, output = runner([claude, "auth", "status"], CHECK_LIMIT_SECONDS)
    if re.search(r'"loggedIn"\s*:\s*false', output):
        return not_refreshed(f"the claude command is not signed in. {SIGN_IN}")
    if not ok:
        return not_refreshed("the claude command could not check its sign-in")
    before = set(folder.glob("report-*.html"))
    backup = folder / "report.html.usage-coach-backup" if report.exists() else None
    if backup:
        shutil.copy2(report, backup)
    try:
        started = time.monotonic()
        ok, output = runner([claude, "-p", "/insights", "--output-format", "json", "--no-session-persistence"], RUN_LIMIT_SECONDS)
        if ok and not re.search(r'"is_error"\s*:\s*true', output):
            return {"status": "ran", "note": "Ran /insights for this report."}
        reason = failure_reason(output, time.monotonic() - started)
        undo_failed_run(folder, before, backup)
        return not_refreshed(reason)
    finally:
        if backup:
            backup.unlink(missing_ok=True)
