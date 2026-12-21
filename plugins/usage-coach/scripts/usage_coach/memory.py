"""CLAUDE.md files: when one is too long or repeats a rule, and which ones Claude Code loaded into a chat."""
from __future__ import annotations

import re
from collections import Counter
from typing import Any

from .redact import snippet

MAX_LINES = 200
SHORT_LINE = 15
REPEAT_SHOWN = 120  # characters of a repeated rule that are kept
AUTO_MEMORY = "AutoMem"  # Claude's own notes: it writes them, and Claude Code loads only their first 200 lines


def repeated_lines(text: str) -> list[str]:
    """Rules that are there twice. Headings, tables, code and very short lines may repeat."""
    lines: Counter[str] = Counter()
    first: dict[str, str] = {}
    in_code = False
    for line in text.splitlines():
        line = line.strip()
        if line.startswith(("```", "~~~")):
            in_code = not in_code
            continue
        rule = re.sub(r"^(?:[-*+]|\d+[.)])\s+", "", line)
        if in_code or line.startswith(("#", "|")) or len(rule) < SHORT_LINE or not any(letter.isalpha() for letter in rule):
            continue
        key = rule.rstrip(".").casefold()
        lines[key] += 1
        first.setdefault(key, rule)
    return [first[key] for key, count in lines.items() if count > 1]


def describe(path: str, kind: str, text: str) -> dict[str, Any]:
    """What is kept about one instruction file: never its text, only its size and its first repeated rule."""
    repeated = repeated_lines(text)
    return {"path": path, "type": kind, "lines": len(text.splitlines()), "chars": len(text), "repeated": [snippet(repeated[0], REPEAT_SHOWN)] if repeated else []}


class InstructionWatch:
    """The instruction files Claude Code loaded into the main chat, as its log records them. Auto memory is left out."""

    def __init__(self) -> None:
        self.files: dict[str, dict[str, Any]] = {}
        self.recorded = False  # the log says what was loaded (newer Claude Code); otherwise the files on disk stand in

    def see(self, record: dict[str, Any]) -> None:
        attachment = record.get("attachment")
        if record.get("isSidechain") or not isinstance(attachment, dict):
            return
        if attachment.get("type") == "instructions" and isinstance(attachment.get("files"), list):
            self.recorded = True
            for file in attachment["files"]:
                if isinstance(file, dict):
                    self._loaded(file.get("path"), file.get("type"), file.get("content"))
        elif attachment.get("type") == "nested_memory":
            self.recorded = True
            content = attachment.get("content")
            if isinstance(content, dict):
                self._loaded(content.get("path") or attachment.get("path"), content.get("type"), content.get("content"))

    def _loaded(self, path: Any, kind: Any, text: Any) -> None:
        if isinstance(path, str) and path and isinstance(text, str) and kind != AUTO_MEMORY:
            self.files[path] = describe(path, kind if isinstance(kind, str) else "", text)  # a file loaded again holds its latest text
