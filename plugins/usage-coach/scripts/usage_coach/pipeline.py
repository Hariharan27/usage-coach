"""What starts a project's deploy pipeline, read from its config in git: a GitHub Actions workflow or a Jenkinsfile.

Used when the pipeline's run history can't be read. If every push or every PR merge deploys, those events in git stand
for the deploys. If deploys are started by hand or on a schedule, git can't tell when they happened.

The files are read from the production branch with `git show`, never from the working folder, and only for their
trigger. Their content is data: nothing in them is followed or kept.
"""
from __future__ import annotations

import posixpath
import re
from typing import Any

from .insights import Runner, run

PUSH, MERGE, MANUAL, SCHEDULE, UNKNOWN = "push", "merge", "manual", "schedule", "unknown"
GIT_LIMIT_SECONDS = 20
MAX_FILE_BYTES = 256 * 1024
MAX_FILES = 20000

# Trigger words in a Jenkinsfile that start a build when code is pushed.
_JENKINS_PUSH = re.compile(r"\b(?:pollSCM|githubPush|GenericTrigger|gitlab|bitbucketPush|gitea|SCMTrigger|GitHubPushTrigger)\b")
_JENKINS_CRON = re.compile(r"\b(?:cron|parameterizedCron)\s*\(")
_JENKINS_TRIGGERS = re.compile(r"\btriggers\s*\{|\bpipelineTriggers\s*\(")
_JENKINS_PARAMETERS = re.compile(r"\bparameters\s*\{|\bparameters\s*\(")
_WORKFLOW_ON = re.compile(r"""^(?:on|"on"|'on'|true)\s*:(.*)$""")
_BY_HAND = frozenset({"workflow_dispatch", "repository_dispatch"})
_PR = frozenset({"pull_request", "pull_request_target"})


def _without_comment(text: str) -> str:
    """A YAML value without a trailing # comment; quoted # signs are rare in triggers and left as they are."""
    return re.sub(r"\s+#.*$", "", text).strip()


def _names(flow: str) -> set[str]:
    """Event names in an inline list or mapping, such as [push, workflow_dispatch] or {push: {branches: [main]}}."""
    inner = flow.strip()[1:-1] if flow.strip()[:1] in "[{" else flow
    depth, names, current = 0, [], ""
    for char in inner:
        if char in "[{":
            depth += 1
        elif char in "]}":
            depth -= 1
        elif char == "," and depth == 0:
            names.append(current)
            current = ""
            continue
        if depth == 0:
            current += char
    names.append(current)
    return {name.split(":")[0].strip().strip("\"'") for name in names if name.strip()}


def workflow_events(text: str) -> tuple[set[str], str]:
    """The events in a workflow's top-level `on:`, and the text of its block (for `types:`)."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        match = _WORKFLOW_ON.match(line)
        if not match:
            continue
        rest = _without_comment(match[1])
        if rest:
            return _names(rest), rest
        events: set[str] = set()
        block: list[str] = []
        indent: int | None = None
        for child in lines[index + 1:]:
            stripped = child.strip()
            if not stripped or stripped.startswith("#"):
                continue
            depth = len(child) - len(child.lstrip())
            if depth == 0:
                break
            block.append(stripped)
            if indent is None:
                indent = depth
            if depth == indent:
                item = _without_comment(stripped)
                events |= _names(item[2:]) if item.startswith("- ") else {item.split(":")[0].strip().strip("\"'")}
        return {event for event in events if event}, "\n".join(block)
    return set(), ""


def workflow_trigger(text: str) -> str:
    """PUSH, MERGE, MANUAL, SCHEDULE or UNKNOWN for a GitHub Actions workflow."""
    events, block = workflow_events(text)
    if "push" in events:
        return PUSH
    if events & _PR and re.search(r"\btypes\s*:.*\bclosed\b", block, re.DOTALL):
        return MERGE
    if events and events <= _BY_HAND:
        return MANUAL
    if "schedule" in events and events <= _BY_HAND | {"schedule"}:
        return SCHEDULE
    return UNKNOWN


def _without_groovy_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.DOTALL)
    return re.sub(r"(?m)(?<![:\"'])//.*$", "", text)


def jenkins_trigger(text: str) -> str:
    """PUSH, SCHEDULE, MANUAL or UNKNOWN for a Jenkinsfile.

    A job can also be triggered from its settings in Jenkins, which the file doesn't show. So a file with no trigger is
    MANUAL only when it asks for build parameters, the sign of a job someone starts by hand; otherwise UNKNOWN."""
    code = _without_groovy_comments(text)
    if _JENKINS_TRIGGERS.search(code):
        if _JENKINS_PUSH.search(code):
            return PUSH
        if _JENKINS_CRON.search(code):
            return SCHEDULE
        return UNKNOWN
    return MANUAL if _JENKINS_PARAMETERS.search(code) else UNKNOWN


def _git(runner: Runner, repo: str, *args: str) -> tuple[bool, str]:
    return runner(["git", "-C", repo, *args], GIT_LIMIT_SECONDS)


def _file(repo: str, ref: str, path: str, runner: Runner) -> str | None:
    ok, size = _git(runner, repo, "cat-file", "-s", f"{ref}:{path}")
    if not ok or not size.strip().isdigit() or int(size) > MAX_FILE_BYTES:
        return None
    ok, text = _git(runner, repo, "show", f"{ref}:{path}")
    return text if ok else None


def jenkinsfile(paths: list[str]) -> str | None:
    """The one Jenkinsfile to read: the only one, or the only one with "deploy" in its path. None when unclear."""
    found = [path for path in paths if posixpath.basename(path).lower() == "jenkinsfile"
             or posixpath.basename(path).lower().startswith("jenkinsfile.") or path.lower().endswith(".jenkinsfile")]
    if len(found) == 1:
        return found[0]
    deploys = [path for path in found if "deploy" in path.lower()]
    return deploys[0] if len(deploys) == 1 else None


MAX_WORKFLOWS = 10


def pipeline_files(repo: str, ref: str, runner: Runner = run) -> dict[str, Any]:
    """The deploy pipelines a project has on `ref`, so the setup question can offer them: its GitHub Actions workflow
    files (names only) and the Jenkinsfile that would be read. Never raises."""
    ok, listing = _git(runner, repo, "ls-tree", "-r", "--name-only", "--full-tree", ref)
    paths = listing.splitlines()[:MAX_FILES] if ok else []
    workflows = sorted(posixpath.basename(path) for path in paths
                       if posixpath.dirname(path) == ".github/workflows" and path.lower().endswith((".yml", ".yaml")))
    return {"githubWorkflows": workflows[:MAX_WORKFLOWS], "jenkinsfile": jenkinsfile(paths)}


def trigger(repo: str, ref: str, setup: dict[str, Any], runner: Runner = run) -> str:
    """What starts the pipeline the project's setup names, read on `ref` (a full ref name). Never raises."""
    release = setup.get("release")
    if release == "githubActions":
        workflow = str(setup.get("workflow") or "")
        if workflow.isdigit():  # an id: its file can't be found without GitHub
            return UNKNOWN
        text = _file(repo, ref, f".github/workflows/{workflow}", runner)
        return workflow_trigger(text) if text is not None else UNKNOWN
    if release == "jenkins":
        ok, listing = _git(runner, repo, "ls-tree", "-r", "--name-only", "--full-tree", ref)
        if not ok:
            return UNKNOWN
        path = jenkinsfile(listing.splitlines()[:MAX_FILES])
        text = _file(repo, ref, path, runner) if path else None
        return jenkins_trigger(text) if text is not None else UNKNOWN
    return UNKNOWN
