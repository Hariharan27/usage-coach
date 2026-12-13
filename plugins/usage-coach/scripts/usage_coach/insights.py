"""Runs Claude Code's own /insights, and reads what it saves."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

DAY_SECONDS = 24 * 60 * 60
RUN_LIMIT_SECONDS = 5 * 60
CHECK_LIMIT_SECONDS = 20

Runner = Callable[[Sequence[str], float], "tuple[bool, str]"]


def find_claude(home: Path | None = None) -> str | None:
    """`claude` can be installed and still not be on the PATH, so look in the usual folders too."""
    home = home or Path.home()
    usual = (home / ".local" / "bin", home / ".claude" / "local", Path("/opt/homebrew/bin"), Path("/usr/local/bin"))
    folders = os.pathsep.join([os.environ.get("PATH", ""), *map(str, usual)])
    return shutil.which("claude.exe" if sys.platform == "win32" else "claude", path=folders)


def run(command: Sequence[str], limit: float) -> tuple[bool, str]:
    """Runs a program without a shell. Never raises: a failure is a result."""
    try:
        done = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              timeout=limit, encoding="utf-8", errors="replace", check=False)
        return done.returncode == 0, done.stdout
    except (OSError, subprocess.SubprocessError):
        return False, ""


@dataclass(frozen=True)
class Facet:
    goal: str
    friction: str
    saved_at: float  # milliseconds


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
            goal, friction = (data.get(key) if isinstance(data.get(key), str) else "" for key in ("underlying_goal", "friction_detail"))
            facets[data["session_id"]] = Facet(goal, friction, saved_at)
    return facets


def refresh_insights(folder: Path, last_activity: int, claude: str | None, runner: Runner = run) -> dict[str, str]:
    """Makes sure there are recent /insights results. The coach works without them.

    Returns a status ("ran", "recent" or "unavailable") and a note for the person.
    """
    report = folder / "report.html"
    if report.exists():
        saved = report.stat().st_mtime
        if time.time() - saved < DAY_SECONDS and saved * 1000 >= last_activity:
            return {"status": "recent", "note": "Used the /insights results from the last 24 hours."}

    def unavailable(reason: str) -> dict[str, str]:
        return {"status": "unavailable", "note": f"/insights was not used: {reason}. This report comes from the logs alone."}

    if not claude:
        return unavailable("the claude command was not found")
    ok, output = runner([claude, "auth", "status"], CHECK_LIMIT_SECONDS)
    if not ok or re.search(r'"loggedIn"\s*:\s*false', output):
        return unavailable("the claude command is not signed in")
    # A failed run can replace the person's latest report, so keep a copy and put it back.
    backup = folder / "report.html.usage-coach-backup"
    had_report = report.exists()
    if had_report:
        shutil.copy2(report, backup)
    try:
        ok, output = runner([claude, "-p", "/insights", "--output-format", "json", "--no-session-persistence"], RUN_LIMIT_SECONDS)
        if ok and not re.search(r'"is_error"\s*:\s*true', output):
            return {"status": "ran", "note": "Ran /insights for this report."}
        if had_report:
            shutil.copy2(backup, report)
        return unavailable("the run failed or took over 5 minutes")
    finally:
        backup.unlink(missing_ok=True)
