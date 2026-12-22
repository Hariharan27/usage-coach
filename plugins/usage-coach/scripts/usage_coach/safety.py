"""Finds risky allow rules and secret files. Only rules, file names and variable names are kept, never a value."""
from __future__ import annotations

import re
import shlex
from pathlib import Path
from typing import Any, Iterable

from .redact import snippet
from .store import read_settings

NAME_LIMIT = 80
RULE_LIMIT = 120
EVERYWHERE = "all your projects"

# With only a wildcard after them, these run any command at all.
_RUNS_ANYTHING = re.compile(
    r"(?:sudo|doas|env|eval|exec|xargs|nohup|ssh|(?:ba|z|da|k|fi)?sh|pwsh|powershell|cmd|invoke-expression|iex"
    r"|python[\d.]*|node|deno|bun|ruby|perl|php|osascript|npx|bunx|pnpx|uvx|timeout|nice|watch|stdbuf)(?:\.exe)?", re.IGNORECASE)
# Runners whose next word is any program: `Bash(uv run *)` runs anything, like `Bash(npx *)`.
_RUNNERS = {"uv": {"run"}, "poetry": {"run"}, "pipenv": {"run"}, "bundle": {"exec"}, "npm": {"exec"}, "pnpm": {"exec", "dlx"},
            "yarn": {"dlx", "exec"}, "docker": {"run", "exec"}, "podman": {"run", "exec"}, "kubectl": {"exec"}}
_SHELL_RULE = re.compile(r"(?:Bash|PowerShell)(?:\((.*)\))?", re.DOTALL)

_SECRET = re.compile(
    r"\.env(?:\*|\..+)?|.+\.env|id_(?:rsa|dsa|ecdsa|ed25519)|.+\.(?:pem|key|p12|pfx|jks|keystore)"
    r"|\.netrc|\.pgpass|\.htpasswd|\.git-credentials|credentials(?:\.json)?|secrets?\.(?:json|ya?ml|toml)|service[-_]?account.*\.json", re.IGNORECASE)
# Templates hold no real values, and certificates are public.
_PUBLIC = re.compile(r"(?:.*[._-])?(?:example|sample|template|dist|defaults?|schema)(?:[._-].*)?|(?:.*[._-])?(?:(?:ca)?certs?|(?:full)?chain)\.pem", re.IGNORECASE)

# A secret value: a variable named like a key or password, with a value long enough to be real and not hidden.
SECRET_VALUE_LENGTH = 8
_SECRET_VARIABLE = re.compile(
    r"(?:\w*_)?(?:API|ACCESS|CLIENT|PRIVATE)?_?(?:KEY|SECRET|TOKEN|PASSWORD|PASSWD|PASSPHRASE|PWD|PASS|CREDENTIALS?|AUTH)(?:_\w*)?", re.IGNORECASE)
# One assignment per line, as a file, `cat -n`, the Read tool (1\tKEY=…) or grep (path:12:KEY=…) shows it.
_LINE_ASSIGNMENT = re.compile(r"^[ \t]*(?:[^\s:=]*:)?(?:\d+(?:\t|\u2192|:|-)[ \t]*)?(?:export[ \t]+)?([A-Za-z_]\w*)[ \t]*[=:][ \t]*['\"]?([^\s'\"#]*)", re.MULTILINE)
# Anywhere in a command, such as echo API_KEY=… >> .env or sed -i 's/^KEY=.*/KEY=…/' .env.
_ANY_ASSIGNMENT = re.compile(r"(?<![\w$])([A-Za-z_]\w*)=['\"]?([^\s'\"#/;|&)]*)")
_URL_PASSWORD = re.compile(r"://[^:/@\s]+:([^@\s]+)@")
_HIDDEN = re.compile(r".*(?:\*{3}|\$\{).*|<.*>|\[.*\]|\{.*\}|\$.*|x{4,}|(?:your|my|example|sample|changeme|change_me|placeholder|dummy|redacted|hidden|none|null|true|false)(?:\b|_).*", re.IGNORECASE)

_FILE_TOOLS = {"Read": "opened", "Edit": "changed", "MultiEdit": "changed", "Write": "changed", "NotebookEdit": "changed"}
_READERS = {"cat", "bat", "head", "tail", "less", "more", "nl", "tac", "strings", "xxd", "od", "hexdump", "base64", "get-content", "gc", "type"}
_FILTERS = {"grep", "egrep", "fgrep", "rg", "sed", "awk", "gawk", "jq", "yq", "cut", "sort"}
_PATTERN_FIRST = _FILTERS - {"cut", "sort"}  # their first argument is a pattern or a script, not a file
_GREPS = {"grep", "egrep", "fgrep", "rg"}
_PREFIXES = {"sudo", "command", "time", "nohup", "then", "do", "else", "{", "!"}
_OPERATORS = "();<>|&\n"
_HEREDOC = re.compile(r"<<-?[ \t]*(['\"]?)(\w+)\1([^\n]*)\n.*?^[ \t]*\2[ \t]*$", re.DOTALL | re.MULTILINE)


def without_heredocs(command: str) -> str:
    """A shell line without the text of its heredocs: text written to a file or fed to a program is not a command."""
    return _HEREDOC.sub(r"\3", command)


def is_too_wide(rule: str) -> bool:
    """Whether an allow rule lets Claude run any shell command without asking. `Bash(npm run *)` is fine."""
    match = _SHELL_RULE.fullmatch(rule.strip())
    if not match:
        return False
    pattern = (match[1] or "*").strip()
    if pattern.endswith(":*"):
        pattern = pattern[:-2] + " *"
    if "*" not in pattern:
        return False
    words = pattern[:pattern.index("*")].split()
    if not words:
        return True
    program = re.split(r"[/\\]", words[0])[-1].lower()
    if program in _RUNNERS and len(words) > 1 and words[1] in _RUNNERS[program]:
        words = words[1:]  # `uv run --with x *` runs anything, as `python *` does
    elif not _RUNS_ANYTHING.fullmatch(program):
        return False
    return all(word.startswith("-") for word in words[1:])


def _allow_rules(path: Path) -> list[str]:
    permissions = read_settings(path).get("permissions")
    rules = permissions.get("allow") if isinstance(permissions, dict) else None
    return list(dict.fromkeys(rule for rule in rules if isinstance(rule, str))) if isinstance(rules, list) else []


def read_rules(claude: Path, projects: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Every allow rule the person can change: their own settings, and those of the projects they worked in."""
    places = [(claude / "settings.json", "settings.json", EVERYWHERE)]
    for project in projects:
        places += [(Path(project["folder"], ".claude", name), name, project["name"]) for name in ("settings.json", "settings.local.json")]
    return [{"rule": snippet(rule, RULE_LIMIT), "file": name, "where": where, "tooWide": is_too_wide(rule)}
            for path, name, where in places for rule in _allow_rules(path)]


def secret_name(path: Any) -> str | None:
    """The file's name if it usually holds a key or password."""
    name = re.split(r"[/\\]", path)[-1] if isinstance(path, str) else ""
    return snippet(name, NAME_LIMIT) if _SECRET.fullmatch(name) and not _PUBLIC.fullmatch(name) else None


def _real(value: str, length: int) -> bool:
    return len(value) >= length and not _HIDDEN.fullmatch(value)


def secrets_shown(text: Any, anywhere: bool = False) -> list[str]:
    """The names of the variables whose secret values appear in this text; never the values.

    A value counts when its variable is named like a key or password, such as API_KEY or DB_PASSWORD, and it is long enough to be
    real and not masked or a placeholder; or when it is a URL with a password in it, such as DATABASE_URL. Variable names alone,
    masked values (abc***) and settings such as LLM_PROVIDER don't count. `anywhere` also finds assignments inside a command line.
    """
    if not isinstance(text, str):
        return []
    found = _LINE_ASSIGNMENT.findall(text) + (_ANY_ASSIGNMENT.findall(text) if anywhere else [])
    names = []
    for name, value in found:
        password = _URL_PASSWORD.search(value)
        if (_SECRET_VARIABLE.fullmatch(name) and _real(value, SECRET_VALUE_LENGTH)) or (password and _real(password[1], 3)):
            names.append(snippet(name, NAME_LIMIT))
    return list(dict.fromkeys(names))


def _written(tool: Any, given: Any) -> str:
    """What a call puts into a file: the new text of a write or an edit, or a shell command line."""
    if not isinstance(given, dict):
        return ""
    if tool == "MultiEdit":
        edits = given.get("edits")
        return "\n".join(edit.get("new_string") for edit in edits if isinstance(edit, dict) and isinstance(edit.get("new_string"), str)) if isinstance(edits, list) else ""
    text = given.get({"Write": "content", "Edit": "new_string", "NotebookEdit": "new_source", "Bash": "command", "PowerShell": "command"}.get(tool, ""))
    return text if isinstance(text, str) else ""


def _output(content: Any) -> str:
    if isinstance(content, str):
        return content
    return "\n".join(part.get("text") for part in content if isinstance(part, dict) and isinstance(part.get("text"), str)) if isinstance(content, list) else ""


def _tokens(command: str) -> list[str]:
    command = without_heredocs(command.replace("\\\n", " "))
    command = re.sub(r"^[ \t]*#.*$", "", command, flags=re.MULTILINE)
    command = re.sub(r"\bexport\s+\$\([^()]*\)", "", command)  # loads the values without showing them
    lexer = shlex.shlex(command, posix=True, punctuation_chars=_OPERATORS)
    lexer.whitespace, lexer.whitespace_split, lexer.commenters = " \t\r", True, ""
    try:
        return list(lexer)
    except ValueError:  # an open quote
        return []


def _shown_by(words: list[str]) -> list[str]:
    """The files whose contents one simple command shows or edits."""
    while words and (words[0] in _PREFIXES or re.match(r"\w+=", words[0])):
        words = words[1:]
    if not words:
        return []
    program, flags = words[0].rsplit("/", 1)[-1].lower(), [word for word in words[1:] if word.startswith("-")]
    files = [word for word in words[1:] if not word.startswith("-") and not word.isdigit()]
    if program == "tee" or program in _READERS:
        return files
    if program in _GREPS and any(re.fullmatch(r"-[a-zA-Z]*[qclL][a-zA-Z]*|--(?:quiet|silent|count|files.*)", flag) for flag in flags):
        return []
    return files[program in _PATTERN_FIRST:] if program in _FILTERS else []


def files_in_command(command: str) -> list[tuple[str, str]]:
    """(what happened, file name) for each secret file a shell command opens or writes.

    Listing, searching for, copying, loading or signing with a file doesn't count, because its contents are not shown.
    A script that opens a file by itself can't be seen here.
    """
    found: list[tuple[str, str]] = []
    words: list[str] = []
    redirect = ""

    def finish() -> None:
        happened = "changed" if "tee" in words or ("sed" in words and any(word.startswith("-i") for word in words)) else "opened"
        found.extend((happened, name) for name in map(secret_name, _shown_by(words)) if name)
        words.clear()

    for token in _tokens(command):
        if token and set(token) <= set(_OPERATORS):
            redirect = token if set(token) <= set("<>&|") and set(token) & set("<>") else ""
            if not redirect:
                finish()
        elif redirect:
            if ">" in redirect:
                name = secret_name(token)
                found += [("changed", name)] if name else []
            elif redirect == "<":
                words.append(token)
            redirect = ""
        else:
            words.append(token)
    finish()
    return list(dict.fromkeys(found))


def _files_in(tool: Any, given: Any) -> list[tuple[str, str]]:
    if not isinstance(tool, str) or not isinstance(given, dict):
        return []
    if tool in ("Bash", "PowerShell"):
        return files_in_command(given["command"]) if isinstance(given.get("command"), str) else []
    if tool == "Grep":
        name = secret_name(given.get("path")) if given.get("output_mode") == "content" else None
        return [("opened", name)] if name else []
    name = secret_name(given.get("file_path") or given.get("notebook_path")) if tool in _FILE_TOOLS else None
    return [(_FILE_TOOLS[tool], name)] if name else []


class SecretWatch:
    """Follows the tool calls in a log. A call counts only once it worked, so one the person refused never does,
    and only when a secret value went into the chat: printed by an opened file, or written into a changed one."""

    def __init__(self) -> None:
        self.touched: list[tuple[int, str, str, list[str]]] = []  # when, what happened, file name, the secrets' variable names
        self._waiting: dict[Any, tuple[list[tuple[str, str]], str]] = {}

    def see(self, record: dict[str, Any], at: int) -> None:
        message = record.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        for part in content if isinstance(content, list) else []:
            if not isinstance(part, dict):
                continue
            if part.get("type") == "tool_use" and isinstance(part.get("id"), str):
                files = _files_in(part.get("name"), part.get("input"))
                if files:
                    self._waiting[part["id"]] = (files, _written(part.get("name"), part.get("input")))
            elif part.get("type") == "tool_result" and isinstance(part.get("tool_use_id"), str):
                files, written = self._waiting.pop(part["tool_use_id"], ([], ""))
                if files and not part.get("is_error"):
                    printed, wrote = secrets_shown(_output(part.get("content"))), secrets_shown(written, anywhere=True)
                    for happened, name in files:
                        shown = printed if happened == "opened" else wrote
                        self.touched += [(at, happened, name, shown)] if shown else []
