"""Follows the requests and tool calls in a log, for the cache and feature metrics. Keeps names and counts only."""
from __future__ import annotations

import re
from typing import Any

BREAK_MS = 60 * 60 * 1000
COACH = "usage-coach"
_COMMAND = re.compile(r"<command-name>/?([^<\s]+)</command-name>")
SKILL_LOADED = "Base directory for this skill"  # Claude Code's own note that loads a skill the person typed


def _text(record: dict[str, Any]) -> str:
    message = record.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, list):
        return " ".join(part["text"] for part in content if isinstance(part, dict) and isinstance(part.get("text"), str))
    return content if isinstance(content, str) else ""


class TypedSkills:
    """Finds the skills the person ran by typing /name. Claude Code logs the command, then a note of its own that loads
    the skill; built-in commands such as /model have no such note. Keeps the skill's name only."""

    def __init__(self) -> None:
        self._command: str | None = None

    def see(self, record: dict[str, Any]) -> str | None:
        """The skill this record shows was typed, if any."""
        if record.get("type") != "user":
            return None
        if record.get("isMeta"):
            command, self._command = self._command, None
            return command if command and SKILL_LOADED in _text(record) else None
        found = _COMMAND.search(_text(record))
        self._command = found[1] if found else None
        return None
PLAN, SKILLS, SUBAGENTS, WORKTREES, COMPACT, HEADLESS = "plan mode", "skills", "subagents", "worktrees", "/compact", "headless runs"
# The model families that cost more than the everyday one, Sonnet. Checked against the Claude price list on 2026-12-14.
TOP_MODELS = {"fable", "mythos", "opus"}
SYNTHETIC = "<synthetic>"
_EDITS = {"Edit": "file_path", "MultiEdit": "file_path", "Write": "file_path", "NotebookEdit": "notebook_path"}
_SUBAGENT_TOOLS = ("Agent", "Task")
# Subagents that come with Claude Code, which Claude starts by itself when it sees fit (docs: sub-agents, checked 2026-12-22).
BUILT_IN_AGENTS = {"", "explore", "plan", "general-purpose", "claude", "statusline-setup", "claude-code-guide", "web-fetch", "fork"}
_ASKS_FOR_AGENT = re.compile(r"\b(?:sub-?agents?|agents?)\b", re.IGNORECASE)


_FAMILIES = ("fable", "mythos", "opus", "sonnet", "haiku")
# claude-opus-5-5, us.anthropic.claude-opus-5-5, claude-sonnet-4-5-20250929, claude-opus-4-1[1m]; and the older claude-3-5-sonnet-20241022.
_NEWER = re.compile(r"claude-(?P<family>[a-z]+)-(?P<major>\d{1,2})(?:-(?P<minor>\d{1,2}))?(?![\d])")
_OLDER = re.compile(r"claude-(?P<major>\d{1,2})(?:-(?P<minor>\d{1,2}))?-(?P<family>[a-z]+)")


def model_label(name: str) -> str:
    """A model's name as people say it, such as "Opus 5.5" for claude-opus-5-5. Anything not recognised is shown as written."""
    lowered = name.lower()
    for pattern in (_NEWER, _OLDER):
        found = pattern.search(lowered)
        if found and found["family"] in _FAMILIES:
            version = found["major"] + (f".{found['minor']}" if found["minor"] else "")
            return f"{found['family'].capitalize()} {version}"
    return name


def _switches_itself(asked: Any) -> bool:
    """A model setting that changes the model by itself partway, such as opusplan."""
    return isinstance(asked, str) and "plan" in asked.lower()


def is_top_model(name: str) -> bool:
    """Works for every spelling of a model's name, such as claude-opus-5-5 and us.anthropic.claude-opus-5-5."""
    return not TOP_MODELS.isdisjoint(re.split(r"[^a-z]+", name.lower()))


def _number(usage: dict[str, Any], key: str) -> int:
    value = usage.get(key)
    return value if isinstance(value, int) and value > 0 else 0


class CacheWatch:
    """Finds where Claude had to read a whole chat again instead of using its cache. Covers the main chat, not subagents."""

    def __init__(self, seen: set[str]) -> None:
        self.requests = 0
        self.cold: list[tuple[int, int, int]] = []  # when a chat went on after a long break, how long the break was, and the tokens written again
        self.breaks: list[tuple[int, str, str, int]] = []  # when the model changed, from which, to which, and the tokens written again
        self.models: set[str] = set()
        self._seen = seen
        self._own = ""
        self._last: tuple[int, str, Any] | None = None  # when, the model that answered, the model that was asked for
        self._typed = False

    def typed(self) -> None:
        self._typed = True

    def compacted(self) -> None:
        """A shortened chat is always written to the cache again, so it is not compared with the one before."""
        self._last = None

    def see(self, record: dict[str, Any], at: int, count: bool) -> None:
        message = record.get("message")
        request = record.get("requestId")
        if record.get("type") != "assistant" or record.get("isSidechain") or not isinstance(message, dict) or not isinstance(request, str):
            return
        usage, model = message.get("usage"), message.get("model")
        # Claude Code writes "<synthetic>" on its own error messages: no model answered, so they are left out.
        if not isinstance(usage, dict) or not isinstance(model, str) or model == SYNTHETIC:
            return
        if request == self._own:  # one request is logged on several lines, with the same numbers on each
            self._last = (at, *self._last[1:]) if self._last else None
            return
        if f"request:{request}" in self._seen:
            return
        self._seen.add(f"request:{request}")
        self._own = request
        read, written = _number(usage, "cache_read_input_tokens"), _number(usage, "cache_creation_input_tokens")
        last, typed, asked = self._last, self._typed, record.get("requestedModel")
        self._last, self._typed = (at, model, asked), False
        if not count:
            return
        self.requests += 1
        self.models.add(model)
        if last is None or written <= read:
            return
        if model != last[1]:
            # When Claude Code itself falls back to another model, the person still asked for the same one. A setting that
            # switches by itself, such as opusplan (Opus to plan, Sonnet to do the work), was the person's choice, so it counts.
            if asked is None or asked != last[2] or _switches_itself(asked):
                self.breaks.append((at, last[1], model, written))
        elif typed and at - last[0] > BREAK_MS:
            self.cold.append((at, at - last[0], written))


class ToolWatch:
    """Which Claude Code features the person chose in a chat, which MCP servers it used, and which files it changed.

    A feature counts only when the person chose it: plan mode they turned on, a skill they typed, a subagent they asked for
    or wrote themselves, a worktree. Claude's own plan tool, the skills it loads by itself and its built-in subagents don't
    count; a skill of the person's own that Claude ran is decided later, from the work summary and the setup."""

    def __init__(self) -> None:
        self.features: set[str] = set()
        self.servers: set[str] = set()
        self.changed: set[str] = set()
        self._typed = TypedSkills()
        self._asked_for_agent = False

    def see(self, record: dict[str, Any], at: int) -> None:
        if record.get("permissionMode") == "plan":
            self.features.add(PLAN)
        if record.get("entrypoint") == "sdk-cli":
            self.features.add(HEADLESS)
        compacted = record.get("compactMetadata")
        if record.get("subtype") == "compact_boundary" and isinstance(compacted, dict) and compacted.get("trigger") == "manual":
            self.features.add(COMPACT)
        message = record.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        typed = self._typed.see(record)
        if typed and COACH not in typed:
            self.features.add(SKILLS)
        if record.get("type") == "user" and not record.get("isMeta"):
            text = _text(record)
            if text.strip() and not _COMMAND.search(text):  # a message the person typed; tool results carry no text
                self._asked_for_agent = bool(_ASKS_FOR_AGENT.search(text))
        for part in content if isinstance(content, list) else []:
            if isinstance(part, dict) and part.get("type") == "tool_use" and isinstance(part.get("name"), str):
                self._tool(part["name"], part["input"] if isinstance(part.get("input"), dict) else {})

    def _tool(self, name: str, given: dict[str, Any]) -> None:
        path = given.get(_EDITS.get(name, ""))
        if isinstance(path, str):
            self.changed.add(path)
        if name in _SUBAGENT_TOOLS:
            kind = str(given.get("subagent_type") or "").strip().lower()
            if self._asked_for_agent or kind not in BUILT_IN_AGENTS:
                self.features.add(SUBAGENTS)
        if name == "EnterWorktree" or given.get("isolation") == "worktree":
            self.features.add(WORKTREES)
        if name.startswith("mcp__"):
            self.servers.add(name.split("__")[1])
