"""Delivery metrics from git history: a fake git for the rules, and one real repository end to end."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import statistics
import unittest

from helpers import DAY

from usage_coach.delivery import (DELIVERY_DAYS, NO_BRANCHES, NO_HISTORY, NO_MAIN, NO_MERGE, NOT_A_REPO, Release,
                                  delivery_metrics, duration, failures, is_fix, read_delivery)

UNTIL = 1796115600000  # 1 December 2026, in milliseconds
NOW = UNTIL // 1000
HOUR = 60 * 60
DAY_S = 24 * HOUR
SEP = "\x1f"


def line(sha, parents, committed, authored, subject):
    return SEP.join([sha, " ".join(parents), str(committed), str(authored), subject])


class FakeGit:
    """Answers the few git commands delivery.py runs, for any number of made-up repositories."""

    def __init__(self):
        self.repos = {}
        self.calls = []

    def add(self, path, refs=("refs/remotes/origin/main",), head=None, log=(), ranges=None, fail=()):
        self.repos[path] = {"refs": refs, "head": head, "log": list(log), "ranges": ranges or {}, "fail": set(fail)}

    def __call__(self, command, limit):
        self.calls.append(list(command))
        assert command[:2] == ["git", "-C"] and limit == 20
        repo = self.repos.get(command[2])
        args = command[3:]
        if repo is None:
            return False, ""
        if args[0] in repo["fail"]:
            return False, ""
        if args[:2] == ["rev-parse", "--git-dir"]:
            return True, ".git\n"
        if args[0] == "for-each-ref":
            return True, "".join(ref + "\n" for ref in repo["refs"])
        if args[0] == "symbolic-ref":
            return (True, repo["head"] + "\n") if repo["head"] else (False, "")
        if args[0] == "log" and "--first-parent" in args:
            return True, "".join(entry + "\n" for entry in reversed(repo["log"]))  # newest first, like git
        if args[0] == "log":
            if "merge" in repo["fail"]:
                return False, ""
            key = tuple(arg for arg in args[2:] if arg != "--")
            return True, "".join(f"{when}\n" for when in repo["ranges"].get(key, ()))
        raise AssertionError(f"unexpected git call {command}")


def sha(number):
    return f"{number:040x}"


class BranchChoice(unittest.TestCase):
    def branch(self, refs, head=None):
        git = FakeGit()
        git.add("/w/app", refs=refs, head=head)
        result = read_delivery(["/w/app"], UNTIL, git)
        return result["repos"][0]["branch"] if result["repos"] else result["skipped"][0]["why"]

    def test_origin_head_wins_then_the_usual_order(self):
        every = ("refs/heads/master", "refs/heads/main", "refs/remotes/origin/master", "refs/remotes/origin/main",
                 "refs/remotes/origin/develop")
        self.assertEqual(self.branch(every, head="refs/remotes/origin/develop"), "origin/develop")
        self.assertEqual(self.branch(every), "origin/main")
        self.assertEqual(self.branch(every[:3]), "origin/master")
        self.assertEqual(self.branch(every[:2]), "main")
        self.assertEqual(self.branch(every[:1]), "master")

    def test_an_origin_head_pointing_nowhere_is_ignored(self):
        self.assertEqual(self.branch(("refs/heads/main",), head="refs/remotes/origin/gone"), "main")

    def test_no_main_branch_skips_the_repository(self):
        self.assertEqual(self.branch(("refs/heads/feature",)), NO_MAIN)


class Releases(unittest.TestCase):
    def read(self, log, ranges=None, fail=()):
        git = FakeGit()
        git.add("/w/app", log=log, ranges=ranges, fail=fail)
        return read_delivery(["/w/app"], UNTIL, git), git

    def test_malformed_and_out_of_period_lines_are_skipped(self):
        log = ["garbage", line(sha(1), [], NOW - DAY_S, NOW - DAY_S, "ok"),
               SEP.join([sha(2), "", "soon", "1", "bad time"]), SEP.join([sha(3), "", "1", "1"]),
               line("not-a-sha", [], NOW - DAY_S, NOW - DAY_S, "bad sha"),
               line(sha(4), [], NOW - 91 * DAY_S, NOW - 91 * DAY_S, "too old"),
               line(sha(5), [], NOW + DAY_S, NOW + DAY_S, "after the period")]
        result, _ = self.read(log)
        self.assertEqual(result["repos"][0]["releases"], 1)

    def test_lead_time_leaves_out_commits_that_hide_when_work_began(self):
        log = [line(sha(3), [sha(9)], NOW - 12 * DAY_S, NOW - 12 * DAY_S - 30, "written and committed at once"),
               line(sha(1), [sha(3)], NOW - 10 * DAY_S, NOW - 10 * DAY_S - 3 * HOUR, "squashed or rebased: written 3 hours before"),
               line(sha(2), [sha(1), sha(7)], NOW - 5 * DAY_S, NOW - 5 * DAY_S, "Merge pull request #4")]
        ranges = {(sha(7), "^" + sha(1)): [NOW - 6 * DAY_S, NOW - 8 * DAY_S, NOW - 7 * DAY_S]}
        result, git = self.read(log, ranges)
        repo = result["repos"][0]
        self.assertEqual(repo["leadHours"], [3.0, 72.0], "a commit written and committed at once doesn't show when its work began")
        self.assertEqual(repo["releases"], 3, "but it is still a release")
        self.assertAlmostEqual(repo["perWeek"], round(3 / (90 / 7), 2))
        self.assertIn(["git", "-C", "/w/app", "log", "--format=%at", sha(7), "^" + sha(1), "--"], git.calls)

    def test_an_empty_merge_range_uses_the_merge_itself_and_times_never_go_negative(self):
        log = [line(sha(1), [sha(8), sha(9)], NOW - DAY_S, NOW - DAY_S - 2 * HOUR, "merge"),
               line(sha(2), [sha(1), sha(7)], NOW - HOUR, NOW, "merge authored after it was committed")]
        result, _ = self.read(log)
        self.assertEqual(result["repos"][0]["leadHours"], [2.0, 0.0])

    def test_a_failed_merge_lookup_skips_the_repository(self):
        log = [line(sha(1), [sha(8), sha(9)], NOW - DAY_S, NOW - DAY_S, "merge")]
        result, _ = self.read(log, fail=("merge",))
        self.assertEqual(result["repos"], [])
        self.assertEqual(result["skipped"], [{"name": "app", "why": NO_MERGE}])

    def test_a_repository_without_releases_is_still_listed(self):
        result, _ = self.read([])
        self.assertEqual(result["repos"], [{"name": "app", "branch": "origin/main", "releases": 0, "perWeek": 0.0,
                                            "leadHours": [], "failed": 0, "restoreHours": []}])

    def test_no_subjects_or_people_leave_the_module(self):
        log = [line(sha(1), [], NOW - DAY_S, NOW - DAY_S, "Secret project codename")]
        result, _ = self.read(log)
        self.assertNotIn("codename", json.dumps(result))


class FixDetection(unittest.TestCase):
    def test_what_counts_as_a_fix(self):
        for subject in ('Revert "Add login"', "revert: bad deploy", "HOTFIX: broken checkout", "Apply hotfix",
                        "Hotfixes for search", "Merge branch 'hotfix/login'"):
            with self.subTest(subject):
                self.assertTrue(is_fix(subject))
        for subject in ("fix the login button", "Fix typo", "photofix tool", "hotfixing", "Add revert button"):
            with self.subTest(subject):
                self.assertFalse(is_fix(subject))


def release(day, fix=False):
    return Release((), NOW - 90 * DAY_S + int(day * DAY_S), 0, fix)


class Failures(unittest.TestCase):
    def test_a_fix_belongs_to_the_latest_good_release_within_7_days(self):
        failed, restores = failures([release(0), release(1), release(3, fix=True)])
        self.assertEqual((failed, restores), (1, [2 * DAY_S]))

    def test_a_fix_more_than_7_days_later_counts_nothing(self):
        self.assertEqual(failures([release(0), release(7.5, fix=True)]), (0, []))
        self.assertEqual(failures([release(0), release(7, fix=True)]), (1, [7 * DAY_S]))

    def test_several_fixes_count_one_failure_and_the_first_restore(self):
        failed, restores = failures([release(0), release(1, fix=True), release(2, fix=True)])
        self.assertEqual((failed, restores), (1, [DAY_S]))

    def test_a_fix_with_no_earlier_good_release_counts_nothing(self):
        self.assertEqual(failures([release(0, fix=True), release(1)]), (0, []))

    def test_failures_through_read_delivery(self):
        git = FakeGit()
        git.add("/w/app", log=[line(sha(1), [], NOW - 10 * DAY_S, NOW - 10 * DAY_S, "Ship it"),
                               line(sha(2), [], NOW - 10 * DAY_S + 6 * HOUR, NOW - 10 * DAY_S, "Revert \"Ship it\"")])
        repo = read_delivery(["/w/app"], UNTIL, git)["repos"][0]
        self.assertEqual((repo["releases"], repo["failed"], repo["restoreHours"]), (2, 1, [6.0]))


class Robustness(unittest.TestCase):
    def test_failing_git_calls_skip_with_a_note_and_never_raise(self):
        git = FakeGit()
        git.add("/w/a", fail=("for-each-ref",))
        git.add("/w/b", fail=("log",))
        git.add("/w/c")
        result = read_delivery(["/w/a", "/w/b", "/w/c", "/w/not-git", "/w/c/", "/w/a", "", None], UNTIL, git)
        self.assertEqual([repo["name"] for repo in result["repos"]], ["c"])
        self.assertEqual(result["skipped"], [{"name": "a", "why": NO_BRANCHES}, {"name": "b", "why": NO_HISTORY},
                                             {"name": "not-git", "why": NOT_A_REPO}])
        self.assertEqual(result["days"], DELIVERY_DAYS)
        json.dumps(result)

    def test_a_runner_that_raises_nothing_and_returns_nothing(self):
        result = read_delivery(["/w/app"], UNTIL, lambda command, limit: (False, ""))
        self.assertEqual(result["skipped"], [{"name": "app", "why": NOT_A_REPO}])


def repo(releases=0, lead=(), failed=0, restore=()):
    return {"name": "x", "branch": "origin/main", "releases": releases, "perWeek": round(releases / (90 / 7), 2),
            "leadHours": list(lead), "failed": failed, "restoreHours": list(restore)}


class Metrics(unittest.TestCase):
    def test_only_direct_commits_give_no_lead_time(self):
        metrics = delivery_metrics({"days": 90, "repos": [repo(12), repo(3)], "skipped": []})
        self.assertEqual(metrics["leadTime"], (0, None, "No change in the last 90 days shows when its work began: "
                                                        "each was written and committed straight on main at once."))
        self.assertEqual(metrics["deployFrequency"][:2], (15, statistics.median([0.93, 0.23])), "they are still releases")

    def test_medians_across_repositories(self):
        data = {"days": 90, "repos": [repo(9, [1, 2, 3], 1, [5]), repo(45, [10, 20], 2, [100, 200]), repo(18),
                                      repo(0)], "skipped": []}
        metrics = delivery_metrics(data)
        self.assertEqual(metrics["deployFrequency"][:2], (72, 1.4))
        self.assertEqual(metrics["leadTime"][:2], (5, 3))
        self.assertEqual(metrics["changeFailure"][:2], (72, 3 * 100 / 72))
        self.assertEqual(metrics["timeToRestore"][:2], (3, 100))
        self.assertEqual(metrics["deployFrequency"][2], "Across 3 repositories, the middle one released 1.4 times a "
                                                        "week (merges or commits to main in the last 90 days).")
        self.assertEqual(metrics["leadTime"][2], "The typical change reached main 3 hours after its first commit "
                                                 "(the middle of 5 changes in the last 90 days).")
        self.assertEqual(metrics["changeFailure"][2], "3 of 72 releases were followed within 7 days by a revert or a "
                                                      "hotfix.")
        self.assertEqual(metrics["timeToRestore"][2], "After a failed release, the fix typically landed 4.2 days later "
                                                      "(the middle of 3 fixes in the last 90 days).")

    def test_one_repository_and_no_failures(self):
        metrics = delivery_metrics({"days": 90, "repos": [repo(1, [0.25])], "skipped": []})
        self.assertTrue(metrics["deployFrequency"][2].startswith("In your one repository, it released 0.1 times"))
        self.assertIn("15 minutes", metrics["leadTime"][2])
        self.assertEqual(metrics["changeFailure"][:2], (1, 0.0))
        self.assertIn("0 of 1 release was followed", metrics["changeFailure"][2])
        self.assertEqual(metrics["timeToRestore"][:2], (0, None))
        self.assertIn("nothing to restore", metrics["timeToRestore"][2])

    def test_repositories_that_released_nothing_release_none_a_week(self):
        metrics = delivery_metrics({"days": 90, "repos": [repo(0), repo(0)], "skipped": []})
        self.assertEqual(metrics["deployFrequency"][:2], (2, 0.0), "a real answer, so the level is Basic, not 'not enough data'")
        self.assertIn("No merges or commits reached main", metrics["deployFrequency"][2])
        for name in ("leadTime", "changeFailure", "timeToRestore"):
            self.assertEqual(metrics[name][:2], (0, None))

    def test_nothing_to_measure(self):
        for data in ({"days": 90, "repos": [], "skipped": []}, {}):
            with self.subTest(data):
                metrics = delivery_metrics(data)
                self.assertEqual(set(metrics), {"deployFrequency", "leadTime", "changeFailure", "timeToRestore"})
                for instances, value, why in metrics.values():
                    self.assertEqual((instances, value), (0, None))
                    self.assertTrue(why.endswith("."))

    def test_durations_read_naturally(self):
        self.assertEqual([duration(hours) for hours in (0.01, 1, 2.46, 12.4, 48, 60, 24 * 12.4)],
                         ["1 minute", "1 hour", "2.5 hours", "12 hours", "48 hours", "2.5 days", "12 days"])


@unittest.skipUnless(shutil.which("git"), "git is not installed")
class RealGit(unittest.TestCase):
    def git(self, *args, when=None):
        env = {**os.environ, "GIT_CONFIG_NOSYSTEM": "1", "HOME": self.folder}
        if when is not None:
            stamp = f"@{when} +0000"
            env.update(GIT_AUTHOR_DATE=stamp, GIT_COMMITTER_DATE=stamp)
        subprocess.run(["git", "-C", self.repo, "-c", "user.name=Test", "-c", "user.email=test@example.com",
                        "-c", "commit.gpgsign=false", *args], check=True, env=env, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)

    def test_end_to_end(self):
        with tempfile.TemporaryDirectory(prefix="usage-coach-git-") as folder:
            self.folder = folder
            self.repo = os.path.join(folder, "shop")
            os.mkdir(self.repo)
            self.git("init", "-q", "-b", "main")
            start = NOW - 30 * DAY_S
            self.git("commit", "-q", "--allow-empty", "-m", "Add cart", when=start - 2 * HOUR)  # authored = committed
            self.git("checkout", "-q", "-b", "feature")
            self.git("commit", "-q", "--allow-empty", "-m", "Start checkout", when=start)
            self.git("commit", "-q", "--allow-empty", "-m", "Finish checkout", when=start + DAY_S)
            self.git("checkout", "-q", "main")
            self.git("merge", "-q", "--no-ff", "feature", "-m", "Merge branch 'feature'", when=start + 2 * DAY_S)
            self.git("commit", "-q", "--allow-empty", "-m", 'Revert "Finish checkout"', when=start + 4 * DAY_S)
            self.git("commit", "-q", "--allow-empty", "-m", "Old work", when=NOW - 100 * DAY_S)  # outside the period, and out of order

            result = read_delivery([self.repo, os.path.join(folder, "missing")], UNTIL)
            json.dumps(result)
            self.assertEqual(result["skipped"], [{"name": "missing", "why": NOT_A_REPO}])
            repo = result["repos"][0]
            self.assertEqual((repo["name"], repo["branch"], repo["releases"]), ("shop", "main", 3))
            self.assertEqual(repo["leadHours"], [48.0], "only the merge")
            self.assertEqual((repo["failed"], repo["restoreHours"]), (1, [48.0]))
            self.assertNotIn("checkout", json.dumps(result))


if __name__ == "__main__":
    unittest.main()
