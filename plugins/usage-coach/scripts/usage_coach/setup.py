"""Reads how Claude Code is set up: allow rules, MCP servers, CLAUDE.md files and features. Changes nothing."""
from __future__ import annotations

import json
import os
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .activity import COACH, COMPACT, HEADLESS, PLAN, SKILLS, SUBAGENTS, WORKTREES
from .logs import MEMORY_FILES, git_root
from .memory import MAX_LINES, describe, repeated_lines  # noqa: F401  (MAX_LINES and repeated_lines are used from here too)
from .redact import snippet
from .safety import EVERYWHERE, NAME_LIMIT, read_rules
from .store import read_settings

MEMORY, HOOKS, MCP, ALLOW = "CLAUDE.md", "hooks", "MCP servers", "allow rules"
# /rewind and resume are power features too, but the logs don't show them reliably, so they are not counted.
FEATURES = (PLAN, MEMORY, SKILLS, HOOKS, SUBAGENTS, WORKTREES, MCP, ALLOW, COMPACT, HEADLESS)
# Servers from the person's Claude account or a plugin. Others, such as the desktop app's own, come with Claude Code.
_CONNECTOR = re.compile(r"claude_ai_.+|plugin_.+|[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")


@dataclass
class Setup:
    rules: list[dict[str, Any]] = field(default_factory=list)
    servers: list[dict[str, Any]] = field(default_factory=list)
    memory_files: list[dict[str, Any]] = field(default_factory=list)
    features: list[str] = field(default_factory=list)  # the ones that are set up, not used in a chat
    applies: list[str] = field(default_factory=lambda: list(FEATURES))
    skills: list[str] = field(default_factory=list)  # the person's own skills and installed plugins, not built-in ones
    ci_jobs: list[dict[str, Any]] = field(default_factory=list)  # GitHub workflows that run Claude: the file's name and its project
    model_by_org: bool = False  # the organisation's managed settings set the model (`model` or `availableModels`), so the person may not choose it
    bypass_defaults: list[dict[str, Any]] = field(default_factory=list)  # settings files that start every chat with permission checks off (F1)

    def to_json(self) -> dict[str, Any]:
        return asdict(self)


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _names(value: Any) -> set[str]:
    return {name for name in value if isinstance(name, str)} if isinstance(value, list) else set()


def server_key(name: str) -> str:
    """How a server is called inside a tool name."""
    return re.sub(r"[^A-Za-z0-9_-]", "_", name).split("__")[0]


def is_connector(key: str) -> bool:
    return bool(_CONNECTOR.fullmatch(key))


def _settings(claude: Path, projects: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [read_settings(claude / "settings.json"), *(read_settings(Path(project["folder"], ".claude", name)) for project in projects for name in ("settings.json", "settings.local.json"))]


BYPASS = "bypassPermissions"


def read_bypass_defaults(claude: Path, projects: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Settings files the person can change whose `permissions.defaultMode` turns every permission check off (F1)."""
    places = [(claude / "settings.json", "settings.json", EVERYWHERE)]
    places += [(Path(project["folder"], ".claude", name), name, project["name"]) for project in projects for name in ("settings.json", "settings.local.json")]
    found = [{"file": name, "where": where} for path, name, where in places if _dict(read_settings(path).get("permissions")).get("defaultMode") == BYPASS]
    return [entry for index, entry in enumerate(found) if entry not in found[:index]]  # a project worked in from two folders is named once


def read_servers(claude: Path, projects: list[dict[str, Any]], everything: bool) -> list[dict[str, Any]]:
    """The MCP servers the person set up and left on. Only their names are read, because the rest can hold keys.

    `everything` is false when some projects are not part of this run. A server for all projects may be used there.
    """
    config = read_settings((claude if os.environ.get("CLAUDE_CONFIG_DIR") else Path.home()) / ".claude.json")
    entries = {project["folder"]: _dict(_dict(config.get("projects")).get(project["folder"])) for project in projects}
    own_settings = read_settings(claude / "settings.json")
    found = []
    if everything:
        off = [_names(entry.get("disabledMcpServers")) for entry in entries.values()]
        found += [(name, EVERYWHERE, None) for name in _dict(config.get("mcpServers")) if not off or not all(name in names for names in off)]
    for project in projects:
        folder, entry = project["folder"], entries[project["folder"]]
        off = _names(entry.get("disabledMcpServers"))
        found += [(name, project["name"], folder) for name in _dict(entry.get("mcpServers")) if name not in off]
        # A server that came with the project is only connected after the person approved it.
        places = [own_settings, entry, *(read_settings(Path(folder, ".claude", name)) for name in ("settings.json", "settings.local.json"))]
        approved = set().union(*(_names(place.get("enabledMcpjsonServers")) for place in places))
        rejected = set().union(off, *(_names(place.get("disabledMcpjsonServers")) for place in places))
        all_approved = any(place.get("enableAllProjectMcpServers") is True for place in places)
        found += [(name, project["name"], folder) for name in _dict(read_settings(Path(folder, ".mcp.json")).get("mcpServers"))
                  if (all_approved or name in approved) and name not in rejected]
    return [{"name": snippet(name, NAME_LIMIT), "key": server_key(name), "where": where, "folder": folder} for name, where, folder in dict.fromkeys(found)]


def read_memory_files(claude: Path, projects: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The length of each CLAUDE.md on disk, and its first repeated rule. Stands in for chats whose log doesn't say what was loaded."""
    places = [(claude / "CLAUDE.md", EVERYWHERE), *((Path(project["folder"], name), project["name"]) for project in projects for name in MEMORY_FILES)]
    files: dict[Path, dict[str, Any]] = {}
    for path, where in places:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
            files.setdefault(path.resolve(), {**describe(str(path), "", text), "file": path.name, "where": where,
                                              "folder": None if where == EVERYWHERE else str(path.parent.parent if path.parent.name == ".claude" else path.parent)})
        except OSError:
            continue
    return list(files.values())


def _is_worktree(folder: str) -> bool:
    """In a worktree, .git is a file that points to the main copy."""
    try:
        return "/worktrees/" in Path(folder, ".git").read_text(encoding="utf-8", errors="replace").replace("\\", "/")
    except OSError:
        return False


def read_custom_skills(claude: Path, projects: list[dict[str, Any]]) -> list[str]:
    """Names of the skills the person added: skill folders of their own and of each project, and plugins they installed
    (their skills are named "plugin:skill"). Skills that come with Claude or the app are not in these places."""
    names: list[str] = []
    for folder in (claude / "skills", *(Path(project["folder"]) / ".claude" / "skills" for project in projects)):
        try:
            names += [entry.name for entry in sorted(folder.iterdir()) if (entry / "SKILL.md").is_file()]
        except OSError:
            continue
    try:
        installed = json.loads((claude / "plugins" / "installed_plugins.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        installed = {}
    names += [key.split("@")[0] for key in _dict(_dict(installed).get("plugins"))]
    return [name for name in dict.fromkeys(names) if name and COACH not in name]


# A workflow step that runs Claude: the Claude Code GitHub Action, or claude -p / --print in a command. Read line by line,
# so a comment or a word in another step's text doesn't count.
_CLAUDE_IN_CI = re.compile(r"anthropics/claude-code(?:-base)?-action|^[^#]*\bclaude\b(?:\s+\S+)*?\s+(?:-p|--print)\b", re.MULTILINE)
WORKFLOW_LIMIT = 1_000_000  # bytes: a workflow file is small; anything bigger is not read


def read_ci_jobs(projects: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The GitHub workflows of each project's repository that run Claude. Only file names are kept."""
    found: dict[Path, dict[str, Any]] = {}
    for project in projects:
        root = git_root(project["folder"])
        folder = Path(root or project["folder"], ".github", "workflows")
        try:
            files = sorted(path for path in folder.iterdir() if path.suffix in (".yml", ".yaml") and path.is_file())
        except OSError:
            continue
        for path in files:
            try:
                if path.stat().st_size > WORKFLOW_LIMIT or not _CLAUDE_IN_CI.search(path.read_text(encoding="utf-8", errors="replace")):
                    continue
            except OSError:
                continue
            found.setdefault(path.resolve(), {"file": f".github/workflows/{path.name}", "where": project["name"]})
    return list(found.values())


# Where an organisation puts the settings people can't override (Claude Code docs: settings, checked 2026-12-22).
MANAGED_SETTINGS = (Path("/Library/Application Support/ClaudeCode/managed-settings.json"), Path("/etc/claude-code/managed-settings.json"),
                    Path("C:/Program Files/ClaudeCode/managed-settings.json"))


def model_set_by_org(places: tuple[Path, ...] = MANAGED_SETTINGS) -> bool:
    """Whether managed settings pick the model, or the models people may choose from."""
    for place in places:
        settings = read_settings(place)
        if isinstance(settings.get("model"), str) and settings["model"].strip() or isinstance(settings.get("availableModels"), list):
            return True
    return False


def read_setup(claude: Path, projects: list[dict[str, Any]], everything: bool) -> Setup:
    rules, files = read_rules(claude, projects), read_memory_files(claude, projects)
    has = {MEMORY: bool(files), HOOKS: any(any(_dict(settings.get("hooks")).values()) for settings in _settings(claude, projects)), ALLOW: bool(rules),
           WORKTREES: any(_is_worktree(project["folder"]) for project in projects)}
    in_git = any(git_root(project["folder"]) for project in projects)
    return Setup(rules, read_servers(claude, projects, everything), files, [name for name in FEATURES if has.get(name)], [name for name in FEATURES if in_git or name != WORKTREES],
                 read_custom_skills(claude, projects), read_ci_jobs(projects), model_set_by_org(), read_bypass_defaults(claude, projects))
