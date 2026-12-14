"""A small private JSON store."""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from typing import Any


class CoachError(Exception):
    """An error whose message is safe and useful to show to the person."""


def claude_dir() -> Path:
    """Claude Code's own folder. Respects the official override."""
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")


def read_settings(path: Path) -> dict[str, Any]:
    """A settings file that belongs to Claude Code or a project. A missing or damaged one counts as empty."""
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return {}
    return data if isinstance(data, dict) else {}


def _private_folder(path: Path) -> None:
    missing = []
    while not path.exists():
        missing.append(path)
        path = path.parent
    for folder in reversed(missing):
        folder.mkdir(mode=0o700, exist_ok=True)


class Store:
    """Files are readable only by the user, and each is replaced in one step, so a crash never leaves half a file."""

    def __init__(self, root: str | os.PathLike[str]) -> None:
        self.root = Path(root).absolute()

    def write(self, name: str, text: str) -> Path:
        path = self.root / name
        _private_folder(path.parent)
        temporary = path.with_name(f"{path.name}.{os.getpid()}.tmp")
        try:
            with open(os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as file:
                file.write(text.encode("utf-8", "replace"))
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)
        return path

    def write_json(self, name: str, value: Any) -> Path:
        return self.write(name, json.dumps(value, ensure_ascii=False, indent=1) + "\n")

    def read_json(self, name: str, fallback: Any = None) -> Any:
        """Returns `fallback` when the file is missing. A damaged file is an error, never silently replaced."""
        path = self.root / name
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return fallback
        except ValueError:
            raise CoachError(f"{path} is damaged. Move it away and run the coach again.") from None

    def names(self, folder: str) -> list[str]:
        return sorted(path.name for path in (self.root / folder).glob("*.json"))

    def remove_folder(self, name: str) -> None:
        path = self.root / name
        if path.exists():
            shutil.rmtree(path)
