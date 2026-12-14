"""What Claude needs to suggest a CLAUDE.md. Nothing here writes to a project."""
from __future__ import annotations

import json
import os
from collections import Counter
from pathlib import Path
from typing import Any

from .logs import git_root
from .redact import redact, snippet
from .review import Chat
from .store import claude_dir

PERSONAL = "personal"
MAX_PROJECTS = 3
MAX_NAMES = 40
MAX_GOALS = 12
README_CHARACTERS = 1500
MEMORY_CHARACTERS = 6000


def _read(path: Path, limit: int) -> str:
    try:
        with open(path, encoding="utf-8", errors="replace") as file:
            return file.read(limit)
    except OSError:
        return ""


def _scripts(folder: Path) -> dict[str, str]:
    """The commands in package.json, which are often what a CLAUDE.md should name."""
    try:
        scripts = json.loads(_read(folder / "package.json", 200_000) or "{}")["scripts"]
        return {snippet(str(name), 60): snippet(str(command), 120) for name, command in list(scripts.items())[:15]}
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        return {}


def _file_names(folder: Path) -> list[str]:
    try:
        entries = sorted(os.scandir(folder), key=lambda entry: entry.name.lower())
        return [entry.name + ("/" if entry.is_dir() else "") for entry in entries if not entry.name.startswith(".")][:MAX_NAMES]
    except OSError:
        return []


def project_targets(projects: list[dict[str, Any]], chats: list[Chat], reviews: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """The most used projects without a CLAUDE.md, with facts for a draft: file names, README, commands, and the person's own work there."""
    messages = Counter(chat.session.project for chat in chats for _ in chat.items)
    missing = sorted((project for project in projects if not project["covered"]), key=lambda project: -messages[project["folder"]])
    targets = []
    for number, project in enumerate(missing[:MAX_PROJECTS], 1):
        folder = Path(project["folder"])
        own = [reviews[chat.key] for chat in chats if chat.session.project == project["folder"]]
        readme = next((path for path in sorted(folder.glob("*")) if path.name.lower() in ("readme.md", "readme", "readme.txt", "readme.rst")), None)
        targets.append({
            "draft": str(number), "label": project["name"], "path": str(folder / "CLAUDE.md"), "exists": False, "inGit": git_root(str(folder)) is not None,
            "files": _file_names(folder), "readmeStart": redact(_read(readme, README_CHARACTERS)).strip() if readme else "", "commands": _scripts(folder),
            "tasksHere": list(dict.fromkeys(review["about"] for review in own))[:MAX_GOALS],
            "rulesTypedHere": list(dict.fromkeys(entry["label"] for review in own for entry in review["rule"])),
        })
    return targets


def personal_target(rules: list[str]) -> dict[str, Any]:
    """The person's own CLAUDE.md, which Claude Code reads in every project. It covers the rules they typed in two or more chats.

    What the file already says is included, so the coach never suggests the same line twice.
    """
    path = claude_dir() / "CLAUDE.md"
    return {"draft": PERSONAL, "label": "all your projects", "path": str(path), "exists": path.exists(), "inGit": False,
            "rulesToCover": rules, "alreadyInFile": redact(_read(path, MEMORY_CHARACTERS)).strip()}
