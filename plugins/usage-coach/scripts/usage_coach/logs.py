"""Reads Claude Code's session logs."""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

from .activity import CacheWatch, ToolWatch
from .memory import InstructionWatch
from .safety import SecretWatch
from .work import WorkWatch

IDLE_CAP_MS = 5 * 60 * 1000
MEMORY_FILES = ("CLAUDE.md", ".claude/CLAUDE.md", "CLAUDE.local.md")
_ABOVE_FILES = ("CLAUDE.md", "CLAUDE.local.md")  # what Claude Code loads from the folders above the one a chat runs in
_WRAPPERS = re.compile(
    r"<(system-reminder|artifact-view-context|recent-project-folders|local-command-caveat|ide_[a-z_]+)(?:\s[^>]*)?>.*?</\1>", re.DOTALL)
_COMMAND = re.compile(
    r"\s*(?:<(?:command-(?:name|message)|bash-input|bash-stdout|local-command-stdout)>|/[a-z][\w:-]*(?:\s|\Z))", re.IGNORECASE | re.ASCII)
# A message points Claude to its source: an @ mention (the app quotes paths with spaces), a link, a full or home path with
# at least two parts, a path with a folder and a file type, or a file name with a known type. Short relative pairs such
# as "and/or" are not paths.
_POINTED = re.compile(
    r"(?:^|[\s(\"'`])(?:@[\"']?[\w~./-]+|https?://\S+|~?/[\w.-]+/[\w./-]+|[\w~.-]*/[\w./-]*\.[A-Za-z0-9]{1,8}\b|"
    r"[\w-]+\.(?:py|js|jsx|ts|tsx|md|json|ya?ml|toml|html|css|scss|go|rs|java|kt|swift|rb|php|c|h|cpp|cs|sh|sql|txt|csv|"
    r"ipynb|xml|gradle|env|pdf|docx|xlsx|pptx)\b)")
# A very large paste: about two pages of text. Measured on the whole message, before it is shortened.
PASTE_CHARACTERS = 4000
PASTE_LINES = 60
_CONTINUED = "This session is being continued from a previous conversation"
_NOT_TYPED = re.compile(rf"\s*(?:<task-notification>|Caveat:|{_CONTINUED})")


@dataclass(eq=False)
class Turn:
    """One message the person typed. Times are in milliseconds."""
    id: str
    at: int
    text: str
    before: str = ""
    interrupted: bool = False
    active_ms: int = 0
    pointed: bool = False  # points to a file or source
    pasted: bool = False  # holds a very large paste
    paste_chars: int = 0  # for a very large paste: the whole message's length, measured before the text is shortened
    paste_kind: str = ""  # for a very large paste: "log", "code" or "document", see paste_kind()
    work: dict[str, Any] = field(default_factory=dict)  # what Claude did for it: see WorkWatch.request


@dataclass(eq=False)
class Session:
    id: str
    project: str = ""
    name: str = ""
    turns: list[Turn] = field(default_factory=list)
    auto_compactions: int = 0
    last_at: int = 0
    secret_files: list[dict[str, Any]] = field(default_factory=list)  # the turn, what happened, the file's name, and the secrets shown
    unchecked_turns: list[str] = field(default_factory=list)  # sent while permission checks were off
    cold_restarts: list[str] = field(default_factory=list)  # sent after a long break, when the cache was gone
    cache_breaks: list[dict[str, str]] = field(default_factory=list)  # the turn, and the models before and after
    requests: int = 0
    tokens: int = 0  # every token of the main chat's model calls in the period (A5's cost)
    features: list[str] = field(default_factory=list)
    servers: list[str] = field(default_factory=list)
    models: list[str] = field(default_factory=list)  # that answered in the main chat
    files_changed: int = 0
    work: dict[str, Any] = field(default_factory=dict)  # what Claude did in the main chat: see WorkWatch.summary
    continued: bool = False  # goes on with earlier work: typed messages before the period, or copied in by a resume. Its first message here is no first request
    compactions: list[dict[str, int]] = field(default_factory=list)  # each automatic shortening: when, the tokens before, and the tokens dropped
    cold_details: list[dict[str, Any]] = field(default_factory=list)  # each cold restart: its message, the break (ms) and the tokens read again
    # The instruction files Claude Code loaded into the chat (see memory.describe), or None when its log doesn't say
    instructions: list[dict[str, Any]] | None = None
    # R1: the changed files git tracks, the last change to them, and who committed them ("chat", "you" or ""); None when
    # the chat changed no such file. Set at collect from the repositories (see commits.git_work)
    git_work: dict[str, Any] | None = None
    checkout: str | None = None  # the folder that holds the chat's .git: a worktree has its own (set by collect)
    repo: str | None = None  # the repository, the same for all its worktrees (set by collect)

    def to_json(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> Session:
        # A run collected before an upgrade may still hold fields that were since removed, such as tokens_sent and tokens_cached.
        known = {name for name in cls.__dataclass_fields__}
        return cls(**{**{key: value for key, value in data.items() if key in known}, "turns": [Turn(**turn) for turn in data["turns"]]})


@dataclass
class Coverage:
    files: int = 0
    unreadable_files: int = 0
    unreadable_lines: int = 0
    copied_turns: int = 0


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _count(value: Any) -> int:
    """A token count from the logs: a whole number of zero or more, or 0 when it is missing or not a number."""
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else 0


def _text_parts(content: Any) -> list[str]:
    parts = content if isinstance(content, list) else []
    return [part["text"] for part in map(_dict, parts) if part.get("type") == "text" and isinstance(part.get("text"), str)]


def _typed_text(content: Any) -> str | None:
    if isinstance(content, str):
        return content
    if not isinstance(content, list) or any(_dict(part).get("type") == "tool_result" for part in content):
        return None
    return "\n".join(_text_parts(content)) or ("(attachment only)" if content else None)


def classify(record: dict[str, Any]) -> tuple[str, str]:
    """What a log line is to the coach: ("turn" | "command" | "interrupt" | "other", text)."""
    other = ("other", "")
    if record.get("type") != "user" or record.get("isSidechain") or record.get("isMeta") or record.get("isCompactSummary"):
        return other
    raw = _typed_text(_dict(record.get("message")).get("content"))
    if raw is None:
        return other
    if raw.startswith("[Request interrupted"):
        return "interrupt", ""
    # Older versions have no `origin`, so fall back to the shape of the text.
    origin = _dict(record.get("origin")).get("kind")
    if origin:
        typed = origin == "human"
    else:
        typed = not _NOT_TYPED.match(raw) and record.get("turnOrigin") in (None, "", "human")
    text = _WRAPPERS.sub("", raw).strip()
    if not typed or not text:
        return other
    return ("command" if _COMMAND.match(text) else "turn"), text


def is_continuation(record: dict[str, Any]) -> bool:
    """The summary Claude Code writes when a chat is picked up from an earlier one that ran out of room."""
    if record.get("type") != "user":
        return False
    text = _typed_text(_dict(record.get("message")).get("content"))
    return bool(text) and text.lstrip().startswith(_CONTINUED)


# One item of a numbered or bulleted list: "1. ...", "2) ...", "- ...", "* ...", "• ...".
_LIST_ITEM = re.compile(r"^[ \t]*(?:[0-9]{1,2}[.)]|[-*•])[ \t]+\S", re.MULTILINE)
LIST_ITEMS = 3


def is_list(text: str) -> bool:
    """Written as a list of 3 or more items: several asks laid out this way are easy to follow, so they are not a bundle."""
    return len(_LIST_ITEM.findall(text)) >= LIST_ITEMS


# Words that only make sense for git. Merge, pull, fetch and tag are left to _GIT_FILLERS: "merge these" may be about anything.
_GIT_STEPS = frozenset("branch branches commit commits git pr prs push rebase squash stash".split())
# Words that add no other work to a git request. "fix", "check" and "review" are not here: they ask for more than git.
_GIT_FILLERS = frozenset("""
    a add again all also amend an and as author can changes co coauthor committed conflict conflicts could create
    current dev develop existing fetch first fixes for force from github gitlab go ahead in into it its know last latest let lets line
    main master me merge merged message my new no now of ok okay on open origin our please pull raise remote repo repository
    request resolve same tag that the them then these this those to too up update updated upstream us we with without work yes you your
""".split())
_GIT_REFERENCE = re.compile(r"#?[0-9]+|https?://\S+|[\w.@-]+(?:/[\w.@-]+)+")  # a number, a link, or a branch such as feature/login


def is_git_only(text: str) -> bool:
    """Asks for git steps and nothing else, such as "commit and push" or "rebase and update the PR": its goal needs no words.
    Any word that is not about git means there may be other work, so the answer is no. English only."""
    words = [word.strip(".,;:!?()\"'`*").casefold() for word in text.replace("\u2019", "'").split()]
    words = [part for word in words if word for part in ([word] if _GIT_REFERENCE.fullmatch(word) else word.replace("'", "").split("-"))]
    return (any(word in _GIT_STEPS for word in words)
            and all(word in _GIT_STEPS or word in _GIT_FILLERS or _GIT_REFERENCE.fullmatch(word) for word in words))


def points_to_source(text: str) -> bool:
    return bool(_POINTED.search(text))


def is_paste(text: str) -> bool:
    return len(text) >= PASTE_CHARACTERS or text.count("\n") + 1 >= PASTE_LINES


# What a long paste looks like: tool output that exists somewhere as a file, or text copied from a page or a document.
_LOG_LINE = re.compile(r"^\W{0,3}(?:\[?\d{1,4}[-/:.]\d{1,2}[-/:.]\d{1,4}|\[?(?:DEBUG|INFO|WARN|WARNING|ERROR|FATAL|TRACE)\b)|"
                       r"^\s+at [\w.$<>]+\(|^Traceback \(most recent call last\)|^\s+File \"[^\"]+\", line \d+", re.MULTILINE)
_CODE_LINE = re.compile(r"^\s*(?:def |class |import |from \S+ import |function |const |let |var |public |private |#include|package |"
                        r"return\b|if \(|for \(|\}|\{|\]|\[|\"[\w-]+\"\s*:)|[;{]\s*$", re.MULTILINE)
KIND_SHARE = 0.2  # a paste is a log, or code, when at least this share of its lines looks like one


def paste_kind(text: str) -> str:
    """"log", "code" or "document": what a long paste most likely is, so the advice fits it."""
    lines = max(text.count("\n") + 1, 1)
    if len(_LOG_LINE.findall(text)) >= max(3, lines * KIND_SHARE):
        return "log"
    if len(_CODE_LINE.findall(text)) >= max(3, lines * KIND_SHARE):
        return "code"
    return "document"


def git_root(folder: str) -> str | None:
    path = Path(os.path.abspath(folder))
    return next((str(parent) for parent in (path, *path.parents) if (parent / ".git").exists()), None)


_WORKTREES = os.sep + os.path.join(".claude", "worktrees") + os.sep  # where Claude Code puts the worktrees it makes


def git_checkout(folder: str) -> tuple[str | None, str | None]:
    """The checkout a folder is in (the folder holding .git) and its repository, which all its worktrees share.

    In a worktree .git is a file that points into the main repository's .git folder. A worktree Claude Code made and has
    since removed is still known by its path, under .claude/worktrees of the repository."""
    path = os.path.abspath(folder)
    if _WORKTREES in path + os.sep:
        # Checked first: a removed worktree's folder sits inside the repository, which would otherwise be found instead.
        repo, _, rest = (path + os.sep).partition(_WORKTREES)
        name = rest.split(os.sep, 1)[0]
        if name:
            return os.path.join(repo, ".claude", "worktrees", name), repo
    checkout = git_root(folder)
    if checkout is None:
        return None, None
    marker = Path(checkout) / ".git"
    if marker.is_dir():
        return checkout, checkout
    try:
        pointer = marker.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return checkout, checkout
    if not pointer.startswith("gitdir:"):
        return checkout, checkout
    target = Path(pointer[len("gitdir:"):].strip())
    target = target if target.is_absolute() else Path(checkout) / target
    parts = target.resolve(strict=False).parts
    if "worktrees" in parts:
        git_dir = Path(*parts[:len(parts) - parts[::-1].index("worktrees") - 1])
        return checkout, str(git_dir.parent if git_dir.name == ".git" else git_dir)
    return checkout, checkout


def is_inside(folder: str, parent: str) -> bool:
    """Whether the path is somewhere below the parent folder."""
    return os.path.abspath(folder).startswith(os.path.abspath(parent).rstrip(os.sep) + os.sep)


_inside = is_inside


def project_for(folders: list[str]) -> str:
    """The folder that holds the work: the git root, otherwise the top folder the session used."""
    if not folders:
        return ""
    main = Counter(folders).most_common(1)[0][0]
    return git_root(main) or min((folder for folder in folders if folder == main or _inside(main, folder)), key=len)


def is_real_project(folder: str, home: str | None = None, temporary: Iterable[str] | None = None) -> bool:
    """Home, temporary and Claude's own folders are not projects that could hold a CLAUDE.md."""
    home = home or str(Path.home())
    if not folder or not os.path.isdir(folder) or os.path.abspath(folder) == os.path.abspath(home):
        return False
    if temporary is None:
        temporary = (tempfile.gettempdir(), "/tmp", "/private/tmp")
    claude = (os.path.join(home, *parts) for parts in (
        (".claude",), ("Library", "Application Support", "Claude"), ("AppData", "Roaming", "Claude"), (".config", "Claude")))
    return not any(_inside(folder, parent) for parent in (*temporary, *claude))


def has_claude_md(folder: str, home: str | None = None) -> bool:
    """Whether Claude starts a chat in this project with project rules, as Claude Code loads them: a CLAUDE.md file in the project,
    a .md file in its .claude/rules folder, or a CLAUDE.md or CLAUDE.local.md in a folder above it. The walk up stops below the home
    folder, whose own files are about everything, and never reaches the filesystem root, which Claude Code skips."""
    project = Path(os.path.abspath(folder))
    if any((project / name).is_file() for name in MEMORY_FILES):
        return True
    rules = project / ".claude" / "rules"
    try:
        if rules.is_dir() and any(path.is_file() for path in rules.rglob("*.md")):
            return True
    except OSError:  # an unreadable folder holds nothing Claude could load either
        pass
    home_path = Path(os.path.abspath(home or str(Path.home())))
    for parent in project.parents:
        if parent == home_path or parent == parent.parent:
            break
        if any((parent / name).is_file() for name in _ABOVE_FILES):
            return True
    return False


def _born(path: Path) -> float:
    stat = path.stat()
    return getattr(stat, "st_birthtime", stat.st_ctime if sys.platform == "win32" else stat.st_mtime)


def _milliseconds(timestamp: Any) -> int | None:
    try:
        moment = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        return round((moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)).timestamp() * 1000)
    except (AttributeError, ValueError, OverflowError):
        return None


class _Watches:
    """Everything that is followed in one chat besides its messages."""

    def __init__(self, seen: set[str]) -> None:
        self.secrets, self.tools, self.cache, self.work = SecretWatch(), ToolWatch(), CacheWatch(seen), WorkWatch()
        self.instructions = InstructionWatch()
        self.unchecked: list[int] = []

    def save(self, session: Session) -> None:
        def turns(times: list[int]) -> list[str]:
            return list(dict.fromkeys(_turn_at(session, at) for at in times))

        touched: dict[tuple[str, str, str], list[str]] = {}
        for at, happened, name, shown in self.secrets.touched:
            names = touched.setdefault((_turn_at(session, at), happened, name), [])
            names += [secret for secret in shown if secret not in names]
        session.secret_files = [{"turn": turn, "happened": happened, "file": name, "shown": shown} for (turn, happened, name), shown in touched.items()]
        session.unchecked_turns = turns(self.unchecked)
        session.cold_restarts = turns([at for at, _, _ in self.cache.cold])
        details: dict[str, dict[str, Any]] = {}
        for at, gap, tokens in self.cache.cold:
            details.setdefault(_turn_at(session, at), {"turn": _turn_at(session, at), "gap": gap, "tokens": tokens})
        session.cold_details = list(details.values())
        session.cache_breaks = [{"turn": _turn_at(session, at), "before": before, "after": after, "tokens": tokens}
                                for at, before, after, tokens in self.cache.breaks]
        session.requests, session.tokens = self.cache.requests, self.cache.tokens
        session.models, session.files_changed = sorted(self.cache.models), len(self.tools.changed)
        session.features, session.servers = sorted(self.tools.features), sorted(self.tools.servers)
        session.work = self.work.summary()
        session.instructions = list(self.instructions.files.values()) if self.instructions.recorded else None


def _turn_at(session: Session, at: int) -> str:
    """The message Claude was working on at that time."""
    return max((turn for turn in session.turns if turn.at <= at), key=lambda turn: turn.at, default=session.turns[0]).id


def _watch_subagents(path: Path, since: int, until: int, seen: set[str], watches: _Watches, coverage: Coverage) -> None:
    """Subagents have their own logs, next to the log of the chat that started them."""
    for log in sorted(path.with_suffix("").glob("subagents/**/*.jsonl")):
        try:
            with open(log, encoding="utf-8", errors="replace", newline="\n") as file:
                for line in file:
                    try:
                        record = json.loads(line)
                    except (ValueError, RecursionError):
                        continue
                    if not isinstance(record, dict):
                        continue
                    uuid, at = record.get("uuid"), _milliseconds(record.get("timestamp"))
                    if at is None or not since <= at <= until or (isinstance(uuid, str) and uuid in seen):
                        continue
                    if isinstance(uuid, str) and uuid:
                        seen.add(uuid)
                    watches.secrets.see(record, at)
                    watches.tools.see(record, at)
        except OSError:
            coverage.unreadable_files += 1


def _read_file(path: Path, since: int, until: int, seen: set[str], coverage: Coverage) -> tuple[Session, list[str], _Watches]:
    session = Session(id=path.stem)
    watches = _Watches(seen)
    folders: list[str] = []
    previous_at: int | None = None
    current: Turn | None = None
    interrupted, before = False, ""
    # newline="\n": only real line ends split records. U+2028 is legal inside JSON text.
    with open(path, encoding="utf-8", errors="replace", newline="\n") as file:
        for line in file:
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except (ValueError, RecursionError):
                record = None
            if not isinstance(record, dict):
                coverage.unreadable_lines += 1
                continue
            kind, text = classify(record)
            # Only at the start: a summary after a compaction later in the chat doesn't make its first request any less its own.
            if kind == "other" and current is None and is_continuation(record):
                session.continued = True
            uuid = record.get("uuid")
            if isinstance(uuid, str) and uuid:
                if uuid in seen:
                    coverage.copied_turns += kind == "turn"
                    session.continued = session.continued or kind == "turn"
                    continue
                seen.add(uuid)
            at = _milliseconds(record.get("timestamp"))
            if at is None:
                continue
            gap = 0 if previous_at is None else min(max(at - previous_at, 0), IDLE_CAP_MS)
            previous_at = at if previous_at is None else max(previous_at, at)
            session.last_at = max(session.last_at, at)
            in_period = since <= at <= until
            if in_period:
                watches.secrets.see(record, at)
                watches.tools.see(record, at, text if kind == "turn" else None)
                watches.work.see(record, at)
                if record.get("permissionMode") == "bypassPermissions":
                    watches.unchecked.append(at)
            if kind in ("turn", "command"):
                watches.cache.typed()
            if record.get("subtype") == "compact_boundary":
                watches.cache.compacted()
            watches.cache.see(record, at, in_period)
            watches.instructions.see(record)  # also before the period: what was loaded then is still in the chat
            if kind == "turn":
                request = watches.work.typed(at, planning=record.get("permissionMode") == "plan")
                # Reading and typing time before a message belongs to that message.
                current = Turn(uuid if isinstance(uuid, str) and uuid else f"{session.id}:{at}", at, text, before, interrupted, gap,
                               pointed=points_to_source(text), pasted=is_paste(text), work=request)
                if current.pasted:
                    current.paste_chars, current.paste_kind = len(text), paste_kind(text)
                interrupted, before = False, ""
                if in_period:
                    session.turns.append(current)
                    if isinstance(record.get("cwd"), str) and record["cwd"]:
                        folders.append(record["cwd"])
                elif at < since:
                    session.continued = True
                continue
            if current:
                current.active_ms += gap
            if kind == "interrupt":
                interrupted = True
            if record.get("type") == "assistant" and not record.get("isSidechain"):
                before = " ".join(_text_parts(_dict(record.get("message")).get("content"))).strip() or before
            if in_period and record.get("subtype") == "compact_boundary" and _dict(record.get("compactMetadata")).get("trigger") == "auto":
                session.auto_compactions += 1
                found = _dict(record.get("compactMetadata"))
                held, left = _count(found.get("preTokens")), _count(found.get("postTokens"))
                session.compactions.append({"at": at, "before": held, "dropped": max(held - left, 0)})
    return session, folders, watches


def read_sessions(projects: Path, since: int, until: int,
                  include: Callable[[Session], bool] = lambda session: True) -> tuple[list[Session], Coverage]:
    """Reads every session in the period. Records already seen in another file are skipped."""
    # Oldest first, so a copied session loses to its original.
    files = sorted(projects.glob("*/*.jsonl"), key=lambda path: (_born(path), str(path)))
    seen: set[str] = set()
    sessions, coverage = [], Coverage()
    for path in files:
        try:
            session, folders, watches = _read_file(path, since, until, seen, coverage)
        except OSError:
            coverage.unreadable_files += 1
            continue
        coverage.files += 1
        if not session.turns:
            continue
        session.project = project_for(folders)
        session.name = os.path.basename(session.project).strip() or "unknown"
        if not include(session):
            continue
        _watch_subagents(path, since, until, seen, watches, coverage)
        watches.save(session)
        sessions.append(session)
    return sessions, coverage
