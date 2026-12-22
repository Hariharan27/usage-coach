"""/usage-coach:dora: the setup answers, each project's report section, and the whole command through its real command line."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

from helpers import DAY, MINUTE, PLUGIN, REPO, cli, human, reply, write_log

from usage_coach import dora
from usage_coach.delivery import ClaudeWork
from usage_coach.dora_config import describe, parse_answers, suggest, validate
from usage_coach.goals import DORA_METRICS
from usage_coach.store import CoachError

GUIDE = json.loads((PLUGIN / "data" / "feature-guide.json").read_text(encoding="utf-8"))


class Answers(unittest.TestCase):
    def test_each_release_answer_keeps_only_what_it_needs(self):
        self.assertEqual(validate({"release": "merge"}, "main"), {"release": "merge", "branch": "main", "failure": "revert"})
        self.assertEqual(validate({"release": "tag", "tagPattern": "release-*"}),
                         {"release": "tag", "tagPattern": "release-*", "failure": "revert"})
        self.assertEqual(validate({"release": "tag"})["tagPattern"], "v*")
        self.assertEqual(validate({"release": "branch", "branch": "origin/production"})["branch"], "production")
        self.assertEqual(validate({"release": "githubDeployment"}, "main"),
                         {"release": "githubDeployment", "branch": "main", "environment": "production", "failure": "revert"})
        self.assertEqual(validate({"release": "githubRelease", "failure": "incidentLabel"}),
                         {"release": "githubRelease", "failure": "incidentLabel", "incidentLabel": "incident"})
        self.assertEqual(validate({"release": "none", "failure": "keywords"}), {"release": "none"}, "nothing else is asked")

    def test_failure_answers(self):
        self.assertEqual(validate({"release": "tag", "failure": "hotfixBranch"})["hotfixPrefix"], "hotfix/")
        self.assertEqual(validate({"release": "tag", "failure": "keywords", "keywords": "rollback, broken build, rollback"})["keywords"],
                         ["rollback", "broken build"])

    def test_wrong_answers_are_refused_with_a_clear_message(self):
        for answers, message in (
            ({"release": "deploy"}, "release must be one of"),
            ({"release": "merge"}, "which branch is production"),
            ({"release": "branch", "branch": "--upload-pack=x"}, "not a branch name"),
            ({"release": "branch", "branch": "a..b"}, "not a branch name"),
            ({"release": "tag", "tagPattern": "v* ; rm"}, "not a tag pattern"),
            ({"release": "tag", "failure": "keywords"}, "Give 1 to 10 keywords"),
            ({"release": "tag", "failure": "keywords", "keywords": ",".join(f"word{n}" for n in range(11))}, "Give 1 to 10 keywords"),
            ({"release": "tag", "failure": "keywords", "keywords": "x"}, "2 to 40 characters"),
            ({"release": "tag", "colour": "blue"}, "Unknown answer: colour"),
        ):
            with self.subTest(answers), self.assertRaisesRegex(CoachError, message):
                validate(answers)

    def test_when_service_is_restored_is_no_longer_asked(self):
        for answer in ("fix", "nextRelease", "later"):
            with self.subTest(answer):
                self.assertNotIn("restore", validate({"release": "tag", "restore": answer}),
                                 "an older answer is accepted and dropped: the evidence says when service was back")

    def test_answer_lines(self):
        self.assertEqual(parse_answers("release: tag\n\n tagPattern : v*\r\n"), {"release": "tag", "tagPattern": "v*"})
        for text, message in (("release tag", "must look like"), ("release: a\nrelease: b", "twice"), ("\n", "Send the answers")):
            with self.subTest(text), self.assertRaisesRegex(CoachError, message):
                parse_answers(text)

    def test_the_setup_reads_as_one_sentence(self):
        self.assertEqual(describe(validate({"release": "tag", "failure": "hotfixBranch"})),
                         "A release is one of the tags matching v*. A release fails when, within 7 days, a revert names a commit it "
                         "shipped, a deploy rolls it back or breaks after it went out, or it is followed by a merge of a hotfix/ branch. "
                         "Service counts as restored when the rollback, the next good deploy or the release with the fix goes out, or "
                         "the incident issue closes.")
        self.assertEqual(describe({"release": "none"}), "Not deployed, so it is not measured.")

    def test_suggestions(self):
        self.assertEqual(suggest("trunk", [])["branch"], "trunk")
        self.assertEqual(suggest(None, ["v1.0"])["release"], "merge", "one tag is not a habit")
        self.assertEqual(suggest("main", ["v1.0", "v1.1", "build-7"])["tagPattern"], "v*")
        self.assertEqual(suggest("main", ["2026.1", "2026.2"])["tagPattern"], "*")
        for setup in (suggest("main", []), suggest("main", ["v1", "v2"])):
            self.assertEqual(validate(setup, "main"), setup, "a suggestion is always a valid answer")


SETUP = {"release": "merge", "branch": "main", "failure": "revert"}


def group(releases=0, lead=(), failed=0, restore=()):
    return {"releases": releases, "perWeek": round(releases / (90 / 7), 2), "leadHours": list(lead), "failed": failed, "restoreHours": list(restore)}


def reading(releases=20, lead=(30, 30, 30), failed=3, restore=(2, 2, 2), note=None, used=SETUP, you=None, you_note=None):
    return {"name": "shop", "used": used, "githubNote": note, **group(releases, lead, failed, restore), "you": you, "youNote": you_note}


class Section(unittest.TestCase):
    def test_a_project_section(self):
        part = dora.section("/w/shop", "shop", reading(), GUIDE, [])
        self.assertEqual([metric["id"] for metric in part["metrics"]], [metric.id for metric in DORA_METRICS])
        by_id = {metric["id"]: metric for metric in part["metrics"]}
        self.assertEqual(by_id["deployFrequency"]["now"], "1.6 a week")
        self.assertEqual(by_id["deployFrequency"]["level"]["name"], "Practicing")
        self.assertEqual(by_id["leadTime"]["level"]["name"], "Practicing")
        self.assertEqual(by_id["changeFailure"]["now"], "15%")
        self.assertEqual(by_id["timeToRestore"]["level"]["name"], "Practicing")
        self.assertEqual(part["card"]["level"], "Practicing", "(2 + 2 + 3 + 2) // 4")
        self.assertEqual(by_id["leadTime"]["feature"], GUIDE["entries"]["leadTime"]["feature"])
        self.assertEqual(part["notes"], [])
        self.assertEqual(part["snapshot"]["setup"], SETUP)
        self.assertEqual(set(part["snapshot"]["metrics"]), {metric.id for metric in DORA_METRICS})

    def test_notes_for_github_and_thin_data(self):
        part = dora.section("/w/shop", "shop", reading(releases=1, lead=(), failed=0, restore=(), note="gh is not installed"), GUIDE, [])
        self.assertEqual(len(part["notes"]), 2)
        self.assertTrue(part["notes"][0].startswith("GitHub data was not used (gh is not installed)"))
        self.assertIn("Only 1 release in 90 days", part["notes"][1])

    def test_no_release_points_to_the_setup(self):
        part = dora.section("/w/shop", "shop", reading(releases=0, lead=(), failed=0, restore=()), GUIDE, [])
        self.assertEqual(part["notes"], ["No release in 90 days. If this project does release, check what counts as a release for it "
                                         "with /usage-coach:dora setup shop."])
        self.assertEqual(part["metrics"][0]["level"]["name"], "Basic", "none a week is a real answer")

    def test_a_skipped_project(self):
        self.assertEqual(dora.section("/w/lib", "lib", {"name": "lib", "skipped": "you said this project is not deployed"}, GUIDE, []),
                         {"name": "lib", "skipped": "you said this project is not deployed"})

    def test_last_month_counts_only_with_the_same_rules(self):
        earlier = dora.section("/w/shop", "shop", reading(releases=8), GUIDE, [])["snapshot"]
        snapshots = [{"projects": {"/w/shop": earlier}}]
        same = dora.section("/w/shop", "shop", reading(releases=20), GUIDE, snapshots)
        frequency = next(metric for metric in same["metrics"] if metric["id"] == "deployFrequency")
        self.assertEqual(frequency["progress"]["change"], "0.6 a week to 1.6 a week")
        changed = dora.section("/w/shop", "shop", reading(releases=20, used={**SETUP, "branch": "release"}), GUIDE, snapshots)
        self.assertTrue(all(metric["progress"] is None for metric in changed["metrics"]), "different rules, so no comparison")
        newer_changed = [{"projects": {"/w/shop": earlier}}, {"projects": {"/w/shop": {**earlier, "setup": {**SETUP, "branch": "x"}}}}]
        again = dora.section("/w/shop", "shop", reading(releases=20), GUIDE, newer_changed)
        self.assertTrue(all(metric["progress"] is None for metric in again["metrics"]), "only the newest earlier month is compared")

    def test_you_with_and_without_claude(self):
        you = {"withClaude": group(9, [10, 12, 14], 1, [2]), "withoutClaude": group(6, [40, 50, 60], 0)}
        part = dora.section("/w/shop", "shop", reading(you=you), GUIDE, [])
        rows = {row["id"]: row for row in part["split"]}
        self.assertEqual(rows["leadTime"], {"id": "leadTime", "name": "Lead time for changes", "team": "30 hours",
                                            "withClaude": "12 hours", "withoutClaude": "50 hours"})
        self.assertEqual(rows["changeFailure"]["withClaude"], "11%")
        self.assertEqual(rows["timeToRestore"]["withoutClaude"], "Not enough data yet", "no failure, so no restore time")
        self.assertEqual(part["compared"], [
            "You shipped 0.7 a week with Claude and 0.5 a week without: better with Claude.",
            "Your commits with Claude reached production in 12 hours, without Claude in 50 hours: better with Claude.",
            "11% of your releases with Claude caused a failure, 0% without: better without Claude."])
        self.assertEqual(part["card"]["level"], "Practicing", "levels stay the team's")
        self.assertNotIn("level", part["split"][0])

    def test_restores_split_by_who_made_the_fix(self):
        you = {"withClaude": group(9, [10, 12, 14], 1, [2, 3, 4]), "withoutClaude": group(6, [40, 50, 60], 0, [5, 6, 7]),
               "restoreNoFix": 2}
        part = dora.section("/w/shop", "shop", reading(you=you), GUIDE, [])
        rows = {row["id"]: row for row in part["split"]}
        self.assertEqual((rows["timeToRestore"]["withClaude"], rows["timeToRestore"]["withoutClaude"]), ("3 hours", "6 hours"))
        self.assertIn("Your fixes made with Claude brought service back in 3 hours, without Claude in 6 hours: better with Claude.",
                      part["compared"])
        self.assertIn("2 restores were made by no fix commit (a rollback, a good re-deploy or an incident closed), so they are not "
                      "in the time to restore comparison.", part["notes"])
        thin = {**you, "withClaude": group(1, [10], 1, [2, 3, 4])}
        rows = {row["id"]: row for row in dora.section("/w/shop", "shop", reading(you=thin), GUIDE, [])["split"]}
        self.assertEqual(rows["timeToRestore"]["withClaude"], "3 hours", "3 restores are enough, however few releases the column has")
        two = {**you, "withClaude": group(9, [10, 12, 14], 1, [2, 3])}
        rows = {row["id"]: row for row in dora.section("/w/shop", "shop", reading(you=two), GUIDE, [])["split"]}
        self.assertEqual(rows["timeToRestore"]["withClaude"], "Not enough data yet", "needs 3 restores")

    def test_a_thin_column_shows_no_numbers_and_no_comparison(self):
        you = {"withClaude": group(2, [10, 12]), "withoutClaude": group(6, [40, 50, 60])}
        part = dora.section("/w/shop", "shop", reading(you=you), GUIDE, [])
        self.assertEqual({row["withClaude"] for row in part["split"]}, {"Not enough data yet"})
        self.assertEqual(part["compared"], [])

    def test_no_split_without_your_email(self):
        part = dora.section("/w/shop", "shop", reading(you_note="git has no user.email"), GUIDE, [])
        self.assertEqual((part["split"], part["compared"], part["youNote"]), ([], [], "git has no user.email"))

    def test_report_data_keeps_snapshots_out_of_the_page(self):
        data = dora.report_data([dora.section("/w/shop", "shop", reading(), GUIDE, []), {"name": "lib", "skipped": "x"}], 1)
        self.assertEqual([part["name"] for part in data["projects"]], ["shop"])
        self.assertNotIn("snapshot", data["projects"][0])
        self.assertEqual(data["skipped"], [{"name": "lib", "skipped": "x"}])

    def test_what_claude_did_in_each_repository(self):
        with tempfile.TemporaryDirectory() as folder:
            repo = os.path.join(folder, "shop")
            other = os.path.join(folder, "web")
            for path in (repo, other):
                os.makedirs(os.path.join(path, ".git"))
            sessions = [
                SimpleNamespace(project=repo, work={"commits": [5_000, 9_000], "editedAt": {f"{repo}/src/a.py": 2_000, f"{repo}/b.py": 3_000,
                                                                                         "/elsewhere/c.py": 4_000, "relative.py": 1}}),
                SimpleNamespace(project=os.path.join(repo, "src"), work={"commits": [9_000, True], "editedAt": {f"{repo}/src/a.py": 8_000}}),
                SimpleNamespace(project=other, work={"editedAt": {f"{repo}/b.py": 7_000}}),
                SimpleNamespace(project=None, work=None),
            ]
            work = dora.claude_work(sessions, [repo, other])
        self.assertEqual(work[repo], ClaudeWork((5, 9), {"src/a.py": (2, 8), "b.py": (3, 7)}),
                         "a file counts for the repository it is in, whichever chat changed it")
        self.assertEqual(work[other], ClaudeWork())

    def test_projects_sharing_a_folder_name_are_told_apart(self):
        self.assertEqual(dora._names(["/a/app", "/b/app", "/c/web"]), {"/a/app": "app (a)", "/b/app": "app (b)", "/c/web": "web"})


GIT = shutil.which("git")


@unittest.skipUnless(GIT, "git is not installed")
class Command(unittest.TestCase):
    """The whole command, from Claude Code logs to the report, with a real git project."""

    def setUp(self):
        # The coach skips projects in temporary folders, so the project lives in a folder of its own under the repository.
        self.root = Path(tempfile.mkdtemp(prefix=".dora-test-", dir=REPO))
        self.addCleanup(shutil.rmtree, self.root, True)
        self.project = self.root / "work" / "shop"
        self.project.mkdir(parents=True)
        now = int(time.time())
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "test@example.com")
        self.commit("Start", now - 40 * 86400)
        self.git("checkout", "-q", "-b", "feature")
        self.commit("Cart", now - 12 * 86400)
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--no-ff", "feature", "-m", "Merge branch 'feature'", when=now - 10 * 86400)
        self.commit('Revert "Cart"\n\nCo-Authored-By: Claude <noreply@anthropic.com>', now - 9 * 86400)
        self.git("tag", "v1.0")
        self.git("tag", "v1.1")
        at = int(time.time() * 1000)
        for i in range(6):
            when = at - (i + 1) * DAY
            write_log(self.root / "claude" / "projects", f"s{i}", [human(when, f"Fix bug {i}", cwd=str(self.project)), reply(when + MINUTE, "Done")])

    def git(self, *args, when=None):
        env = {**os.environ, "GIT_CONFIG_NOSYSTEM": "1", "HOME": str(self.root)}
        if when is not None:
            env.update(GIT_AUTHOR_DATE=f"@{when} +0000", GIT_COMMITTER_DATE=f"@{when} +0000")
        subprocess.run(["git", "-C", str(self.project), "-c", "user.name=Test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false",
                        *args], check=True, env=env, capture_output=True)

    def commit(self, message, when):
        self.git("commit", "-q", "--allow-empty", "-m", message, when=when)

    def step(self, *args, answer=""):
        result = cli(self.root, *args, answer=answer)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def fails(self, expected, *args, answer=""):
        result = cli(self.root, *args, answer=answer)
        self.assertEqual(result.returncode, 1, args)
        self.assertRegex(result.stderr, expected)
        self.assertNotIn("Traceback", result.stderr)

    def test_from_logs_to_a_report_per_project(self):
        self.assertFalse(json.loads(self.step("dora-status"))["accepted"])
        self.fails("get a yes", "dora-projects")
        self.fails("get a yes", "dora-report")
        self.step("dora-accept")
        self.assertTrue(json.loads(self.step("dora-status"))["accepted"])
        self.fails("Run \"dora-projects\" first", "dora-setup", "shop", answer="release: merge")

        projects = json.loads(self.step("dora-projects"))["projects"]
        self.assertEqual(len(projects), 1)
        shop = projects[0]
        self.assertEqual((shop["name"], shop["mainBranch"], shop["commitsOnMainIn90Days"], shop["tagsIn90Days"]), ("shop", "main", 3, 2))
        self.assertEqual((shop["github"], shop["gh"], shop["saved"]), (None, "the project has no origin remote", None))
        self.assertEqual(shop["suggested"]["release"], "tag")

        self.fails("is not one of the projects: shop", "dora-setup", "web", answer="release: merge")
        self.fails("release must be one of", "dora-setup", "shop", answer="release: sometimes")
        self.fails("Ask the questions for shop first", "dora-report", "shop")
        saved = json.loads(self.step("dora-setup", "shop", answer="release: merge\nfailure: revert\nrestore: fix\n"))
        self.assertEqual(saved["setup"], "A release is one of the merges and pushes to main. A release fails when, within 7 days, a revert "
                                         "names a commit it shipped, a deploy rolls it back or breaks after it went out, or it is followed "
                                         "by a revert or a hotfix. Service counts as restored when the rollback, the next good deploy or "
                                         "the release with the fix goes out, or the incident issue closes.")
        # A setup saved by an earlier version still has the restore answer: the report says once that it is no longer used.
        answers = self.root / "data" / "dora.json"
        stored = json.loads(answers.read_text(encoding="utf-8"))
        self.assertNotIn("restore", next(iter(stored["projects"].values()))["setup"], "a new answer isn't saved")
        for entry in stored["projects"].values():
            entry["setup"]["restore"] = "nextRelease"
        answers.write_text(json.dumps(stored), encoding="utf-8")

        result = json.loads(self.step("dora-report", "--no-open"))
        self.assertEqual(len(result["projects"]), 1)
        part = result["projects"][0]
        self.assertEqual(part["name"], "shop")
        self.assertEqual([metric["name"] for metric in part["metrics"]], [metric.name for metric in DORA_METRICS])
        self.assertEqual(part["metrics"][0]["now"], "0.2 a week", "3 releases in 90 days")
        self.assertEqual(part["notes"], ["Restore time now ends when the fix reached production; your earlier answer to when service "
                                         "is restored is no longer used.",
                                         "Only 3 releases in 90 days, so these numbers can move a lot from month to month."])
        stored = json.loads(answers.read_text(encoding="utf-8"))
        self.assertNotIn("restore", next(iter(stored["projects"].values()))["setup"], "said once, then dropped from the saved answers")
        self.assertEqual(part["withAndWithoutClaude"], "Not enough of your own releases yet to compare.", "1 with Claude, 2 without")

        data = self.root / "data"
        page = Path(result["report"]).read_text(encoding="utf-8")
        self.assertTrue(Path(result["report"]).name.startswith("dora-"))
        shown = json.loads(re.search(r'id="data">(.*?)</script>', page, re.DOTALL)[1])
        self.assertEqual(shown["projects"][0]["card"]["name"], "Delivery (DORA)")
        split = {row["id"]: row for row in shown["projects"][0]["split"]}
        self.assertEqual((split["deployFrequency"]["withClaude"], split["deployFrequency"]["withoutClaude"]),
                         ("Not enough data yet", "Not enough data yet"))
        self.assertEqual(shop["claudeCommits"], 0)
        self.assertNotIn("Cart", page, "no commit subject reaches the page")
        self.assertNotIn(str(self.project), page, "nor the project's path")
        self.assertFalse((data / "dora-work").exists(), "working files are removed")
        snapshot = json.loads(next((data / "dora-snapshots").glob("*.json")).read_text(encoding="utf-8"))
        self.assertEqual(list(snapshot["projects"]), [str(self.project)])
        self.assertEqual(oct(os.stat(data / "dora.json").st_mode & 0o777), "0o600", "private to the person")

        # The next run remembers the answers.
        again = json.loads(self.step("dora-projects"))["projects"][0]
        self.assertEqual(again["saved"]["release"], "merge")
        self.assertTrue(again["savedText"].startswith("A release is one of the merges"))
        self.step("dora-setup", "shop", answer="release: none")
        result = json.loads(self.step("dora-report", "shop", "--no-open"))
        self.assertEqual(result["projects"], [{"name": "shop", "skipped": "you said this project is not deployed"}])

    def test_the_main_run_no_longer_reads_delivery(self):
        self.step("accept")
        self.step("collect", "--no-insights")
        run = json.loads((self.root / "data" / "work" / "run.json").read_text(encoding="utf-8"))
        self.assertNotIn("delivery", run)


if __name__ == "__main__":
    unittest.main()
