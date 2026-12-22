"""Reads a Jenkins job's build history, for deployment frequency. Read-only; never raises.

Every call is a GET to the Jenkins JSON API. The sign-in comes from the JENKINS_USER and JENKINS_TOKEN environment
variables at the moment of the call: it is never saved, logged or put in a message. It is only sent over https, or over
plain http to localhost or a private-network address, and redirects are never followed, so it can't be sent anywhere else.
Only build numbers, times, results, commit ids and stage names and results are read.
"""
from __future__ import annotations

import base64
import ipaddress
import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable, Mapping
from urllib.parse import quote, urlsplit

ENV_USER = "JENKINS_USER"
ENV_TOKEN = "JENKINS_TOKEN"
JENKINS_LIMIT_SECONDS = 30
MAX_BUILDS = 500
MAX_STAGE_CALLS = 100  # stages are read only for UNSTABLE builds, one call each
MAX_BYTES = 20 * 1024 * 1024
MAX_ADDRESS = 300
_SHA = frozenset("0123456789abcdef")

NOT_SET = f"{ENV_USER} and {ENV_TOKEN} are not set"
# How an UNSTABLE build is read: the deploy finished and only a later step failed, or it can't be told.
DEPLOYED_THEN_BROKE, UNCLEAR = "deployedThenBroke", "unclear"

# (address, headers) -> (HTTP status, body). Status 0 means the server could not be reached.
Fetch = Callable[[str, Mapping[str, str]], "tuple[int, bytes]"]


def normal_address(value: str) -> str | None:
    """The Jenkins address as scheme://host[:port][/path], without a trailing slash; None when it is not one.

    A user name, password, query or fragment is refused: a secret must never sit in a saved address."""
    if not value or len(value) > MAX_ADDRESS or any(ord(char) < 33 or ord(char) == 127 for char in value):
        return None
    try:
        parts = urlsplit(value)
        port = parts.port
    except ValueError:
        return None
    if parts.scheme.lower() not in ("http", "https") or not parts.hostname or parts.username is not None or parts.password is not None:
        return None
    if parts.query or parts.fragment or "\\" in value or ".." in parts.path:
        return None
    host = parts.hostname.lower()
    shown = f"[{host}]" if ":" in host else host
    return f"{parts.scheme.lower()}://{shown}{f':{port}' if port is not None else ''}{parts.path.rstrip('/')}"


def _private(host: str) -> bool:
    """localhost, or a loopback or private-network address written as numbers. A host name could point anywhere."""
    if host == "localhost":
        return True
    try:
        address = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        return False
    return address.is_loopback or (address.is_private and not address.is_unspecified)


def address_problem(address: str) -> str | None:
    """None when the token may be sent to `address`, otherwise why not."""
    parts = urlsplit(address)
    if parts.scheme == "http" and not _private(parts.hostname or ""):
        return (f"{parts.hostname} uses http, which would send your Jenkins token unencrypted. Use its https address. "
                "Plain http is only allowed for localhost and private-network addresses such as 192.168.x.x.")
    return None


def host_of(address: str) -> str:
    return urlsplit(address).netloc


def job_address(address: str, job: str) -> str:
    """The job's address: each folder in "folder/job" is its own /job/ step."""
    return address + "".join(f"/job/{quote(part, safe='')}" for part in job.split("/"))


@dataclass(frozen=True)
class Build:
    number: int
    finished: int  # seconds
    result: str  # SUCCESS, UNSTABLE, FAILURE, ABORTED or NOT_BUILT
    shas: tuple[str, ...]  # commits it built, as Jenkins recorded them; a shared library adds its own


class _NoRedirects(urllib.request.HTTPRedirectHandler):
    """A redirect would carry the sign-in to wherever it points, so it ends the call instead."""

    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def _fetch(address: str, headers: Mapping[str, str]) -> tuple[int, bytes]:
    opener = urllib.request.build_opener(_NoRedirects())
    request = urllib.request.Request(address, headers=dict(headers), method="GET")
    try:
        with opener.open(request, timeout=JENKINS_LIMIT_SECONDS) as response:
            body = response.read(MAX_BYTES + 1)
            return (response.status, body) if len(body) <= MAX_BYTES else (413, b"")
    except urllib.error.HTTPError as error:
        return error.code, b""
    except (urllib.error.URLError, OSError, ValueError):
        return 0, b""


def _sha_list(actions: Any) -> tuple[str, ...]:
    found: list[str] = []
    for action in actions if isinstance(actions, list) else []:
        revision = action.get("lastBuiltRevision") if isinstance(action, dict) else None
        sha = revision.get("SHA1") if isinstance(revision, dict) else None
        if isinstance(sha, str) and len(sha) == 40 and set(sha) <= _SHA and sha not in found:
            found.append(sha)
    return tuple(found)


def read_builds(body: bytes) -> list[Build] | None:
    """Finished builds from a job's JSON, oldest first. None when it is not a build list."""
    try:
        data = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError):
        return None
    rows = data.get("allBuilds") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        return None
    builds = []
    for row in rows:
        if not isinstance(row, dict) or row.get("building") is True:
            continue
        number, started, took, result = row.get("number"), row.get("timestamp"), row.get("duration"), row.get("result")
        if not all(isinstance(value, int) and not isinstance(value, bool) and value >= 0 for value in (number, started, took)):
            continue
        if isinstance(result, str):
            builds.append(Build(number, (started + took) // 1000, result.upper(), _sha_list(row.get("actions"))))
    return sorted(builds, key=lambda build: (build.finished, build.number))


def unstable_reading(body: bytes) -> str:
    """Whether an UNSTABLE build deployed and only a later step failed, from its stages (Pipeline Stage View's
    wfapi/describe). A deploy stage is one with "deploy" in its name. Anything else is UNCLEAR."""
    try:
        data = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError):
        return UNCLEAR
    stages = [(str(stage.get("name") or ""), str(stage.get("status") or "").upper())
              for stage in (data.get("stages") if isinstance(data, dict) and isinstance(data.get("stages"), list) else [])
              if isinstance(stage, dict)]
    deploys = [index for index, (name, _) in enumerate(stages) if "deploy" in name.lower()]
    if not deploys:
        return UNCLEAR
    last = deploys[-1]
    if all(status == "SUCCESS" for _, status in stages[:last + 1]) and any(status != "SUCCESS" for _, status in stages[last + 1:]):
        return DEPLOYED_THEN_BROKE
    return UNCLEAR


class Jenkins:
    """One reader for a whole run. `environ` and `fetch` are swapped in tests."""

    def __init__(self, fetch: Fetch = _fetch, environ: Mapping[str, str] | None = None) -> None:
        self.fetch = fetch
        self.environ = os.environ if environ is None else environ
        self.last_problem: str | None = None

    def _headers(self) -> dict[str, str] | None:
        user, token = (self.environ.get(name, "").strip() for name in (ENV_USER, ENV_TOKEN))
        if not user or not token:
            return None
        sign_in = base64.b64encode(f"{user}:{token}".encode("utf-8")).decode("ascii")
        return {"Authorization": f"Basic {sign_in}", "Accept": "application/json", "User-Agent": "usage-coach"}

    def _get(self, address: str, job: str, path: str) -> bytes | None:
        """The body of one GET under the job's address, or None with `last_problem` set. The message never holds the token."""
        problem = address_problem(address)
        if problem:
            self.last_problem = problem
            return None
        headers = self._headers()
        if headers is None:
            self.last_problem = NOT_SET
            return None
        status, body = self.fetch(job_address(address, job) + path, headers)
        host = host_of(address)
        if status == 200:
            return body
        if status == 0:
            self.last_problem = f"Jenkins at {host} could not be reached"
        elif status in (401, 403):
            self.last_problem = f"Jenkins at {host} refused the sign-in in {ENV_USER} and {ENV_TOKEN}"
        elif status == 404:
            self.last_problem = f"Jenkins at {host} has no job {job}, or it is hidden from that sign-in"
        elif 300 <= status < 400:
            self.last_problem = f"Jenkins at {host} sent a redirect, which isn't followed so the token stays put. Check the address"
        else:
            self.last_problem = f"Jenkins at {host} answered with error {status}"
        return None

    def builds(self, address: str, job: str) -> list[Build] | None:
        """The job's last MAX_BUILDS finished builds, oldest first. None on failure, with `last_problem` set."""
        tree = f"allBuilds[number,timestamp,duration,result,building,actions[lastBuiltRevision[SHA1]]]{{0,{MAX_BUILDS}}}"
        body = self._get(address, job, f"/api/json?tree={quote(tree, safe='[],{}')}")
        if body is None:
            return None
        builds = read_builds(body)
        if builds is None:
            self.last_problem = f"Jenkins at {host_of(address)} sent something that isn't a build list"
        return builds

    def unstable(self, address: str, job: str, number: int) -> str:
        """How one UNSTABLE build is read. UNCLEAR when its stages can't be read."""
        body = self._get(address, job, f"/{int(number)}/wfapi/describe")
        return unstable_reading(body) if body is not None else UNCLEAR
