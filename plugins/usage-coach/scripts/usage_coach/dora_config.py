"""Each git project's answers to the DORA questions: what a release is and what a failure is. When service is restored
is not asked: it comes from the evidence (see delivery.change_failures).

The answers arrive as plain "key: value" lines and are checked here, so nothing unexpected reaches git or gh.
"""
from __future__ import annotations

import re
from typing import Any

from .delivery import failures_phrase, releases_phrase
from .jenkins import address_problem, normal_address
from .store import CoachError

RELEASES = ("merge", "tag", "branch", "githubRelease", "githubDeployment", "githubActions", "jenkins", "none")
# Answers read from a deploy tool's history. Each also needs a branch: the one measured when the tool can't be read.
DEPLOY_TOOLS = ("githubDeployment", "githubActions", "jenkins")
FAILURES = ("revert", "hotfixBranch", "keywords", "incidentLabel")
KEYS = ("release", "branch", "tagPattern", "environment", "workflow", "jenkinsUrl", "jenkinsJob", "failure", "hotfixPrefix", "keywords",
        "incidentLabel")
# Answers earlier versions asked for and no longer use: still accepted, so an older saved setup or a repeated answer
# isn't an error, and dropped.
RETIRED = ("restore",)
MAX_KEYWORDS = 10
_BRANCH = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,199}")
_PATTERN = re.compile(r"[A-Za-z0-9._/*?-]{1,100}")
_LABEL = re.compile(r"[^\x00-\x1f,]{1,50}")
_KEYWORD = re.compile(r"[^\x00-\x1f,]{2,40}")
# A workflow file in .github/workflows, or its numeric id.
_WORKFLOW = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}\.ya?ml|[0-9]{1,15}")
# One Jenkins job name; a job in a folder is "folder/job".
_JOB_PART = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._()+-]{0,99}")
MAX_JOB_PARTS = 10
DEFAULTS = {"tagPattern": "v*", "environment": "production", "hotfixPrefix": "hotfix/", "incidentLabel": "incident", "failure": "revert"}


def _one_of(key: str, value: str, allowed: tuple[str, ...]) -> str:
    if value not in allowed:
        raise CoachError(f'{key} must be one of: {", ".join(allowed)}. "{value}" is not.')
    return value


def _matching(key: str, value: str, pattern: re.Pattern[str], what: str) -> str:
    if not pattern.fullmatch(value) or value.startswith("-") or ".." in value:
        raise CoachError(f'{key} "{value}" is not {what}.')
    return value


def validate(answers: dict[str, Any], main: str | None = None) -> dict[str, Any]:
    """A complete, checked setup from the answers, with defaults for what the question did not need.

    `main` is the project's main branch, used when the release answer needs a branch and none was given."""
    unknown = sorted(set(answers) - set(KEYS) - set(RETIRED))
    if unknown:
        raise CoachError(f'Unknown answer: {", ".join(unknown)}. Use: {", ".join(KEYS)}.')
    release = _one_of("release", str(answers.get("release", "")).strip(), RELEASES)
    if release == "none":
        return {"release": "none"}
    setup: dict[str, Any] = {"release": release}
    if release in ("merge", "branch", *DEPLOY_TOOLS):
        # A deploy tool needs a branch too: it is what the project falls back to when the tool can't be read.
        branch = str(answers.get("branch") or main or "").strip()
        if branch.startswith("origin/"):
            branch = branch[len("origin/"):]
        if not branch:
            raise CoachError("Say which branch is production, for example branch: main")
        setup["branch"] = _matching("branch", branch, _BRANCH, "a branch name")
    if release == "tag":
        setup["tagPattern"] = _matching("tagPattern", str(answers.get("tagPattern") or DEFAULTS["tagPattern"]).strip(), _PATTERN,
                                        "a tag pattern such as v* or release-*")
    if release == "githubActions":
        workflow = str(answers.get("workflow") or "").strip()
        if workflow.startswith(".github/workflows/"):
            workflow = workflow[len(".github/workflows/"):]
        if not workflow:
            raise CoachError("Name the deploy workflow file, for example workflow: deploy.yml")
        setup["workflow"] = _matching("workflow", workflow, _WORKFLOW, "a workflow file such as deploy.yml")
    if release == "jenkins":
        setup["jenkinsUrl"] = _jenkins_url(str(answers.get("jenkinsUrl") or "").strip())
        setup["jenkinsJob"] = _jenkins_job(str(answers.get("jenkinsJob") or "").strip())
    if release in DEPLOY_TOOLS:
        setup["environment"] = _matching("environment", str(answers.get("environment") or DEFAULTS["environment"]).strip(), _LABEL,
                                         "an environment name")
    failure = _one_of("failure", str(answers.get("failure") or DEFAULTS["failure"]).strip(), FAILURES)
    setup["failure"] = failure
    if failure == "hotfixBranch":
        setup["hotfixPrefix"] = _matching("hotfixPrefix", str(answers.get("hotfixPrefix") or DEFAULTS["hotfixPrefix"]).strip(), _BRANCH,
                                          "a branch prefix such as hotfix/")
    if failure == "keywords":
        raw = answers.get("keywords")
        words = raw if isinstance(raw, list) else str(raw or "").split(",")
        words = list(dict.fromkeys(word.strip() for word in words if isinstance(word, str) and word.strip()))
        if not 1 <= len(words) <= MAX_KEYWORDS:
            raise CoachError(f"Give 1 to {MAX_KEYWORDS} keywords, separated by commas, for example keywords: rollback, broken build")
        setup["keywords"] = [_matching("keywords", word, _KEYWORD, "a keyword of 2 to 40 characters") for word in words]
    if failure == "incidentLabel":
        setup["incidentLabel"] = _matching("incidentLabel", str(answers.get("incidentLabel") or DEFAULTS["incidentLabel"]).strip(), _LABEL,
                                           "a label name")
    return setup


def _jenkins_url(value: str) -> str:
    """The Jenkins address, checked so the token is only ever sent where it is safe to send."""
    if not value:
        raise CoachError("Give the Jenkins address, for example jenkinsUrl: https://jenkins.example.com")
    address = normal_address(value)
    if address is None:
        raise CoachError(f'jenkinsUrl "{value[:100]}" is not a Jenkins address such as https://jenkins.example.com, with no user name, '
                         "password, query or # in it.")
    problem = address_problem(address)
    if problem:
        raise CoachError(f"jenkinsUrl: {problem}")
    return address


def _jenkins_job(value: str) -> str:
    """The job's path in Jenkins, such as "ascend-deploy" or "team/ascend-deploy"."""
    value = value.strip("/")
    if value.startswith("job/"):  # pasted from the job's address
        value = "/".join(part for index, part in enumerate(value.split("/")) if index % 2 == 1)
    parts = [part.strip() for part in value.split("/")]
    if not value or len(parts) > MAX_JOB_PARTS or not all(_JOB_PART.fullmatch(part) for part in parts):
        raise CoachError(f'jenkinsJob "{value[:100]}" is not a Jenkins job name. A job in a folder is written folder/job.')
    return "/".join(parts)


def parse_answers(text: str) -> dict[str, str]:
    """Reads lines such as "release: tag". Blank lines are skipped; a key given twice is an error."""
    answers: dict[str, str] = {}
    for line in text.replace("\r\n", "\n").split("\n"):
        line = line.strip()
        if not line:
            continue
        key, colon, value = line.partition(":")
        key = key.strip()
        if not colon or not key:
            raise CoachError(f'"{line[:60]}" must look like "release: tag".')
        if key in answers:
            raise CoachError(f'"{key}" is there twice.')
        answers[key] = value.strip()
    if not answers:
        raise CoachError("Send the answers on standard input, one per line, such as release: merge")
    return answers


def describe(setup: dict[str, Any]) -> str:
    """The setup in one plain sentence, for the person to check."""
    if setup.get("release") == "none":
        return "Not deployed, so it is not measured."
    return (f"A release is one of the {releases_phrase(setup)}. A release fails when, within 7 days, a revert names a commit "
            f"it shipped, a deploy rolls it back or breaks after it went out, or it is followed by {failures_phrase(setup)}. "
            "Service counts as restored when the rollback, the next good deploy or the release with the fix goes out, or "
            "the incident issue closes.")


def suggest(main: str | None, recent_tags: list[str]) -> dict[str, Any]:
    """A first guess to offer the person: version tags when the project tags its releases, otherwise merges to main."""
    if len(recent_tags) >= 2:
        pattern = "v*" if sum(tag.lower().startswith("v") for tag in recent_tags) * 2 > len(recent_tags) else "*"
        return {"release": "tag", "tagPattern": pattern, "failure": "revert"}
    return {"release": "merge", "branch": main or "main", "failure": "revert"}
