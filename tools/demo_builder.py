"""Building blocks for made-up demo data: Claude Code session logs, git histories and Claude Code settings.

For development and demos only; it is not part of the plugin. Nothing here reads the real ~/.claude folder: every path
is under the root folder it is given. All content is made up.

A session is written with `ChatLog`, step by step, the way Claude Code writes it: the person's messages, Claude's
replies, tool calls with their results, and one model request for each message with its cache numbers. What the
review of each chat should say is written next to the message it is about, so message numbers can never drift.
"""
from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

MINUTE_MS = 60 * 1000
HOUR_MS = 60 * MINUTE_MS
DAY_MS = 24 * HOUR_MS
SYSTEM_TOKENS = 14_000  # the system prompt and tools, cached across sessions
MESSAGE_TOKENS = 900  # what one message of the person's adds to the chat
TOOL_TOKENS = 1_400  # what one tool call and its result add to the chat
SEARCH_CHARS = 16_400  # what one broad search adds to the chat: about 4k tokens, so 5 of them for one request are worth a subagent
REPLY_TOKENS = 500
COMPACTED_TOKENS = 6_000  # what is left of a chat after compaction
FRESH_TOKENS = 40
TOOL_SECONDS = 75  # one tool call with its result, including Claude's thinking before it
ASK_FIELDS = ("restart",)
LEVEL_FIELDS = ("prompting", "steering")


def stamp(at: int) -> str:
    """A log timestamp, as Claude Code writes it."""
    return datetime.fromtimestamp(at / 1000, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


@dataclass
class Turn:
    """One message of the person's, and what the review should say about it."""
    text: str
    correction: str | None = None  # "clear" or "vague"
    bundled: bool = False
    missed: bool = False  # for a bundled message: Claude skipped or half-did one of its asks
    notes: list[tuple[str, str]] = field(default_factory=list)  # (topic, what happened)
    rule: str | None = None
    mistake: str | None = None
    routine: str | None = None
    task: str | None = None  # the goal answer, "yes" or "no", when this message starts a new task later in the chat
    done: str = "no"  # for such a task: does it say how to tell it is finished
    style: str | None = None  # "yes" or "no" when this message asks for a format or style: did it point to an example
    better: dict[str, str] = field(default_factory=dict)  # metric id -> a better way to write this message


@dataclass
class Review:
    """The chat-level answers of the review guide."""
    about: str
    prompting: str
    steering: str
    work: str
    goal: str  # the first message as a task: "yes", "no", or "none" when it is no task
    done: str  # whether the first message, as a task, says how to tell it is finished
    example: str = "none"  # the first message's format or style ask, unless a message sets its own `style`
    restart: str = "none"


class ChatLog:
    """One Claude Code session, written record by record. Times move forward with each step."""

    def __init__(self, id: str, folder: Path, start: int, model: str, *, mode: str | None = None, entrypoint: str | None = None) -> None:
        self.id = id
        self.folder = folder
        self.at = start
        self.model = model
        self.mode = mode
        self.entrypoint = entrypoint
        self.records: list[dict[str, Any]] = []
        self.turns: list[Turn] = []
        self.review: Review | None = None
        self._ids = 0
        self._context = SYSTEM_TOKENS  # tokens in the chat so far
        self._cached = SYSTEM_TOKENS  # tokens of the chat that are in the cache now; the system prompt is shared by sessions
        self._last_request: int | None = None
        self._interrupted = False

    # ---------- records ----------

    def _record(self, kind: str, **fields: Any) -> dict[str, Any]:
        self._ids += 1
        record = {"type": kind, "uuid": f"{self.id}-{self._ids}", "timestamp": stamp(self.at), "isSidechain": False,
                  "cwd": str(self.folder), "sessionId": self.id, **fields}
        if self.entrypoint:
            record["entrypoint"] = self.entrypoint
        if self.mode and kind == "user":
            record["permissionMode"] = self.mode
        self.records.append(record)
        return record

    def _request(self) -> None:
        """One call to the model. The part of the chat that is still cached is read; the rest is written to the cache."""
        cold = self._last_request is not None and self.at - self._last_request > HOUR_MS
        read = 0 if cold else min(self._cached, self._context)
        written = max(self._context - read, 0)
        self._record("assistant", requestId=f"req-{self.id}-{self._ids + 1}", message={
            "role": "assistant", "model": self.model, "content": [],
            "usage": {"input_tokens": FRESH_TOKENS, "cache_read_input_tokens": read, "cache_creation_input_tokens": written}})
        self._cached = self._context
        self._last_request = self.at

    def _tool(self, name: str, given: dict[str, Any], failed: bool = False, output: str = "ok") -> ChatLog:
        self.at += TOOL_SECONDS * 1000
        self._ids += 1
        call = f"toolu-{self.id}-{self._ids}"
        self._record("assistant", message={"role": "assistant", "model": self.model,
                                           "content": [{"type": "tool_use", "id": call, "name": name, "input": given}]})
        self._record("user", message={"role": "user", "content": [{"type": "tool_result", "tool_use_id": call, "is_error": failed, "content": output}]})
        self._context += TOOL_TOKENS
        return self

    def path(self, relative: str) -> str:
        return str(self.folder / relative)

    # ---------- what the person does ----------

    def say(self, text: str, *, wait: int = 2, **review: Any) -> ChatLog:
        """The person sends a message, `wait` minutes after the last step. `review` holds what the review notes about it."""
        if text.lstrip().startswith("/"):
            raise ValueError("A message that starts with / is read as a command, not a message")
        self.at += wait * MINUTE_MS
        self._record("user", origin={"kind": "human"}, message={"role": "user", "content": text})
        self.turns.append(Turn(text, **review))
        self._interrupted = False
        self._context += MESSAGE_TOKENS
        self._request()
        return self

    def stop(self) -> ChatLog:
        """The person presses Esc while Claude works."""
        self.at += 20 * 1000
        self._record("user", message={"role": "user", "content": "[Request interrupted by user]"})
        return self

    def skill(self, name: str) -> ChatLog:
        """The person types /name for one of their own skills: Claude Code logs the command, then a note that loads it."""
        self.at += MINUTE_MS
        self._record("user", origin={"kind": "human"}, message={"role": "user", "content": f"<command-message>{name}</command-message>\n<command-name>/{name}</command-name>"})
        self._record("user", isMeta=True, message={"role": "user", "content": [{"type": "text", "text": f"Base directory for this skill: {self.folder}/.claude/skills/{name}\n\n# Steps"}]})
        return self

    def use_model(self, model: str) -> ChatLog:
        """The person switches the model partway, so the next request can't use the cache."""
        self.model = model
        self._cached = 0
        return self

    def set_mode(self, mode: str | None) -> ChatLog:
        """The permission mode of the person's next messages, such as "plan" or "bypassPermissions"."""
        self.mode = mode
        return self

    # ---------- what Claude does ----------

    def reply(self, text: str) -> ChatLog:
        self.at += 30 * 1000
        self._record("assistant", message={"role": "assistant", "model": self.model, "content": [{"type": "text", "text": text}]})
        self._context += REPLY_TOKENS
        return self

    def read(self, *relative: str, failed: bool = False) -> ChatLog:
        for name in relative:
            self._tool("Read", {"file_path": self.path(name)}, failed, "File does not exist." if failed else "(file content)")
        return self

    def edit(self, *relative: str, failed: bool = False) -> ChatLog:
        for name in relative:
            self._tool("Edit", {"file_path": self.path(name), "old_string": "a", "new_string": "b"}, failed,
                       "String to replace not found in file." if failed else "The file has been updated.")
        return self

    def write(self, *relative: str) -> ChatLog:
        for name in relative:
            self._tool("Write", {"file_path": self.path(name), "content": "(new file)"})
        return self

    def bash(self, command: str, failed: bool = False) -> ChatLog:
        return self._tool("Bash", {"command": command, "description": "Run a command"}, failed, "exit code 1" if failed else "done")

    def grep(self, *patterns: str) -> ChatLog:
        """A broad search across the project: each one lists a few hundred matching lines (SEARCH_CHARS)."""
        for pattern in patterns:
            self._tool("Grep", {"pattern": pattern, "path": str(self.folder), "output_mode": "content"}, output=(f"src/x.js:1: {pattern}\n" * SEARCH_CHARS)[:SEARCH_CHARS])
        return self

    def agent(self, description: str) -> ChatLog:
        return self._tool("Agent", {"description": description, "prompt": description, "subagent_type": "Explore"})

    def plan_done(self) -> ChatLog:
        return self._tool("ExitPlanMode", {"plan": "(the plan)"})

    def mcp(self, server: str, tool: str) -> ChatLog:
        return self._tool(f"mcp__{server}__{tool}", {})

    def compact(self) -> ChatLog:
        """Claude Code shortens a chat that got too long by itself."""
        self.at += MINUTE_MS
        self._record("system", subtype="compact_boundary", compactMetadata={"trigger": "auto"}, content="Conversation compacted")
        self._context = SYSTEM_TOKENS + COMPACTED_TOKENS
        self._cached = 0
        return self

    def wait(self, minutes: int) -> ChatLog:
        self.at += minutes * MINUTE_MS
        return self

    # ---------- the review ----------

    def reviewed(self, about: str, prompting: str, steering: str, work: str, goal: str, done: str, example: str = "none", restart: str = "none") -> ChatLog:
        self.review = Review(about, prompting, steering, work, goal, done, example, restart)
        return self

    def review_lines(self, chat_number: int, first_message: int) -> list[str]:
        """This chat's block of the review, as the review guide asks for it. `first_message` is the number of its first message."""
        if self.review is None:
            raise ValueError(f"Chat {self.id} has no review")
        review = self.review
        lines = [f"# {chat_number}", f"about: {review.about}", *(f"{name}: {getattr(review, name)}" for name in (*LEVEL_FIELDS, "work", *ASK_FIELDS))]
        for index, turn in enumerate(self.turns):
            number = first_message + index
            goal, done = (review.goal, review.done) if index == 0 else (turn.task, turn.done)
            if goal in ("yes", "no"):
                lines.append(f"task {number}: goal {goal}, done {done}")
            style = turn.style if any(other.style for other in self.turns) else review.example if index == 0 else None
            if style in ("yes", "no"):
                lines.append(f"style {number}: example {style}")
            if turn.correction:
                lines.append(f"correction {number}: {turn.correction}")
            if turn.bundled:
                lines.append(f"bundled {number}: missed {'yes' if turn.missed else 'no'}")
            lines += [f"note {number} {topic}: {text}" for topic, text in turn.notes]
            lines += [f"{kind} {number}: {label}" for kind, label in (("rule", turn.rule), ("mistake", turn.mistake), ("routine", turn.routine)) if label]
        return lines

    def save(self, claude: Path) -> Path:
        """Writes the log where Claude Code keeps it: one folder for each project, one file for each session."""
        folder = claude / "projects" / ("-" + str(self.folder).strip("/").replace("/", "-").replace(" ", "-"))
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{self.id}.jsonl"
        path.write_text("\n".join(json.dumps(record, ensure_ascii=False) for record in self.records) + "\n", encoding="utf-8")
        return path


# ---------- git ----------

class GitRepo:
    """A real git repository whose commits carry the dates they are given. It never touches the person's git settings."""

    def __init__(self, folder: Path, home: Path) -> None:
        self.folder = folder
        self.environment = {
            **{key: value for key, value in os.environ.items() if not key.startswith("GIT_")},
            "HOME": str(home), "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull, "LC_ALL": "C",
            "GIT_AUTHOR_NAME": "Demo Developer", "GIT_AUTHOR_EMAIL": "developer@example.com",
            "GIT_COMMITTER_NAME": "Demo Developer", "GIT_COMMITTER_EMAIL": "developer@example.com",
        }
        self._changes = 0

    def git(self, *args: str, authored: int | None = None, committed: int | None = None) -> str:
        environment = dict(self.environment)
        if authored is not None:
            environment["GIT_AUTHOR_DATE"] = f"@{authored // 1000} +0000"
        if committed is not None:
            environment["GIT_COMMITTER_DATE"] = f"@{committed // 1000} +0000"
        done = subprocess.run(["git", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args], cwd=self.folder,
                              env=environment, capture_output=True, encoding="utf-8", check=False)
        if done.returncode:
            raise RuntimeError(f"git {' '.join(args)} failed: {done.stderr.strip()}")
        return done.stdout

    def init(self, at: int) -> GitRepo:
        self.folder.mkdir(parents=True, exist_ok=True)
        self.git("init", "-q", "-b", "main")
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", "Initial commit", authored=at, committed=at)
        return self

    def _change(self, subject: str, at: int) -> None:
        """One small real change, so every commit has content."""
        self._changes += 1
        with open(self.folder / "CHANGELOG.md", "a", encoding="utf-8") as file:
            file.write(f"- {subject}\n")
        self.git("add", "CHANGELOG.md")
        self.git("commit", "-q", "-m", subject, authored=at, committed=at)

    def feature(self, name: str, started: int, merged: int, commits: int = 2) -> GitRepo:
        """A branch whose first commit is at `started`, merged into main with a merge commit at `merged`."""
        if not started < merged:
            raise ValueError("A branch must start before it is merged")
        self.git("checkout", "-q", "-b", name)
        step = (merged - started) // (commits + 1)
        for index in range(commits):
            self._change(f"{name}: part {index + 1}", started + index * step)
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", f"Merge branch '{name}'", name, authored=merged, committed=merged)
        self.git("branch", "-q", "-D", name)
        return self

    def direct(self, subject: str, at: int) -> GitRepo:
        """A commit made straight on main, such as a hotfix or a revert."""
        self._change(subject, at)
        return self


# ---------- files ----------

def write_json(path: Path, data: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return path


def write_text(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def set_changed(path: Path, at: int) -> None:
    """Gives a file the last-changed time `at` (ms), such as a CLAUDE.md nobody touched for months."""
    os.utime(path, (at / 1000, at / 1000))
