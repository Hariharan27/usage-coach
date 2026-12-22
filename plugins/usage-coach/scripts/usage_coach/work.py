"""Follows how a chat did its work: which files it changed, whether it read and planned first, and how it checked,
committed and searched. Keeps file names, times and counts only, never message or command text."""
from __future__ import annotations

import os
import re
import shlex
import tempfile
from collections import Counter
from functools import lru_cache
from typing import Any

from .activity import COACH, TypedSkills
from .redact import snippet
from .safety import without_heredocs

_CHANGES = {"Edit": "file_path", "MultiEdit": "file_path", "Write": "file_path", "NotebookEdit": "notebook_path"}
_PLAN_TOOLS = {"EnterPlanMode", "ExitPlanMode"}
_DELEGATES = {"Agent", "Task"}
_SEARCH_TOOLS = {"Grep", "Glob"}
_SEARCHERS = {"grep", "egrep", "fgrep", "rg", "ag", "ack", "find"}
# Shell commands that show a file's content. Claude often reads a file this way instead of with the Read tool.
IMAGE_CHARS = 6_400  # an image Claude looked at, counted like about 1,600 tokens of text
_VIEWERS = {"cat", "head", "tail", "sed", "awk", "less", "more", "bat", "nl", "grep", "egrep", "fgrep", "rg", "diff"}
_OPERATORS = "();<>|&\n"
# Words that run the next word as the command, such as `sudo pytest` or `env CI=1 npm test`.
_PREFIXES = {"sudo", "command", "time", "nohup", "nice", "env", "exec", "then", "do", "else", "{", "!"}
_ASSIGNMENT = re.compile(r"[A-Za-z_]\w*=")
_TEMP_ROOTS = ("/tmp", "/private/tmp", "/var/folders", "/private/var/folders")

# A command that runs tests, lint, a type check or a build. It is matched with `match` against one simple command
# (no `&&`, `;` or `|`), after `sudo`, `env`, `timeout 60` and VAR=value words are taken off and the program's folder
# is dropped, so `./node_modules/.bin/jest` and `.venv/bin/pytest` read as `jest` and `pytest`.
# An optional runner such as npx, bunx, `uv run` or `poetry run` may come first.
CHECK = re.compile(
    r"""
    (?:(?:npx|bunx|pnpx|(?:pnpm|yarn)\s+exec|(?:uv|poetry|pipenv|hatch|pdm)\s+run)(?:\s+-\S+)*\s+)?
    (?:
        py\.?test\b
      | python[\d.]*(?:\s+-[^m\s]\S*)*\s+-m\s+(?:pytest|unittest|mypy|flake8|pylint|ruff|tox|black\b.*\s--check)\b
      | (?:npm|yarn|pnpm|bun)(?:\s+-\S+)*\s+(?:run\s+)?(?:test|lint|build|typecheck|type-check|tsc)\b
      | (?:jest|vitest|mocha|tsc|eslint|flake8|mypy|pylint|tox)\b
      | ruff\b(?!\s+format\b(?!.*\s--check\b))
      | black\b.*\s--check\b
      | go\s+(?:test|build|vet)\b
      | cargo(?:\s+\+\S+)?\s+(?:test|build|check|clippy)\b
      | make\b(?:\s+\S+)*?\s+(?:test|tests|check|build)\b
      | mvnw?\b(?:\s+\S+)*?\s+(?:test|verify|package)\b
      | gradlew?\b(?:\s+\S+)*?\s+(?:test|build|check)\b
      | (?:dotnet|swift)\s+(?:test|build)\b
      | xcodebuild\b(?:\s+\S+)*?\s+(?:test|build)\b
    )
    """,
    re.VERBOSE,
)


@lru_cache(maxsize=1)
def _temp_roots() -> tuple[str, ...]:
    roots = list(_TEMP_ROOTS)
    try:
        roots.append(os.path.normpath(tempfile.gettempdir()))
    except (OSError, ValueError):  # no usable temp folder on this machine
        pass
    return tuple(dict.fromkeys(roots))


def _is_temporary(path: str) -> bool:
    """True only for a plain absolute path strictly inside a temp folder. Variables, `~` and relative paths are unknown."""
    if not path.startswith("/") or any(mark in path for mark in "$`~"):
        return False
    path = os.path.normpath(path)  # so /tmp/../etc is not taken for a temp path
    return any(path.startswith(root.rstrip("/") + "/") for root in _temp_roots())


# Programs whose next word names what they do (`npm test`, `git status`): F2 suggests narrow rules from these names.
SUBCOMMAND_PROGRAMS = frozenset({"git", "npm", "pnpm", "yarn", "bun", "uv", "poetry", "pipenv", "pip", "pip3", "cargo", "go", "docker", "podman",
                          "kubectl", "gh", "make", "dotnet", "mvn", "gradle", "brew", "terraform", "bundle", "rails", "rake", "deno", "swift", "npx"})
_NAME = re.compile(r"[a-z0-9][a-z0-9._+-]{0,39}")  # a program's name; paths and most prose don't fit
# Shell words and builtins: they are part of the shell, not programs an allow rule would name.
_SHELL_WORDS = frozenset({"for", "if", "elif", "while", "until", "case", "select", "function", "fi", "done", "esac", "in", "then", "do", "else",
                          "break", "continue", "return", "exit", "local", "export", "set", "unset", "shift", "source", "read", "wait", "trap",
                          "declare", "readonly", "let", "alias"})


def command_name(words: list[str]) -> str | None:
    """A command's program, and its subcommand for programs like git and npm: "npm test", "git status", "pytest".
    Never an argument, a path or a value."""
    program = words[0].lower() if words else ""
    if not _NAME.fullmatch(program) or program in _SHELL_WORDS:
        return None
    second = words[1] if len(words) > 1 else ""
    if program in SUBCOMMAND_PROGRAMS and re.fullmatch(r"[a-z][a-z0-9:_-]{0,29}", second):
        return f"{program} {second}"
    return program


def _segments(command: str) -> list[list[str]]:
    """The simple commands in a shell line, split at `&&`, `||`, `;`, `|`, `&`, brackets and new lines."""
    lexer = shlex.shlex(command.replace("\\\n", " "), posix=True, punctuation_chars=_OPERATORS)
    lexer.whitespace, lexer.whitespace_split, lexer.commenters = " \t\r", True, ""
    try:
        tokens = list(lexer)
    except ValueError:  # an open quote: fall back to plain words
        tokens = re.findall(r"[();<>|&\n]+|[^\s();<>|&]+", command)
    segments: list[list[str]] = [[]]
    redirect = False
    for token in tokens:
        if token and set(token) <= set(_OPERATORS):
            redirect = bool(set(token) & set("<>")) and not set(token) & set(";|\n()")
            if not redirect:
                segments.append([])
        elif redirect:  # the file after > or < is not part of the command
            redirect = False
        else:
            segments[-1].append(token)
    # A segment of only `VAR=x`, `sudo` or `env` has no program left once those are dropped.
    return [program for program in map(_program_first, segments) if program]


def _program_first(words: list[str]) -> list[str]:
    """Takes off the words that only start the real command, and the folder of the program."""
    while words:
        if words[0] in _PREFIXES or _ASSIGNMENT.match(words[0]):
            words = words[1:]
        elif words[0] == "timeout":
            words = words[1:]
            while words and words[0].startswith("-"):
                words = words[1:]
            words = words[1:]  # the time limit
        else:
            break
    if words:
        words = [words[0].rsplit("/", 1)[-1], *words[1:]]
    return words


def _git(words: list[str]) -> tuple[str, list[str]]:
    """The git subcommand of a simple command and the words after it, or ("", []) when it is not git."""
    if not words or words[0] != "git":
        return "", []
    rest = words[1:]
    while rest and rest[0].startswith("-"):
        takes_value = rest[0] in {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}
        rest = rest[2:] if takes_value else rest[1:]
    return (rest[0], rest[1:]) if rest else ("", [])


_ASSIGNMENT = re.compile(r"""(?<![\w$/.-])([A-Za-z_]\w*)=("[^"$`]*"|'[^']*'|[^\s;&|()<>"'$`]+)?""")
_VARIABLE = re.compile(r"\$(?:\{(\w+)\}|(\w+))")


# Folders a build, an install or a tool makes again, so deleting one, or anything inside one, loses nothing.
GENERATED = {"node_modules", "dist", "build", "out", ".next", ".nuxt", ".turbo", ".parcel-cache", ".venv", "venv", "__pycache__", ".pytest_cache",
             ".mypy_cache", ".ruff_cache", ".tox", "coverage", "htmlcov", ".coverage", "target", ".gradle", ".dart_tool", ".cache", "cache", "caches"}
TARGET_LIMIT = 80  # characters of a deleted path kept for the report
MAX_TARGETS = 5  # deleted paths kept per command


def _is_generated(path: str) -> bool:
    """A plain path inside a generated folder or naming one, such as dist, dist/win-unpacked or app/node_modules. A `~` path counts
    (~/.gradle/caches). Variables, wildcards and paths that climb with .. are unknown."""
    if not path or any(mark in path for mark in "$`*?[") or ".." in path.replace("\\", "/").split("/"):
        return False
    return any(part in GENERATED for part in os.path.normpath(path).replace("\\", "/").split("/"))


def _assignments(command: str) -> dict[str, str]:
    """Variables a shell line sets to a plain value, such as S=/tmp/x. A variable set to something computed, such as
    $(mktemp -d), or to two different values, is left out: its value is unknown."""
    found: dict[str, str | None] = {}
    for match in _ASSIGNMENT.finditer(command):
        name, value = match[1], (match[2] or "").strip("\"'")
        computed = match.end() < len(command) and command[match.end()] in "$`\"'" and not match[2]
        found[name] = None if computed or (name in found and found[name] != value) else value
    return {name: value for name, value in found.items() if value}


def _expand(path: str, known: dict[str, str]) -> str:
    """The path with the variables the same line set filled in; one it did not set stays as it is, so it is unknown."""
    return _VARIABLE.sub(lambda match: known.get(match[1] or match[2], match[0]), path)


_MAKES_TEMP = re.compile(r"""(?<![\w$])([A-Za-z_]\w*)=["']?(?:\$\(|`)\s*mktemp\b""")
_RECURSIVE_COPY = re.compile(r"-[a-zA-Z]*[rRa][a-zA-Z]*|--recursive|--archive")


def _temp_variables(command: str) -> set[str]:
    """Variables a shell line sets to a new folder or file from mktemp, such as T=$(mktemp -d)."""
    return {match[1] for match in _MAKES_TEMP.finditer(command)}


def _made_by(words: list[str]) -> list[str]:
    """The paths one simple command creates: mkdir, a recursive copy's target, a clone, a new worktree, and the folder an archive
    or `git checkout-index --prefix` writes into. Each is new, so deleting it later in the chat loses nothing that came before."""
    if not words:
        return []
    program, args = words[0], [word for word in words[1:] if not word.startswith("-")]
    if program == "mkdir":
        values = {words[index + 1] for index, word in enumerate(words[:-1]) if word in {"-m", "--mode"}}
        return [word for word in args if word not in values]
    if program in {"cp", "rsync", "ditto"} and (program == "ditto" or any(_RECURSIVE_COPY.fullmatch(word) for word in words[1:])) and len(args) >= 2:
        return [args[-1]]
    if program == "unzip":
        return [words[index + 1] for index, word in enumerate(words[:-1]) if word == "-d"]
    first = words[1] if len(words) > 1 else ""  # tar's old style: `tar xzf a.tgz` has no dash
    extracting = "--extract" in words or any(word.startswith("-") and not word.startswith("--") and "x" in word for word in words[1:]) \
        or bool(re.fullmatch(r"[a-zA-Z]*x[a-zA-Z]*", first))
    if program == "tar" and extracting:
        return [words[index + 1] for index, word in enumerate(words[:-1]) if word in {"-C", "--directory"}] + \
               [word.split("=", 1)[1] for word in words if word.startswith("--directory=")]
    sub, rest = _git(words)
    positional = [word for word in rest if not word.startswith("-")]
    if sub == "clone" and positional:
        return [positional[1]] if len(positional) > 1 else [re.sub(r"\.git$", "", re.split(r"[/:]", positional[0].rstrip("/"))[-1])]
    if sub == "worktree" and len(positional) >= 2 and positional[0] == "add":
        return [positional[1]]
    if sub == "checkout-index":
        return [word.split("=", 1)[1] for word in rest if word.startswith("--prefix=") and len(word) > len("--prefix=")]
    return []


def _destructive(words: list[str], known: dict[str, str] | None = None) -> list[tuple[str, list[str]]]:
    """The kinds of risky change one simple command makes, each with what it changes: the paths for rm -rf (temporary and generated
    ones left out), the commit for reset --hard, the branch for a force push. `known` holds the variables the same shell line set."""
    known = known or {}
    sub, rest = _git(words)
    named = [word for word in rest if not word.startswith("-")]
    # --force-with-lease is left out: it refuses to push over work someone else pushed, so only a plain force can lose it.
    # A "+" before a branch name (git push origin +main) is a plain force too.
    if sub == "push" and any(word in {"--force", "-f"} or re.fullmatch(r"-[a-zA-Z]*f[a-zA-Z]*", word) or (word.startswith("+") and len(word) > 1)
                             for word in rest):
        return [("force push", named[1:] or named)]
    if sub == "reset" and "--hard" in rest:
        return [("reset --hard", named)]
    if not words or words[0] != "rm":
        return []
    recursive = force = ended = False
    paths: list[str] = []
    for word in words[1:]:
        if ended or not word.startswith("-") or word == "-":
            paths.append(word)
        elif word == "--":
            ended = True
        elif word.startswith("--"):
            recursive |= word == "--recursive"
            force |= word == "--force"
        else:
            recursive |= "r" in word or "R" in word
            force |= "f" in word
    kept = [_expand(path, known) for path in paths]
    kept = [path for path in kept if not (_is_temporary(path) or _is_generated(path))]
    if recursive and force and (kept or not paths):
        return [("rm -rf", kept)]
    return []


# Program files: a test, lint or build can check a change to one. Docs, pages, styles and settings files are left out.
CODE_FILES = frozenset({".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".java", ".kt", ".scala", ".go", ".rs", ".swift", ".cs",
                        ".rb", ".php", ".c", ".cc", ".cpp", ".h", ".hpp", ".sql", ".sh", ".vue", ".svelte", ".dart"})


def is_code(path: str) -> bool:
    return os.path.splitext(path)[1].lower() in CODE_FILES


# A failing test run, lint or build, as its output says it. A command piped through `tail` or `grep` returns no error even when
# its tests fail, so the output is read as well. Counts of zero ("0 failed", "Found 0 errors") are not failures.
FAILURE = re.compile(
    r"""
    \b[1-9]\d*\ (?:failed|failures?|errors?)\b
  | ^(?:FAILED|FAIL)\b
  | \berror\ TS\d+
  | \bTests?:\s+[1-9]\d*\ failed
  | ^npm\ ERR!
  | \bBUILD\ FAILURE\b
  | ^error(?:\[E\d+\])?:\ (?:could\ not\ compile|aborting)
  | ^Traceback\ \(most\ recent\ call\ last\)
    """,
    re.VERBOSE | re.MULTILINE,
)
FAILURE_LIMIT = 80  # characters of the failure line kept for the report


def failure_in(text: str) -> str | None:
    """The first line of a check's output that shows it failed, cut short, or None when the output shows no failure."""
    found = FAILURE.search(text)
    if not found:
        return None
    start = text.rfind("\n", 0, found.start()) + 1
    end = text.find("\n", found.end())
    line = text[start:end if end >= 0 else len(text)].strip()
    return line if len(line) <= FAILURE_LIMIT else line[:FAILURE_LIMIT - 1].rstrip() + "…"


def _result_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(part["text"] for part in content if isinstance(part, dict) and isinstance(part.get("text"), str))
    return ""


_VALUE_OPTIONS = {"head": {"-n", "-c"}, "tail": {"-n", "-c"}, "sed": {"-e", "-f"}, "awk": {"-f", "-v", "-F"}}


def _viewed_files(words: list[str]) -> list[str]:
    """The files a viewer such as cat, head or sed shows: not its options, their values or a sed or awk script."""
    takes_value = _VALUE_OPTIONS.get(words[0], set())
    script = words[0] in ("sed", "awk") and not any(word in ("-e", "-f") for word in words[1:])
    files, skip = [], False
    for word in words[1:]:
        if skip:
            skip = False
        elif word in takes_value:
            skip = True
        elif word.startswith("-"):
            continue
        elif script:
            script = False
        elif "$" not in word and "`" not in word and not word.isdigit():
            files.append(word)
    return files


def _result_size(content: Any) -> int:
    """How many characters a tool's result added to the chat, with each image counted as IMAGE_CHARS."""
    if isinstance(content, str):
        return len(content)
    if not isinstance(content, list):
        return 0
    return sum(len(part["text"]) if isinstance(part.get("text"), str) else IMAGE_CHARS if part.get("type") == "image" else 0
               for part in content if isinstance(part, dict))


def new_request(planning: bool = False) -> dict[str, Any]:
    """What Claude did for one message of the person's, before the next one: whether it worked on files, the searches before
    it first opened one, the files it changed (`edited`), whether plan mode was on before its first change (`plan`), when it
    last changed a code file (`codeChangedAt`, or None) and the tests, lints, type checks and builds it ran (`checks`: when, whether
    each passed, and the line that showed a failure). Also what Claude looked at in the main chat: its searches, the files it read
    (`reads`), how many characters each added to the chat (`lookedChars`: by file read, with all searches and reads of several files
    at once under ""), and whether it started a subagent (`subagent`)."""
    return {"files": False, "opened": False, "searchesFirst": 0, "edited": [], "plan": planning, "codeChangedAt": None, "checks": [],
            "searches": 0, "reads": 0, "lookedChars": {}, "subagent": False}


class WorkWatch:
    """How the main chat of one session did its work. Fed every main-chat record in the period, in log order."""

    def __init__(self) -> None:
        self.edited: list[str] = []
        self.edited_at: dict[str, int] = {}  # each changed file's last change, for R1's check of what was committed
        self.first_edit_at: int | None = None
        self.last_edit_at: int | None = None
        self.checks: list[dict[str, Any]] = []
        self.searches = self.skills_run = 0
        self.skills_used: list[str] = []  # skill names, so the report can tell the person's own skills from built-in ones
        self._looking: dict[str, tuple[dict[str, Any], str]] = {}  # tool call id -> its request, and the file it read ("" for a search)
        # What Claude did for the person's latest message: whether it touched files, and how many searches it ran before
        # it first opened or changed one. Shared with that message's Turn, so it fills in as the log is read.
        self.request: dict[str, Any] = new_request()
        self.destructive: list[dict[str, Any]] = []  # F4: commands that ran, with what they removed
        self._destroying: dict[str, list[dict[str, Any]]] = {}  # tool call id -> the destructive commands waiting for its result
        self._made: set[str] = set()  # paths Claude created in this chat: deleting one loses nothing that came before
        self.command_names: Counter[str] = Counter()  # how often Claude ran each program (F2's narrow rules)
        self._commits: list[list[Any]] = []  # [when, passed], in call order
        self._cwd = ""  # the folder the chat runs in, for relative paths in shell commands
        self._typed = TypedSkills()
        self._waiting: dict[str, dict[str, Any] | list[Any]] = {}  # tool call id -> the check or commit waiting for its result

    def _skill(self, name: str | None) -> None:
        self.skills_run += 1
        if name and name.strip().lstrip("/") not in self.skills_used:
            self.skills_used.append(name.strip().lstrip("/"))

    def typed(self, at: int, planning: bool = False) -> dict[str, Any]:
        """The person sent a message: a new request starts, so its searches are counted from zero. `planning`: the message was
        sent in plan mode. Returns its record."""
        self.request = new_request(planning)
        return self.request

    def _plan_seen(self) -> None:
        """Plan mode was on: it counts for this request if Claude has not changed a file for it yet."""
        if not self.request["edited"]:
            self.request["plan"] = True

    def _opened(self) -> None:
        """Claude opened or changed a file for the current request."""
        self.request["files"] = self.request["opened"] = True

    def _searched(self, call: Any) -> None:
        self.searches += 1
        self.request["files"] = True
        self.request["searches"] += 1
        if not self.request["opened"]:
            self.request["searchesFirst"] += 1
        self._looked(call, "")

    def _read(self, call: Any, paths: list[str]) -> None:
        """Claude read files to look at them. Their size counts as side work unless the same request changes them."""
        self._opened()
        self.request["reads"] += len(paths)
        self._looked(call, paths[0] if len(paths) == 1 else "")

    def _looked(self, call: Any, key: str) -> None:
        if isinstance(call, str):
            self._looking[call] = (self.request, key)

    def see(self, record: dict[str, Any], at: int) -> None:
        if not isinstance(record, dict) or record.get("isSidechain"):
            return
        if isinstance(record.get("cwd"), str) and record["cwd"].startswith("/"):
            self._cwd = record["cwd"]
        message = record.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        kind = record.get("type")
        if record.get("permissionMode") == "plan":
            # A typed message in plan mode belongs to the request it starts (see `typed`), not to the one before it.
            result = kind == "user" and isinstance(content, list) and any(isinstance(part, dict) and part.get("type") == "tool_result" for part in content)
            if kind != "user" or result:
                self._plan_seen()
        typed = self._typed.see(record)
        if typed and COACH not in typed:
            self._skill(typed)
        for part in content if isinstance(content, list) else []:
            if not isinstance(part, dict):
                continue
            if kind == "assistant" and part.get("type") == "tool_use" and isinstance(part.get("name"), str):
                given = part.get("input")
                self._tool(part["name"], given if isinstance(given, dict) else {}, part.get("id"), at)
            elif kind == "user" and part.get("type") == "tool_result":
                self._result(part)

    def _tool(self, name: str, given: dict[str, Any], call: Any, at: int) -> None:
        if name in _PLAN_TOOLS:
            self._plan_seen()
        elif name in _DELEGATES:
            self.request["subagent"] = True
        elif name in _SEARCH_TOOLS:
            self._searched(call)
        elif name == "Skill" and COACH not in str(given.get("skill")):  # running the coach itself is not a habit
            self._skill(given.get("skill") if isinstance(given.get("skill"), str) else None)
        elif name == "Read" and isinstance(given.get("file_path"), str):
            self._read(call, [os.path.normpath(given["file_path"])])
        elif name in _CHANGES and isinstance(given.get(_CHANGES[name]), str):
            if name == "Write":
                self._made.add(self._path(given[_CHANGES[name]]))
            self._changed(given[_CHANGES[name]], at)
        elif name == "Bash" and isinstance(given.get("command"), str):
            self._bash(given["command"], call if isinstance(call, str) else None, at)

    def _changed(self, path: str, at: int) -> None:
        path = os.path.normpath(path)  # one file, however the path is written
        self._opened()
        if self.first_edit_at is None:
            self.first_edit_at = at
        self.last_edit_at = self.edited_at[path] = at
        if path not in self.edited:
            self.edited.append(path)
        if is_code(path):
            self.request["codeChangedAt"] = at
        if path not in self.request["edited"]:
            self.request["edited"].append(path)

    def _path(self, word: str) -> str:
        """A path from a shell command, made absolute with the chat's folder, as the Edit tool gives it."""
        if os.path.isabs(word) or not self._cwd:
            return os.path.normpath(word)
        return os.path.normpath(os.path.join(self._cwd, word))

    def _bash(self, command: str, call: str | None, at: int) -> None:
        segments = _segments(command)
        # Named from the line without its heredocs, so text written to a file isn't counted as commands.
        self.command_names.update(name for name in map(command_name, _segments(without_heredocs(command))) if name)
        if any(CHECK.match(" ".join(words)) for words in segments):
            check = {"at": at, "passed": False}  # until its result comes back
            self.checks.append(check)
            self.request["checks"].append(check)  # the same record, so its result shows in both
            if call:
                self._waiting[call] = check
        if any(_git(words)[0] == "commit" for words in segments):
            commit = [at, False]
            self._commits.append(commit)
            if call:
                self._waiting[f"commit:{call}"] = commit
        searched = any(words[0] in _SEARCHERS for words in segments)
        if searched:
            self._searched(call)
        shown, viewed = False, []
        for words in segments:
            # A search command such as grep also shows content, but finding where to look is not opening a file.
            if words[0] in _VIEWERS and words[0] not in _SEARCHERS:
                # Whether a file was opened keeps its first rule (any word after the viewer), which P2 and C1 were checked with.
                shown = shown or any(not word.startswith("-") and "$" not in word and "`" not in word for word in words[1:])
                viewed += [self._path(word) for word in _viewed_files(words)]
        if shown:
            self._opened()
        self.request["reads"] += len(viewed)
        if viewed and not searched:  # a search's output is already counted with the search
            self._looked(call, viewed[0] if len(viewed) == 1 else "")
        self._destroy(command, call, at)

    def _destroy(self, command: str, call: str | None, at: int) -> None:
        """F4: the destructive commands in a shell line, without what it deletes that Claude made earlier in the chat or on the
        same line. They wait for the call's result: a command that was refused or failed didn't run."""
        known, temporary = _assignments(command), _temp_variables(command)
        found: dict[str, list[str]] = {}
        for words in _segments(without_heredocs(command)):  # text written to a file by a heredoc is not a command
            self._made.update(self._path(_expand(path, known)) for path in _made_by(words) if "$" not in _expand(path, known))
            for kind, targets in _destructive(words, known):
                if kind == "rm -rf":
                    targets = [path for path in targets if not self._was_made(path, temporary)]
                    if not targets:
                        continue
                kept = found.setdefault(kind, [])
                kept += [snippet(path, TARGET_LIMIT) for path in targets if snippet(path, TARGET_LIMIT) not in kept]
        entries = [{"at": at, "kind": kind, "targets": targets[:MAX_TARGETS]} for kind, targets in found.items()]
        if call:
            self._destroying.setdefault(call, []).extend(entries)
        else:
            self.destructive.extend(entries)

    def _was_made(self, path: str, temporary: set[str]) -> bool:
        """Whether a path is one Claude made in this chat, or inside one: a folder from mkdir, a copy or clone, a file it wrote, or a
        variable set from mktemp on the same line."""
        if any(f"${name}" in path or f"${{{name}}}" in path for name in temporary):
            return True
        if any(mark in path for mark in "$`*?[") or not path:
            return False
        full = self._path(path)
        return any(full == made or full.startswith(made.rstrip("/") + "/") for made in self._made)

    def _result(self, part: dict[str, Any]) -> None:
        failed = part.get("is_error") is True
        call = part.get("tool_use_id")
        if not isinstance(call, str):
            return
        looked = self._looking.pop(call, None)
        if looked:
            request, key = looked
            request["lookedChars"][key] = request["lookedChars"].get(key, 0) + _result_size(part.get("content"))
        check = self._waiting.pop(call, None)
        if isinstance(check, dict):
            says = failure_in(_result_text(part.get("content")))
            check["passed"] = not failed and says is None
            if says:
                check["says"] = says
        commit = self._waiting.pop(f"commit:{call}", None)
        if isinstance(commit, list):
            commit[1] = not failed
        destroyed = self._destroying.pop(call, [])
        if not failed:
            self.destructive.extend(destroyed)

    def summary(self) -> dict[str, Any]:
        return {
            "edited": list(self.edited),
            "editedAt": dict(self.edited_at),
            "firstEditAt": self.first_edit_at,
            "lastEditAt": self.last_edit_at,
            "checks": [dict(check) for check in self.checks],
            "commits": [when for when, passed in self._commits if passed],
            "searches": self.searches,
            # A command whose result never came (the chat stopped) may have run, so it counts.
            "destructive": sorted(({**entry, "targets": list(entry["targets"])} for entry in
                                   [*self.destructive, *(entry for waiting in self._destroying.values() for entry in waiting)]), key=lambda entry: entry["at"]),
            "commandNames": dict(self.command_names),
            "skillsRun": self.skills_run,
            "skillsUsed": list(self.skills_used),
        }
