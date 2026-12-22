"""Deployment frequency v2: releases from a deploy tool's history (Jenkins, GitHub Actions), from the pipeline's trigger,
or from git, with the evidence level shown. All servers, repositories, jobs and tokens here are made up."""
from __future__ import annotations

import base64
import http.server
import json
import os
import subprocess
import tempfile
import threading
import unittest
from unittest import mock

from helpers import PLUGIN

from usage_coach import dora, jenkins, pipeline
from usage_coach import delivery
from usage_coach.delivery import DAY_SECONDS, ClaudeWork, measure_project, project_metrics
from usage_coach.dora_config import describe, validate
from usage_coach.insights import run
from usage_coach.store import CoachError

UNTIL = 1796115600000  # 1 December 2026, 09:00 UTC, in milliseconds
NOW = UNTIL // 1000
HOUR = 60 * 60
DAY = DAY_SECONDS
TOKEN = "tok-0123456789-secret"
ENV = {jenkins.ENV_USER: "ci-reader", jenkins.ENV_TOKEN: TOKEN}
GUIDE = json.loads((PLUGIN / "data" / "feature-guide.json").read_text(encoding="utf-8"))
JENKINS = {"release": "jenkins", "jenkinsUrl": "https://ci.example.com", "jenkinsJob": "shop-deploy", "branch": "main",
           "environment": "production", "failure": "revert"}


def iso(at):
    from datetime import datetime, timezone
    return datetime.fromtimestamp(at, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------- The Jenkins address and the token ----------

class JenkinsAddress(unittest.TestCase):
    def test_addresses_are_normalised(self):
        self.assertEqual(jenkins.normal_address("https://CI.Example.com/"), "https://ci.example.com")
        self.assertEqual(jenkins.normal_address("https://ci.example.com:8443/jenkins/"), "https://ci.example.com:8443/jenkins")
        self.assertEqual(jenkins.normal_address("http://192.168.10.55:8080"), "http://192.168.10.55:8080")

    def test_secrets_and_odd_addresses_are_refused(self):
        for bad in ("", "ci.example.com", "ftp://ci.example.com", "https://user:pass@ci.example.com", "https://user@ci.example.com",
                    "https://ci.example.com/?token=1", "https://ci.example.com/#x", "https://ci.example.com/a/../b",
                    "https://ci.example.com/a b", "https://ci.example.com:99999", "https://" + "a" * 400):
            self.assertIsNone(jenkins.normal_address(bad), bad)

    def test_plain_http_only_inside_a_private_network(self):
        for fine in ("https://ci.example.com", "http://localhost:8080", "http://127.0.0.1", "http://10.1.2.3", "http://172.20.0.5",
                     "http://192.168.10.55:8080", "http://[::1]:8080"):
            self.assertIsNone(jenkins.address_problem(fine), fine)
        for unsafe in ("http://ci.example.com", "http://8.8.8.8", "http://jenkins.internal", "http://0.0.0.0"):
            self.assertIn("uses http", jenkins.address_problem(unsafe), unsafe)

    def test_jobs_in_folders(self):
        self.assertEqual(jenkins.job_address("https://ci.example.com", "team/shop deploy"),
                         "https://ci.example.com/job/team/job/shop%20deploy")


class JenkinsReading(unittest.TestCase):
    def test_builds_from_the_json_api(self):
        body = json.dumps({"allBuilds": [
            {"number": 3, "timestamp": 3_000_000, "duration": 60_000, "result": "SUCCESS",
             "actions": [{}, {"lastBuiltRevision": {"SHA1": "a" * 40}}, {"lastBuiltRevision": {"SHA1": "b" * 40}}, {"lastBuiltRevision": {"SHA1": "a" * 40}}]},
            {"number": 2, "timestamp": 2_000_000, "duration": 0, "result": "failure", "actions": []},
            {"number": 4, "timestamp": 4_000_000, "duration": 1, "result": None, "building": True},
            {"number": "x", "timestamp": 1, "duration": 1, "result": "SUCCESS"},
            {"number": 5, "timestamp": 5_000_000, "duration": 1, "result": "SUCCESS", "actions": [{"lastBuiltRevision": {"SHA1": "not-a-sha"}}]},
        ]}).encode()
        builds = jenkins.read_builds(body)
        self.assertEqual([(build.number, build.finished, build.result) for build in builds], [(2, 2000, "FAILURE"), (3, 3060, "SUCCESS"), (5, 5000, "SUCCESS")])
        self.assertEqual(builds[1].shas, ("a" * 40, "b" * 40), "each commit once, in the order Jenkins recorded them")
        self.assertEqual(builds[2].shas, ())
        for junk in (b"not json", b"[]", b'{"allBuilds": 3}', b"\xff"):
            self.assertIsNone(jenkins.read_builds(junk))

    def test_an_unstable_build_deployed_only_when_a_later_step_failed(self):
        def stages(*pairs):
            return json.dumps({"stages": [{"name": name, "status": status} for name, status in pairs]}).encode()

        self.assertEqual(jenkins.unstable_reading(stages(("Checkout", "SUCCESS"), ("Sync & Deploy", "SUCCESS"), ("Health Check", "SUCCESS"),
                                                         ("Build Android APK", "UNSTABLE"))), jenkins.DEPLOYED_THEN_BROKE)
        self.assertEqual(jenkins.unstable_reading(stages(("Build", "SUCCESS"), ("Deploy", "UNSTABLE"), ("Smoke", "SUCCESS"))), jenkins.UNCLEAR,
                         "the deploy itself was unstable: not decided, so left out")
        self.assertEqual(jenkins.unstable_reading(stages(("Build", "SUCCESS"), ("Test", "UNSTABLE"), ("Deploy", "SUCCESS"))), jenkins.UNCLEAR,
                         "a step before the deploy failed")
        self.assertEqual(jenkins.unstable_reading(stages(("Build", "SUCCESS"), ("Test", "UNSTABLE"))), jenkins.UNCLEAR, "no deploy stage")
        self.assertEqual(jenkins.unstable_reading(stages(("Deploy", "SUCCESS"))), jenkins.UNCLEAR, "nothing failed")
        self.assertEqual(jenkins.unstable_reading(b"<html>"), jenkins.UNCLEAR)


class FakeJenkins:
    """A fetch for jenkins.Jenkins: answers by the end of the address, and records every call."""

    def __init__(self, answers):
        self.answers, self.calls = answers, []

    def __call__(self, address, headers):
        self.calls.append((address, dict(headers)))
        for ending, answer in self.answers.items():
            if address.split("?")[0].endswith(ending):
                return answer
        return 404, b""


class JenkinsClient(unittest.TestCase):
    def test_the_token_is_sent_as_basic_auth_and_never_shown(self):
        fetch = FakeJenkins({"/job/shop-deploy/api/json": (200, b'{"allBuilds": []}')})
        reader = jenkins.Jenkins(fetch, ENV)
        self.assertEqual(reader.builds("https://ci.example.com", "shop-deploy"), [])
        address, headers = fetch.calls[0]
        self.assertTrue(address.startswith("https://ci.example.com/job/shop-deploy/api/json?tree=allBuilds["))
        self.assertEqual(base64.b64decode(headers["Authorization"].split()[1]).decode(), f"ci-reader:{TOKEN}")

    def test_each_failure_says_what_went_wrong_without_the_token(self):
        cases = {0: "could not be reached", 401: "refused the sign-in", 403: "refused the sign-in", 404: "has no job shop-deploy",
                 302: "redirect", 500: "error 500"}
        for status, words in cases.items():
            reader = jenkins.Jenkins(FakeJenkins({"/api/json": (status, b"")}), ENV)
            self.assertIsNone(reader.builds("https://ci.example.com", "shop-deploy"))
            self.assertIn(words, reader.last_problem)
            self.assertNotIn(TOKEN, reader.last_problem)
        reader = jenkins.Jenkins(FakeJenkins({"/api/json": (200, b"<html>login</html>")}), ENV)
        self.assertIsNone(reader.builds("https://ci.example.com", "shop-deploy"))
        self.assertIn("isn't a build list", reader.last_problem)

    def test_nothing_is_sent_without_a_token_or_over_public_http(self):
        fetch = FakeJenkins({})
        reader = jenkins.Jenkins(fetch, {jenkins.ENV_USER: "ci-reader"})
        self.assertIsNone(reader.builds("https://ci.example.com", "shop-deploy"))
        self.assertEqual(reader.last_problem, jenkins.NOT_SET)
        reader = jenkins.Jenkins(fetch, ENV)
        self.assertIsNone(reader.builds("http://ci.example.com", "shop-deploy"))
        self.assertIn("uses http", reader.last_problem)
        self.assertEqual(fetch.calls, [])


class _Server(http.server.BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802 (the standard library's name)
        self.server.seen.append(dict(self.headers))
        if self.server.redirect:
            self.send_response(302)
            self.send_header("Location", self.server.redirect)
            self.end_headers()
            return
        body = b'{"allBuilds": []}'
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class RealHttp(unittest.TestCase):
    """The real fetch against servers on this computer: the sign-in never follows a redirect."""

    def serve(self, redirect=None):
        server = http.server.HTTPServer(("127.0.0.1", 0), _Server)
        server.seen, server.redirect = [], redirect
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server, f"http://127.0.0.1:{server.server_address[1]}"

    def test_a_build_list_is_read(self):
        server, address = self.serve()
        self.assertEqual(jenkins.Jenkins(environ=ENV).builds(address, "shop-deploy"), [])
        self.assertTrue(server.seen[0]["Authorization"].startswith("Basic "))

    def test_a_redirect_is_not_followed(self):
        elsewhere, other = self.serve()
        _, address = self.serve(redirect=f"{other}/steal")
        reader = jenkins.Jenkins(environ=ENV)
        self.assertIsNone(reader.builds(address, "shop-deploy"))
        self.assertIn("redirect", reader.last_problem)
        self.assertEqual(elsewhere.seen, [], "the token never reached the other server")


# ---------- The pipeline's trigger ----------

class Triggers(unittest.TestCase):
    def test_github_workflows(self):
        cases = {
            "on: push\n": pipeline.PUSH,
            "on: [push, workflow_dispatch]  # both\n": pipeline.PUSH,
            "name: Deploy\non:\n  push:\n    branches: [main]\n  workflow_dispatch:\njobs: {}\n": pipeline.PUSH,
            "'on':\n  - workflow_dispatch\n": pipeline.MANUAL,
            "on: {workflow_dispatch: {inputs: {env: {type: string}}}}\n": pipeline.MANUAL,
            "on:\n  pull_request:\n    types: [closed]\n    branches: [main]\n": pipeline.MERGE,
            "on:\n  pull_request:\n    branches: [main]\n": pipeline.UNKNOWN,
            "on:\n  schedule:\n    - cron: '0 3 * * *'\n  workflow_dispatch:\n": pipeline.SCHEDULE,
            "on:\n  workflow_run:\n    workflows: [Build]\n": pipeline.UNKNOWN,
            "jobs:\n  build: {}\n": pipeline.UNKNOWN,
        }
        for text, expected in cases.items():
            self.assertEqual(pipeline.workflow_trigger(text), expected, text)

    def test_jenkinsfiles(self):
        cases = {
            "pipeline { triggers { pollSCM('H/5 * * * *') } stages {} }": pipeline.PUSH,
            "pipeline { triggers { githubPush() } }": pipeline.PUSH,
            "properties([pipelineTriggers([githubPush()])])": pipeline.PUSH,
            "pipeline { triggers { cron('H 2 * * *') } }": pipeline.SCHEDULE,
            "pipeline { parameters { string(name: 'DEPLOY_BRANCH', defaultValue: 'main') } }": pipeline.MANUAL,
            "pipeline { // triggers { pollSCM('x') }\n parameters { booleanParam(name: 'DRY_RUN') } }": pipeline.MANUAL,
            "pipeline { /* triggers { githubPush() } */ stages {} }": pipeline.UNKNOWN,
            "pipeline { stages { stage('x') { steps { sh 'curl http://example.com' } } } }": pipeline.UNKNOWN,
        }
        for text, expected in cases.items():
            self.assertEqual(pipeline.jenkins_trigger(text), expected, text)

    def test_which_jenkinsfile_is_read(self):
        self.assertEqual(pipeline.jenkinsfile(["README.md", "infrastructure/jenkins/Jenkinsfile"]), "infrastructure/jenkins/Jenkinsfile")
        self.assertEqual(pipeline.jenkinsfile(["Jenkinsfile.build", "ci/Jenkinsfile.deploy"]), "ci/Jenkinsfile.deploy")
        self.assertIsNone(pipeline.jenkinsfile(["a/Jenkinsfile", "b/Jenkinsfile"]), "unclear, so not guessed")
        self.assertIsNone(pipeline.jenkinsfile(["src/main.py"]))


# ---------- The setup answers ----------

class Answers(unittest.TestCase):
    def test_jenkins(self):
        setup = validate({"release": "jenkins", "jenkinsUrl": "http://192.168.10.55:8080/", "jenkinsJob": "job/team/job/ascend-deploy",
                          "environment": "dev"}, "main")
        self.assertEqual(setup, {"release": "jenkins", "branch": "main", "jenkinsUrl": "http://192.168.10.55:8080",
                                 "jenkinsJob": "team/ascend-deploy", "environment": "dev", "failure": "revert"})
        self.assertIn("successful builds of the Jenkins job team/ascend-deploy, deploying to dev", describe(setup))
        self.assertEqual(validate({"release": "jenkins", "jenkinsUrl": "https://ci.example.com", "jenkinsJob": "shop"}, "main")["environment"],
                         "production")

    def test_jenkins_answers_that_are_refused(self):
        for answers, words in (({"jenkinsJob": "shop"}, "Give the Jenkins address"),
                               ({"jenkinsUrl": "https://ci.example.com"}, "is not a Jenkins job name"),
                               ({"jenkinsUrl": "http://ci.example.com", "jenkinsJob": "shop"}, "uses http"),
                               ({"jenkinsUrl": "https://me:secret@ci.example.com", "jenkinsJob": "shop"}, "no user name, password"),
                               ({"jenkinsUrl": "https://ci.example.com", "jenkinsJob": "../admin"}, "is not a Jenkins job name"),
                               ({"jenkinsUrl": "https://ci.example.com", "jenkinsJob": "a/" * 11 + "b"}, "is not a Jenkins job name")):
            with self.assertRaises(CoachError) as caught:
                validate({"release": "jenkins", **answers}, "main")
            self.assertIn(words, str(caught.exception))

    def test_github_actions(self):
        setup = validate({"release": "githubActions", "workflow": ".github/workflows/deploy.yml"}, "main")
        self.assertEqual(setup, {"release": "githubActions", "branch": "main", "workflow": "deploy.yml", "environment": "production",
                                 "failure": "revert"})
        self.assertEqual(validate({"release": "githubActions", "workflow": "12345"}, "main")["workflow"], "12345")
        for bad in ("", "deploy", "../deploy.yml", "-x.yml", "a b.yml"):
            with self.assertRaises(CoachError):
                validate({"release": "githubActions", "workflow": bad}, "main")


# ---------- Measuring a real repository ----------

class Repository(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="usage-coach-deploys-")
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.repo = os.path.join(self.folder, "shop")
        os.mkdir(self.repo)
        self.git("init", "-q", "-b", "main")

    def git(self, *args, when=None, authored=None, email="test@example.com"):
        env = {**os.environ, "GIT_CONFIG_NOSYSTEM": "1", "HOME": self.folder}
        if when is not None:
            env.update(GIT_AUTHOR_DATE=f"@{authored if authored is not None else when} +0000", GIT_COMMITTER_DATE=f"@{when} +0000")
        return subprocess.run(["git", "-C", self.repo, "-c", "user.name=Test", "-c", f"user.email={email}", "-c", "commit.gpgsign=false",
                               "-c", "tag.gpgsign=false", *args], check=True, env=env, capture_output=True, encoding="utf-8").stdout.strip()

    def commit(self, message, when, authored=None, path=None, text=None, email="test@example.com"):
        if path:
            full = os.path.join(self.repo, path)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "w", encoding="utf-8") as handle:
                handle.write(text or message)
            self.git("add", path)
        self.git("commit", "-q", "--allow-empty", "-m", message, when=when, authored=authored, email=email)
        return self.git("rev-parse", "HEAD")

    def merge(self, branch, commits, merged):
        """A branch with commits at (written, committed) times, merged into main with a merge commit at `merged`."""
        self.git("checkout", "-q", "-b", branch)
        for index, (written, committed) in enumerate(commits):
            self.commit(f"{branch} {index}", committed, authored=written)
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--no-ff", branch, "-m", f"Merge branch '{branch}'", when=merged)
        return self.git("rev-parse", "HEAD")

    def jenkins(self, *rows):
        """A Jenkins reader whose job built `rows` of (finished at, result, commit)."""
        body = json.dumps({"allBuilds": [{"number": number, "timestamp": at * 1000, "duration": 0, "result": result,
                                          "actions": [{"lastBuiltRevision": {"SHA1": sha}}] if sha else []}
                                         for number, (at, result, sha) in enumerate(rows, 1)]}).encode()
        return jenkins.Jenkins(FakeJenkins({"/job/shop-deploy/api/json": (200, body)}), ENV)

    def measure(self, setup, runner=run, hub=None, reader=None, work=None):
        result = measure_project(self.repo, {"failure": "revert", **setup}, UNTIL, runner, hub, work, reader)
        json.dumps(result)
        return result


class MergeEvents(Repository):
    def test_commits_that_land_together_are_one_release(self):
        merged = NOW - 10 * DAY
        for index in range(3):  # a PR of three commits, merged by rebase: one commit time
            self.commit(f"Part {index}", merged, authored=merged - (3 - index) * DAY)
        self.commit("Straight on main", NOW - 5 * DAY)
        self.commit("Another", NOW - 4 * DAY)
        result = self.measure({"release": "merge", "branch": "main"})
        self.assertEqual(result["releases"], 3, "the PR once, then two pushes")
        self.assertEqual(result["leadHours"], [72.0, 48.0, 24.0], "one reading per commit of the PR; the pushes straight on main are left out")
        self.assertEqual(result["evidence"], {"level": 3, "source": "merges on main in git, and your answers", "notes": []})

    def test_only_new_code_is_a_release(self):
        first = self.commit("One", NOW - 30 * DAY)
        self.git("tag", "v1.0", first)
        self.git("tag", "v1.0-final", first)  # the same commit tagged again
        second = self.commit("Two", NOW - 20 * DAY)
        self.git("tag", "v1.1", second)
        result = self.measure({"release": "tag", "tagPattern": "v*"})
        self.assertEqual(result["releases"], 2, "a re-tag of the same commit ships nothing new")


class JenkinsHistory(Repository):
    def builds(self, *rows):
        return json.dumps({"allBuilds": [{"number": number, "timestamp": at * 1000, "duration": 0, "result": result,
                                          "actions": [{"lastBuiltRevision": {"SHA1": sha}}] if sha else []}
                                         for number, (at, result, sha) in enumerate(rows, 1)]}).encode()

    def reader(self, body, stages=None):
        answers = {"/job/shop-deploy/api/json": (200, body)}
        for number, reading in (stages or {}).items():
            answers[f"/job/shop-deploy/{number}/wfapi/describe"] = (200, json.dumps({"stages": reading}).encode())
        fetch = FakeJenkins(answers)
        return jenkins.Jenkins(fetch, ENV), fetch

    def test_deploys_from_the_build_history(self):
        old = self.commit("Old", NOW - 100 * DAY)
        one = self.commit("Login", NOW - 30 * DAY, authored=NOW - 32 * DAY)
        two = self.commit("Search", NOW - 20 * DAY, authored=NOW - 21 * DAY)
        three = self.commit("Cart", NOW - 10 * DAY, authored=NOW - 11 * DAY)
        four = self.commit("Pay", NOW - 5 * DAY)
        deployed = [{"name": "Checkout", "status": "SUCCESS"}, {"name": "Sync & Deploy", "status": "SUCCESS"},
                    {"name": "Build Android APK", "status": "UNSTABLE"}]
        unclear = [{"name": "Deploy", "status": "UNSTABLE"}]
        reader, fetch = self.reader(self.builds(
            (NOW - 95 * DAY, "SUCCESS", old),     # 1: before the period, marks where the first release begins
            (NOW - 29 * DAY, "SUCCESS", one),     # 2: a release
            (NOW - 28 * DAY, "SUCCESS", one),     # 3: re-run of the same commit: not a release
            (NOW - 19 * DAY, "FAILURE", two),     # 4: failed: not a release
            (NOW - 19 * DAY + HOUR, "UNSTABLE", two),  # 5: deployed, then the APK step failed: a failed release
            (NOW - 19 * DAY + 3 * HOUR, "SUCCESS", two),  # 6: good re-run: the failed release is restored, not a new one
            (NOW - 9 * DAY, "UNSTABLE", three),   # 7: the deploy itself was unstable: left out
            (NOW - 8 * DAY, "ABORTED", three),    # 8: never counts
            (NOW - 4 * DAY, "SUCCESS", "f" * 40),  # 9: a commit this copy doesn't have: still a release
            (NOW + DAY, "SUCCESS", four),         # 10: after the period
        ), stages={5: deployed, 7: unclear})
        result = self.measure({**JENKINS}, reader=reader)
        self.assertIsNone(result["jenkinsNote"])
        self.assertEqual(result["releases"], 3)
        self.assertEqual(result["leadHours"], [72.0, 49.0], "from the work's first written commit to the first deploy of it, the UNSTABLE one")
        self.assertEqual((result["failed"], result["restoreHours"]), (1, [2.0]), "the UNSTABLE deploy, restored by the good re-run")
        self.assertEqual(result["evidence"]["level"], 1)
        self.assertEqual(result["evidence"]["source"], "Jenkins deploy history (shop-deploy)")
        self.assertEqual(result["evidence"]["notes"], ["1 unstable build left out: Jenkins didn't show that the deploy finished before a later step failed."])
        self.assertTrue(all(call[0].startswith("https://ci.example.com/job/shop-deploy/") for call in fetch.calls))
        self.assertEqual(sum("wfapi" in call[0] for call in fetch.calls), 2, "stages are read for UNSTABLE builds in the period only")

    def test_a_dev_only_pipeline_is_measured_and_labelled(self):
        sha = self.commit("One", NOW - 10 * DAY)
        reader, _ = self.reader(self.builds((NOW - 9 * DAY, "SUCCESS", sha)))
        result = self.measure({**JENKINS, "environment": "dev"}, reader=reader)
        self.assertEqual((result["releases"], result["evidence"]["notes"]), (1, ["Measured on dev deploys, not production."]))
        part = dora.section(self.repo, "shop", result, GUIDE, [])
        self.assertEqual(part["evidence"], "Releases counted from Jenkins deploy history (shop-deploy) (evidence level 1 of 3, best: the deploy history).")
        self.assertIn("Measured on dev deploys, not production.", part["notes"])

    def test_without_jenkins_the_trigger_decides_the_level(self):
        merged = NOW - 10 * DAY
        self.commit("Add pipeline", NOW - 40 * DAY, path="infrastructure/jenkins/Jenkinsfile",
                    text="pipeline { parameters { string(name: 'DEPLOY_BRANCH', defaultValue: 'main') } }")
        for index in range(2):
            self.commit(f"Part {index}", merged, authored=merged - DAY)
        reader = jenkins.Jenkins(FakeJenkins({}), {})  # no token set
        result = self.measure({**JENKINS}, reader=reader)
        self.assertEqual(result["jenkinsNote"], jenkins.NOT_SET)
        self.assertEqual((result["used"]["release"], result["releases"]), ("merge", 2), "the PR's two commits count once")
        dev = self.measure({**JENKINS, "environment": "dev"}, reader=reader)
        self.assertIn("reached dev ", project_metrics(dev)["leadTime"][2], "the deploy tool's environment is kept when it falls back to git")
        self.assertEqual(result["evidence"], {"level": 3, "source": "merges on main in git, and your answers",
                                              "notes": ["Deploys are started by hand, so real deploys are probably fewer, and real lead "
                                                        "times longer, than shown."]})
        part = dora.section(self.repo, "shop", result, GUIDE, [])
        self.assertTrue(part["notes"][0].startswith(f"Jenkins was not used ({jenkins.NOT_SET}), so this project was measured from git"))
        self.assertNotIn(TOKEN, json.dumps(part))

        self.commit("Deploy on push", NOW - 2 * DAY, path="infrastructure/jenkins/Jenkinsfile",
                    text="pipeline { triggers { githubPush() } }")
        result = self.measure({**JENKINS}, reader=reader)
        self.assertEqual(result["evidence"]["level"], 2)
        self.assertEqual(result["evidence"]["source"], "the pipeline's trigger (it deploys on every push) and merges on main in git")


class GitHubActions(Repository):
    def gh(self, runs, before=(), status=None):
        calls = []

        def runner(command, limit):
            if command[0] != "gh":
                return run(command, limit)
            calls.append(command)
            if command[1:] == ["--version"]:
                return True, "gh version 2.60.0\n"
            if command[1:3] == ["auth", "status"]:
                return True, ""
            self.assertEqual(command[1:6], ["api", "--hostname", "github.com", "-X", "GET"], "read-only calls only")
            if status:
                return False, json.dumps({"message": "Not Found", "status": status})
            rows = before if any(arg.startswith("created=<") for arg in command) else runs
            return True, "".join(json.dumps({"sha": sha, "at": iso(at)}) + "\n" for sha, at in rows)

        return runner, calls

    def test_successful_runs_of_the_deploy_workflow(self):
        self.git("remote", "add", "origin", "https://github.com/acme/shop.git")
        old = self.commit("Old", NOW - 100 * DAY)
        one = self.commit("One", NOW - 20 * DAY, authored=NOW - 21 * DAY)
        two = self.commit("Two", NOW - 10 * DAY)
        runner, calls = self.gh([(one, NOW - 19 * DAY), (one, NOW - 18 * DAY), (two, NOW - 9 * DAY)], before=[(old, NOW - 99 * DAY)])
        result = self.measure({"release": "githubActions", "workflow": "deploy.yml", "branch": "main", "environment": "production"}, runner)
        self.assertIsNone(result["githubNote"])
        self.assertEqual(result["releases"], 2, "the re-run of the same commit doesn't count")
        self.assertEqual(result["evidence"]["source"], "GitHub Actions runs of deploy.yml")
        listing = next(call for call in calls if "repos/acme/shop/actions/workflows/deploy.yml/runs" in call and "--paginate" in call)
        self.assertIn("status=success", listing)

    def test_a_missing_workflow_falls_back_by_its_trigger(self):
        self.git("remote", "add", "origin", "https://github.com/acme/shop.git")
        self.commit("Workflow", NOW - 30 * DAY, path=".github/workflows/deploy.yml", text="on:\n  push:\n    branches: [main]\n")
        self.commit("One", NOW - 10 * DAY)
        runner, _ = self.gh([], status="404")
        result = self.measure({"release": "githubActions", "workflow": "deploy.yml", "branch": "main", "environment": "production"}, runner)
        self.assertEqual(result["githubNote"], "GitHub has no workflow deploy.yml in acme/shop, or your gh account can't see it")
        self.assertEqual((result["used"]["release"], result["releases"]), ("merge", 2))
        self.assertEqual(result["evidence"]["level"], 2)


class LeadTime(Repository):
    """Lead time v2: one reading per commit, from when it was written to the release that first shipped it."""

    def test_each_commit_is_read_once_and_split_at_level_1(self):
        base = self.commit("Base", NOW - 100 * DAY)
        merged = self.merge("search", [(NOW - 30 * DAY, NOW - 30 * DAY), (NOW - 29 * DAY, NOW - 29 * DAY)], NOW - 28 * DAY)
        direct = self.commit("Straight on main", NOW - 27 * DAY)  # written and committed at once
        result = self.measure(JENKINS, reader=self.jenkins((NOW - 95 * DAY, "SUCCESS", base), (NOW - 26 * DAY, "SUCCESS", merged),
                                                           (NOW - 25 * DAY, "SUCCESS", direct)))
        self.assertEqual(result["leadHours"], [96.0, 72.0, 48.0], "the merge carries no work; the direct commit is kept at Level 1")
        self.assertEqual(result["toMergeHours"], [48.0, 24.0, 0.0], "written to the merge, or to its own commit")
        self.assertEqual(result["toDeployHours"], [48.0, 48.0, 48.0], "landed on main to the deploy")
        why = project_metrics(result)["leadTime"][2]
        self.assertIn("(the middle of 3 commits in 2 releases, the last 90 days)", why)
        self.assertIn("Writing to merged: 24 hours. Merged to deployed: 48 hours. These are separate middles", why)
        self.assertIn("Squash-merged changes may read shorter than they were", " ".join(result["evidence"]["notes"]),
                      "the direct commit could be a squash merge, and GitHub isn't read for this project")

    def test_the_split_is_only_shown_with_a_deploy_history(self):
        self.commit("Base", NOW - 100 * DAY)
        self.merge("search", [(NOW - 30 * DAY, NOW - 30 * DAY)], NOW - 28 * DAY)
        result = self.measure({"release": "merge", "branch": "main"})
        self.assertEqual(result["leadHours"], [48.0])
        self.assertNotIn("toMergeHours", result)
        self.assertNotIn("Writing to merged", project_metrics(result)["leadTime"][2])

    def test_a_rollback_and_a_redeploy_add_nothing_twice(self):
        base = self.commit("Base", NOW - 100 * DAY)
        one = self.commit("One", NOW - 40 * DAY, authored=NOW - 41 * DAY)
        two = self.commit("Two", NOW - 30 * DAY, authored=NOW - 31 * DAY)
        three = self.commit("Three", NOW - 20 * DAY, authored=NOW - 21 * DAY)
        result = self.measure(JENKINS, reader=self.jenkins(
            (NOW - 95 * DAY, "SUCCESS", base), (NOW - 39 * DAY, "SUCCESS", one), (NOW - 29 * DAY, "SUCCESS", two),
            (NOW - 28 * DAY, "SUCCESS", two),    # re-run: nothing new
            (NOW - 27 * DAY, "SUCCESS", one),    # rollback: nothing new
            (NOW - 19 * DAY, "SUCCESS", three),  # ships Two again by its range, but Two was already counted
        ))
        self.assertEqual(result["releases"], 3)
        self.assertEqual(result["leadHours"], [48.0, 48.0, 48.0], "each commit once, by the first release that shipped it")

    def test_the_first_release_ever_adds_nothing_and_old_work_is_kept(self):
        first = self.commit("First", NOW - 50 * DAY, authored=NOW - 51 * DAY)
        self.git("tag", "v1.0", first)
        old = self.commit("Old branch work", NOW - 10 * DAY, authored=NOW - 400 * DAY)
        self.git("tag", "v1.1", old)
        result = self.measure({"release": "tag", "tagPattern": "v*"})
        self.assertEqual(result["releases"], 2)
        self.assertEqual(result["leadHours"], [9360.0], "v1.0 has nothing before it; a 390-day-old commit is not capped")

    def test_a_commit_written_after_its_release_counts_zero(self):
        base = self.commit("Base", NOW - 100 * DAY)
        skewed = self.commit("Clock ahead", NOW - 10 * DAY, authored=NOW - 5 * DAY)
        result = self.measure(JENKINS, reader=self.jenkins((NOW - 95 * DAY, "SUCCESS", base), (NOW - 9 * DAY, "SUCCESS", skewed)))
        self.assertEqual(result["leadHours"], [0.0])

    def test_with_and_without_claude_is_per_commit(self):
        base = self.commit("Base", NOW - 100 * DAY)
        helped_at = NOW - 30 * DAY
        merged = self.merge("mixed", [(helped_at - DAY, helped_at), (NOW - 29 * DAY - 6 * HOUR, NOW - 29 * DAY)], NOW - 28 * DAY)
        self.git("config", "user.email", "test@example.com")
        result = self.measure(JENKINS, reader=self.jenkins((NOW - 95 * DAY, "SUCCESS", base), (NOW - 27 * DAY, "SUCCESS", merged)),
                              work=ClaudeWork(commits=(helped_at,)))
        self.assertEqual(result["you"]["withClaude"]["leadHours"], [96.0], "only the commit Claude made")
        self.assertEqual(result["you"]["withoutClaude"]["leadHours"], [54.0], "the other commit of the same release")
        self.assertEqual(result["you"]["withoutClaude"]["releases"], 0, "the release itself counts as with Claude")

    def test_fewer_than_three_commits_is_not_enough(self):
        part = dora.section(self.repo, "shop", {"name": "shop", "used": {"release": "merge", "branch": "main", "failure": "revert"},
                                                "releases": 2, "perWeek": 0.16,
                                                "leadHours": [5.0, 6.0], "leadReleases": 2, "failed": 0, "restoreHours": []}, GUIDE, [])
        lead = next(metric for metric in part["metrics"] if metric["id"] == "leadTime")
        self.assertEqual(lead["now"], "Not enough data yet")


class SquashMerges(Repository):
    """A squash-merged commit starts at its PR's first commit, read from GitHub only when the project already uses it."""

    def gh(self, runs, pulls, fail=False):
        calls = []

        def runner(command, limit):
            if command[0] != "gh":
                return run(command, limit)
            calls.append(command)
            if command[1:] == ["--version"]:
                return True, "gh version 2.60.0\n"
            if command[1:3] == ["auth", "status"]:
                return True, ""
            path = next(arg for arg in command[6:] if arg.startswith("repos/"))
            if path.endswith("/runs"):
                rows = [] if any(arg.startswith("created=<") for arg in command) else runs
                return True, "".join(json.dumps({"sha": sha, "at": iso(at)}) + "\n" for sha, at in rows)
            if fail:
                return False, json.dumps({"message": "API rate limit exceeded", "status": "403"})
            if path.endswith("/pulls"):
                sha = path.split("/")[-2]
                return True, "".join(json.dumps({"number": number, "merge": sha}) + "\n" for number in pulls.get(sha, {}))
            number = int(path.split("/")[-2])
            started = next(times for found in pulls.values() for key, times in found.items() if key == number)
            return True, "".join(json.dumps({"at": iso(at)}) + "\n" for at in started)

        return runner, calls

    def setup_repo(self):
        self.git("remote", "add", "origin", "https://github.com/acme/shop.git")
        base = self.commit("Base", NOW - 60 * DAY)
        squashed = self.commit("Search (#7)", NOW - 10 * DAY)  # squash: written and committed at once
        return base, squashed

    ACTIONS = {"release": "githubActions", "workflow": "deploy.yml", "branch": "main", "environment": "production"}

    def test_the_prs_first_commit_is_the_start(self):
        base, squashed = self.setup_repo()
        runner, calls = self.gh([(base, NOW - 59 * DAY), (squashed, NOW - 9 * DAY)], {squashed: {7: [NOW - 13 * DAY, NOW - 12 * DAY]}})
        result = self.measure(self.ACTIONS, runner)
        self.assertEqual(result["leadHours"], [96.0], "from the PR's first commit to the deploy")
        self.assertEqual(result["evidence"]["notes"], [])
        self.assertTrue(any(f"repos/acme/shop/commits/{squashed}/pulls" in call for call in calls))

    def test_without_github_its_own_time_is_used_with_a_note(self):
        base, squashed = self.setup_repo()
        runner, _ = self.gh([(base, NOW - 59 * DAY), (squashed, NOW - 9 * DAY)], {}, fail=True)
        result = self.measure(self.ACTIONS, runner)
        self.assertEqual(result["leadHours"], [24.0])
        self.assertIn("Squash-merged changes may read shorter than they were", " ".join(result["evidence"]["notes"]))

    def test_no_github_call_for_a_project_that_doesnt_use_github(self):
        _, squashed = self.setup_repo()
        runner, calls = self.gh([], {squashed: {7: [NOW - 13 * DAY]}})
        result = self.measure({"release": "merge", "branch": "main"}, runner)
        self.assertEqual(calls, [], "the consent notice only covers GitHub for GitHub answers")
        self.assertEqual(result["leadHours"], [], "at Level 3 a commit made at once shows nothing, so it is left out")

    def test_lookups_stop_at_the_cap(self):
        base, first = self.setup_repo()
        second = self.commit("Cart (#8)", NOW - 5 * DAY)
        runner, calls = self.gh([(base, NOW - 95 * DAY), (first, NOW - 9 * DAY), (second, NOW - 4 * DAY)],
                                {first: {7: [NOW - 13 * DAY]}, second: {8: [NOW - 8 * DAY]}})
        with mock.patch.object(delivery, "MAX_SQUASH_LOOKUPS", 1):
            result = self.measure(self.ACTIONS, runner)
        self.assertEqual(result["leadHours"], [96.0, 24.0], "the first from its PR; the second, over the cap, from its own time")
        self.assertEqual(sum(1 for call in calls if any(arg.endswith("/pulls") for arg in call)), 1)
        self.assertIn("Squash-merged changes may read shorter than they were", " ".join(result["evidence"]["notes"]))


class TimeToRestore(Repository):
    """Time to restore v2 on real git history: the clock stops at the deploy that brought service back."""

    def test_a_deploy_still_broken_is_told_apart(self):
        base = self.commit("Base", NOW - 100 * DAY)
        one = self.commit("One", NOW - 6 * DAY)
        with mock.patch.object(jenkins.Jenkins, "unstable", return_value=jenkins.DEPLOYED_THEN_BROKE):
            result = self.measure(JENKINS, reader=self.jenkins((NOW - 95 * DAY, "SUCCESS", base), (NOW - 5 * DAY, "UNSTABLE", one)))
        self.assertEqual((result["failed"], result["restoreHours"], result["openHours"], result["openSince"]),
                         (1, [], [120.0], [NOW - 5 * DAY]), "no good deploy after it: not restored, and not in the middle time")
        why = project_metrics(result)["timeToRestore"][2]
        self.assertEqual(why, "1 release failed, and none is restored yet. 1 failure is still not restored after 5 days "
                              "(release of 26 Nov).")

    def test_a_fix_committed_but_not_deployed_restores_nothing(self):
        base = self.commit("Base", NOW - 100 * DAY)
        login = self.commit("Login", NOW - 10 * DAY, path="login.py", text="v1")
        self.git("revert", "--no-edit", login, when=NOW - 9 * DAY)
        result = self.measure(JENKINS, reader=self.jenkins((NOW - 95 * DAY, "SUCCESS", base), (NOW - 10 * DAY + HOUR, "SUCCESS", login)))
        self.assertEqual((result["failed"], result["restoreHours"]), (0, []),
                         "the revert isn't deployed, so nothing names the failure yet, and nothing is restored")

    def test_a_rollback_is_restored_by_that_deploy_with_no_fix_side(self):
        self.git("config", "user.email", "test@example.com")
        base = self.commit("Base", NOW - 100 * DAY)
        one = self.commit("One", NOW - 40 * DAY)
        two = self.commit("Two", NOW - 30 * DAY)
        result = self.measure(JENKINS, reader=self.jenkins(
            (NOW - 95 * DAY, "SUCCESS", base), (NOW - 39 * DAY, "SUCCESS", one), (NOW - 29 * DAY, "SUCCESS", two),
            (NOW - 29 * DAY + 5 * HOUR, "SUCCESS", one)))
        self.assertEqual((result["restoreHours"], result["restoredBy"]), ([5.0], {"rollback": 1}))
        self.assertEqual((result["you"]["withClaude"]["restoreHours"], result["you"]["withoutClaude"]["restoreHours"],
                          result["you"]["restoreNoFix"]), ([], [], 1), "no fix commit made it, so it's in neither column")


class ChangeFailure(Repository):
    """Change failure rate v2 on real git history."""

    def revert(self, sha, when):
        self.git("revert", "--no-edit", sha, when=when)
        return self.git("rev-parse", "HEAD")

    def test_a_revert_blames_the_release_that_shipped_the_reverted_commit(self):
        self.commit("Base", NOW - 100 * DAY)
        login = self.commit("Login", NOW - 30 * DAY, path="login.py", text="v1")
        self.commit("Search", NOW - 29 * DAY, path="search.py")
        self.revert(login, NOW - 28 * DAY)
        result = self.measure({"release": "merge", "branch": "main"})
        self.assertEqual((result["releases"], result["failed"], result["failedBy"]), (3, 1, {"revert": 1}))
        self.assertEqual(result["restoreHours"], [48.0], "from the Login release, not the Search release v1 would have blamed")
        self.assertNotIn(login, json.dumps(result), "no commit name leaves the module")

    def test_a_revert_shipped_in_the_same_deploy_blames_nothing(self):
        base = self.commit("Base", NOW - 100 * DAY)
        login = self.commit("Login", NOW - 30 * DAY, path="login.py", text="v1")
        reverted = self.revert(login, NOW - 29 * DAY)
        result = self.measure(JENKINS, reader=self.jenkins((NOW - 95 * DAY, "SUCCESS", base), (NOW - 28 * DAY, "SUCCESS", reverted)))
        self.assertEqual((result["releases"], result["failed"]), (1, 0), "fixed before it was deployed")
        self.assertTrue(result["ruleMatched"])

    def test_a_rollback_deploy_fails_the_release_it_undid(self):
        base = self.commit("Base", NOW - 100 * DAY)
        one = self.commit("One", NOW - 40 * DAY)
        two = self.commit("Two", NOW - 30 * DAY)
        result = self.measure(JENKINS, reader=self.jenkins(
            (NOW - 95 * DAY, "SUCCESS", base), (NOW - 39 * DAY, "SUCCESS", one), (NOW - 29 * DAY, "SUCCESS", two),
            (NOW - 29 * DAY + 5 * HOUR, "SUCCESS", one),  # rollback to One
            (NOW - 28 * DAY, "FAILURE", two),               # a failed run never deployed: not a failure
        ))
        self.assertEqual((result["releases"], result["failed"], result["failedBy"], result["restoreHours"]),
                         (2, 1, {"rollback": 1}, [5.0]))
        tags = self.measure({"release": "tag", "tagPattern": "v*"})
        self.assertEqual(tags["failed"], 0, "no tags here; and tags are never read as rollbacks")

    def test_rollbacks_come_only_from_a_deploy_tool(self):
        one = self.commit("One", NOW - 40 * DAY)
        self.git("tag", "v1", one)
        two = self.commit("Two", NOW - 30 * DAY)
        self.git("tag", "v2", two)
        self.git("tag", "-a", "v2-old", "-m", "x", one, when=NOW - 29 * DAY)
        self.assertEqual(self.measure({"release": "tag", "tagPattern": "v*"})["failed"], 0)

    def test_a_rule_that_matched_nothing_shows_no_level_and_the_hint(self):
        self.commit("Base", NOW - 100 * DAY)
        for day in range(6):
            self.commit(f"fix: part {day}" if day % 2 else f"Feature {day}", NOW - (30 - day) * DAY)
        result = self.measure({"release": "merge", "branch": "main"})
        self.assertEqual((result["releases"], result["failed"], result["ruleMatched"], result["fixesNamed"]), (6, 0, False, 3))
        part = dora.section(self.repo, "shop", result, GUIDE, [])
        failure = next(metric for metric in part["metrics"] if metric["id"] == "changeFailure")
        self.assertEqual((failure["now"], failure["level"]), ("No failure found by your rule", None))
        self.assertIn("3 commits start with fix:", failure["why"])
        keyed = self.measure({"release": "merge", "branch": "main", "failure": "keywords", "keywords": ["fix:"]})
        self.assertEqual(keyed["failed"], 3, "opting in counts each fix: against the release before it")

    def test_under_five_releases_shows_the_counts_only(self):
        self.commit("Base", NOW - 100 * DAY)
        self.commit("One", NOW - 30 * DAY)
        self.commit('Revert "One"', NOW - 29 * DAY)
        result = self.measure({"release": "merge", "branch": "main"})
        part = dora.section(self.repo, "shop", result, GUIDE, [])
        failure = next(metric for metric in part["metrics"] if metric["id"] == "changeFailure")
        self.assertEqual((failure["now"], failure["level"]), ("Not enough data yet", None))
        self.assertEqual(failure["why"], "1 of 2 releases caused a failure. Not enough releases yet for a rate (needs 5).")

    def test_with_and_without_claude_follows_the_reverted_commit(self):
        self.git("config", "user.email", "test@example.com")
        base = self.commit("Base", NOW - 100 * DAY)
        helped_at = NOW - 30 * DAY
        self.git("checkout", "-q", "-b", "mixed")
        claude = self.commit("Claude's part", helped_at, path="a.py")
        self.commit("My part", NOW - 29 * DAY, path="b.py")
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--no-ff", "mixed", "-m", "Merge branch 'mixed'", when=NOW - 28 * DAY)
        mixed = self.git("rev-parse", "HEAD")
        reverted = self.revert(claude, NOW - 26 * DAY)
        work = ClaudeWork(commits=(helped_at,))
        rows = ((NOW - 95 * DAY, "SUCCESS", base), (NOW - 27 * DAY, "SUCCESS", mixed))

        before = self.measure(JENKINS, reader=self.jenkins(*rows), work=work)
        self.assertEqual((before["failed"], before["you"]["mixed"]), (0, 1), "the revert isn't deployed yet; the mixed release is left out")
        self.assertEqual((before["you"]["withClaude"]["failureReleases"], before["you"]["withoutClaude"]["failureReleases"]), (0, 0))
        part = dora.section(self.repo, "shop", before, GUIDE, [])
        self.assertIn("1 of your releases mixed commits with and without Claude, so it is not in the change failure comparison.", part["notes"])

        after = self.measure(JENKINS, reader=self.jenkins(*rows, (NOW - 25 * DAY, "SUCCESS", reverted)), work=work)
        helped, alone = after["you"]["withClaude"], after["you"]["withoutClaude"]
        self.assertEqual((after["failed"], after["failedBy"], after["you"]["mixed"]), (1, {"revert": 1}, 0))
        self.assertEqual((helped["failureReleases"], helped["failed"]), (1, 1),
                         "the reverted commit was Claude's, so the mixed release's failure is on the Claude side")
        self.assertEqual((alone["failureReleases"], alone["failed"]), (1, 0), "the revert's own release, by hand")
        self.assertEqual((helped["restoreHours"], alone["restoreHours"]), ([], [48.0]),
                         "the restore goes to whoever made the fix (by hand, without Claude), and ends when the revert was "
                         "deployed two days on, not when it was committed a day on")
        self.assertEqual(helped["releases"], 1, "deploys still count the release as with Claude (D1)")

    def test_a_revert_more_than_7_days_later_blames_nothing(self):
        base = self.commit("Base", NOW - 100 * DAY)
        login = self.commit("Login", NOW - 30 * DAY, path="login.py")
        reverted = self.revert(login, NOW - 21 * DAY)
        result = self.measure(JENKINS, reader=self.jenkins((NOW - 95 * DAY, "SUCCESS", base), (NOW - 29 * DAY, "SUCCESS", login),
                                                           (NOW - 20 * DAY, "SUCCESS", reverted)))
        self.assertEqual(result["failed"], 0, "a revert 9 days on is a change of plan, and the rule doesn't take over")


class ProjectList(Repository):
    def test_pipelines_are_listed_for_the_setup_question(self):
        self.commit("CI", NOW - 5 * DAY, path=".github/workflows/deploy.yml", text="on: push\n")
        self.commit("Jenkins", NOW - 4 * DAY, path="ci/Jenkinsfile", text="pipeline {}")
        project = dora.describe_projects([self.repo], {}, UNTIL)[0]
        self.assertEqual(project["pipelines"], {"githubWorkflows": ["deploy.yml"], "jenkinsfile": "ci/Jenkinsfile"})


if __name__ == "__main__":
    unittest.main()
