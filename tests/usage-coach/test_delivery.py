"""Delivery (DORA) for one project: the rules on made-up releases, real git repositories for each release source, and a
fake gh for GitHub. All repositories, tags and issues here are made up."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest

import helpers  # noqa: F401  (puts the plugin on the path)

from usage_coach import github
from usage_coach.delivery import (DAY_SECONDS, NO_BRANCH, NO_EMAIL, NOT_A_REPO, ClaudeWork, Failure, Release, change_failures,
                                  failure_side, failures, fix_rule, incident_failures, restore_side,
                                  is_fix, measure_project, merged_branch, project_metrics, releases_phrase)
from usage_coach.insights import run

UNTIL = 1796115600000  # 1 December 2026, in milliseconds
NOW = UNTIL // 1000
HOUR = 60 * 60
DAY_S = DAY_SECONDS


def release(day, fix=None, fix_only=True, **fields):
    """A release `day` days into the period; `fix` is how many hours before it the fix was committed, if it shipped one.
    A release that ships a fix ships only fixes unless `fix_only` is False."""
    at = NOW - 90 * DAY_S + int(day * DAY_S)
    return Release(at, at - int(fix * HOUR) if fix is not None else None, fix_only=fix is not None and fix_only, **fields)


class FixDetection(unittest.TestCase):
    def test_what_counts_as_a_revert_or_hotfix(self):
        for subject in ('Revert "Add login"', "revert: bad deploy", "HOTFIX: broken checkout", "Apply hotfix", "Hotfixes for search",
                        "Merge branch 'hotfix/login'", "Merge pull request #46 from acme/revert-45-login"):
            with self.subTest(subject):
                self.assertTrue(is_fix(subject))
        for subject in ("fix the login button", "Fix typo", "photofix tool", "hotfixing", "Add revert button",
                        "Merge pull request #7 from acme/feature-revert-button"):
            with self.subTest(subject):
                self.assertFalse(is_fix(subject))

    def test_the_branch_a_merge_brought_in(self):
        self.assertEqual(merged_branch("Merge pull request #12 from acme/hotfix/pay"), "hotfix/pay")
        self.assertEqual(merged_branch("Merge branch 'hotfix/pay' into main"), "hotfix/pay")
        self.assertEqual(merged_branch("Merge remote-tracking branch 'origin/hotfix/pay'"), "hotfix/pay")
        self.assertIsNone(merged_branch("Add hotfix/pay notes"))

    def test_each_failure_answer_has_its_own_rule(self):
        branch = fix_rule({"failure": "hotfixBranch", "hotfixPrefix": "urgent/"})
        self.assertTrue(branch("Merge pull request #3 from acme/urgent/checkout"))
        self.assertFalse(branch('Revert "Add login"'), "only the chosen rule counts")
        words = fix_rule({"failure": "keywords", "keywords": ["rollback", "broken build"]})
        self.assertTrue(words("Rollback the pricing change"))
        self.assertTrue(words("Fix BROKEN BUILD on main"))
        self.assertFalse(words("rollbacks page"), "whole words only")
        self.assertFalse(fix_rule({"failure": "incidentLabel"})('Revert "x"'), "incidents come from GitHub, not commits")
        self.assertTrue(fix_rule({})('Revert "x"'), "a revert or hotfix is the default")


class Failures(unittest.TestCase):
    def test_a_fix_belongs_to_the_latest_good_release_within_7_days(self):
        self.assertEqual(failures([release(0), release(1), release(3, fix=0)]), (1, [2 * DAY_S]))

    def test_a_fix_more_than_7_days_later_counts_nothing(self):
        self.assertEqual(failures([release(0), release(7.5, fix=0)]), (0, []))
        self.assertEqual(failures([release(0), release(7, fix=0)]), (1, [7 * DAY_S]))

    def test_several_fixes_count_one_failure_and_the_first_restore(self):
        self.assertEqual(failures([release(0), release(1, fix=0), release(2, fix=0)]), (1, [DAY_S]))

    def test_a_fix_with_no_earlier_good_release_counts_nothing(self):
        self.assertEqual(failures([release(0, fix=0), release(1)]), (0, []))

    def test_restored_when_the_fix_shipped_not_when_it_was_committed(self):
        releases = [release(0), release(2, fix=30)]  # the fix was committed 30 hours before the release that shipped it
        self.assertEqual(failures(releases), (1, [2 * DAY_S]), "a committed fix restores nothing until it reaches the environment")
        self.assertEqual(failures([release(1), release(1, fix=48)]), (1, [0]), "never negative")


class ChangeFailures(unittest.TestCase):
    """Change failure rate v2: the release that shipped the broken change is the one blamed."""

    def test_a_revert_blames_the_release_that_shipped_its_commit(self):
        releases = [release(0, shas=frozenset({"a" * 40})), release(1, shas=frozenset({"b" * 40})),
                    release(2, shas=frozenset({"c" * 40}), reverts=(("a" * 40, "c" * 40),))]
        found = change_failures(releases)
        self.assertEqual(list(found), [0], "the release that first shipped the reverted commit, not the one just before")
        self.assertEqual(found[0], Failure(2 * DAY_S, "revert", "a" * 40, "revert", 2, ("c" * 40,)),
                         "restored when the release that shipped the revert went out")

    def test_an_abbreviated_name_is_found_once(self):
        releases = [release(0, shas=frozenset({"abc1234" + "0" * 33})), release(1, reverts=(("abc1234", "r" * 40),))]
        self.assertEqual(list(change_failures(releases)), [0])
        ambiguous = [release(0, shas=frozenset({"abc1234" + "0" * 33, "abc1234" + "1" * 33})), release(1, reverts=(("abc1234", "r" * 40),))]
        self.assertEqual(change_failures(ambiguous), {}, "two commits fit: nothing is guessed")

    def test_a_revert_shipped_with_its_commit_blames_nothing(self):
        releases = [release(0), release(1, shas=frozenset({"a" * 40, "r" * 40}), reverts=(("a" * 40, "r" * 40),), fix=1)]
        self.assertEqual(change_failures(releases), {}, "nothing broken went out, and the linked revert isn't judged by the rule")

    def test_a_revert_of_older_work_or_too_late_blames_nothing(self):
        before_the_period = [release(0), release(1, reverts=(("f" * 40, "r" * 40),), fix=1)]
        self.assertEqual(change_failures(before_the_period), {}, "the named commit shipped before the period")
        late = [release(0, shas=frozenset({"a" * 40})), release(8, reverts=(("a" * 40, "r" * 40),))]
        self.assertEqual(change_failures(late), {}, "7 days, as for every signal")

    def test_a_release_that_also_ships_a_fix_can_fail(self):
        releases = [release(0), release(1, fix=1, fix_only=False), release(2, fix=1)]
        self.assertEqual(list(change_failures(releases)), [0, 1], "v1 skipped release 1 because it carried a fix")
        self.assertEqual(change_failures(releases)[1].signal, "rule")

    def test_a_rollback_blames_the_release_it_undid(self):
        at = release(3).at
        found = change_failures([release(0), release(2, rolled_back_at=at)])
        self.assertEqual(found, {1: Failure(DAY_S, "rollback", restored_by="rollback")}, "restored by the rollback deploy")
        self.assertEqual(change_failures([release(0, rolled_back_at=release(9).at)]), {}, "more than 7 days later")

    def test_each_release_counts_once_by_the_strongest_signal(self):
        broken = release(0, shas=frozenset({"a" * 40}), broken=True, recovered_at=release(0).at + HOUR, rolled_back_at=release(1).at)
        releases = [broken, release(1, reverts=(("a" * 40, "r" * 40),), fix=1)]
        self.assertEqual(change_failures(releases), {0: Failure(HOUR, "deploy", restored_by="deploy")})
        self.assertEqual(failures(releases), (1, [HOUR]))

    def test_the_earliest_restore_among_the_signals_wins(self):
        broken = release(0, shas=frozenset({"a" * 40}), broken=True, recovered_at=release(3).at, rolled_back_at=release(2).at)
        releases = [broken, release(1, reverts=(("a" * 40, "r" * 40),))]
        self.assertEqual(change_failures(releases), {0: Failure(DAY_S, "deploy", None, "revert", 1, ("r" * 40,))},
                         "named by the strongest signal, restored by the revert that shipped first")
        still_broken = release(0, shas=frozenset({"a" * 40}), broken=True)
        self.assertEqual(change_failures([still_broken, release(2, reverts=(("a" * 40, "r" * 40),))])[0].restore, 2 * DAY_S,
                         "a deploy with no good one after it is restored by a later signal")

    def test_a_failure_with_no_restore_yet_stays_open(self):
        self.assertEqual(change_failures([release(0, broken=True)]), {0: Failure(None, "deploy")})
        self.assertEqual(failures([release(0, broken=True)]), (1, []))

    def test_linked_reverts_count_with_incidents_too(self):
        releases = [release(0, shas=frozenset({"a" * 40})), release(1, reverts=(("a" * 40, "r" * 40),))]
        self.assertEqual(change_failures(releases, incidents=[])[0].signal, "revert")


class RestoreSides(unittest.TestCase):
    """Time to restore splits by who made the fix that brought service back, not by who broke it."""

    def test_the_revert_decides(self):
        fixer = release(1, yours=(("r", True), ("x", False)))
        releases = [release(0), fixer]
        self.assertEqual(restore_side(releases, Failure(HOUR, "revert", "a", "revert", 1, ("r",))), "withClaude")
        self.assertEqual(restore_side(releases, Failure(HOUR, "revert", "a", "revert", 1, ("x",))), "withoutClaude")
        self.assertIsNone(restore_side(releases, Failure(HOUR, "revert", "a", "revert", 1, ("t",))), "a teammate's revert")

    def test_a_fix_found_only_by_a_merge_is_judged_by_its_release(self):
        releases = [release(0), release(1, yours=(("a", True), ("b", True)))]
        self.assertEqual(restore_side(releases, Failure(HOUR, "rule", None, "rule", 1, ())), "withClaude")
        mixed = [release(0), release(1, yours=(("a", True), ("b", False)))]
        self.assertIsNone(restore_side(mixed, Failure(HOUR, "rule", None, "rule", 1, ())), "both kinds")

    def test_no_fix_commit_or_not_restored(self):
        self.assertEqual(restore_side([release(0)], Failure(HOUR, "rollback", restored_by="rollback")), "noFix")
        self.assertEqual(restore_side([release(0)], Failure(HOUR, "incident", restored_by="incident")), "noFix")
        self.assertIsNone(restore_side([release(0)], Failure(None, "deploy")))


class FailureSides(unittest.TestCase):
    def test_all_with_claude_all_without_or_left_out(self):
        self.assertEqual(failure_side(release(0, yours=(("a", True), ("b", True))), None), "withClaude")
        self.assertEqual(failure_side(release(0, yours=(("a", False),)), None), "withoutClaude")
        self.assertIsNone(failure_side(release(0, yours=(("a", True), ("b", False))), None), "mixed")
        self.assertIsNone(failure_side(release(0), None), "none of yours")

    def test_a_named_commit_decides(self):
        mixed = release(0, yours=(("a", True), ("b", False)))
        self.assertEqual(failure_side(mixed, Failure(1, "revert", "a")), "withClaude")
        self.assertEqual(failure_side(mixed, Failure(1, "revert", "b")), "withoutClaude")
        self.assertIsNone(failure_side(mixed, Failure(1, "revert", "c")), "a teammate's commit is the team's only")
        self.assertIsNone(failure_side(mixed, Failure(1, "rollback")), "a rollback names a release, not a commit")


class Incidents(unittest.TestCase):
    def test_an_incident_fails_the_release_before_it_once(self):
        releases = [release(0), release(5), release(6)]
        opened = releases[1].at + 2 * HOUR
        incidents = [(opened, opened + 3 * HOUR), (opened + HOUR, None)]
        self.assertEqual(incident_failures(releases, incidents), (1, [5 * HOUR]), "restored when the issue closed")

    def test_incidents_too_late_or_before_any_release_count_nothing(self):
        releases = [release(10)]
        self.assertEqual(incident_failures(releases, [(releases[0].at - HOUR, None), (releases[0].at + 8 * DAY_S, None)]), (0, []))

    def test_an_open_incident_is_a_failure_with_no_restore_yet(self):
        releases = [release(0)]
        self.assertEqual(incident_failures(releases, [(releases[0].at + HOUR, None)]), (1, []))


def reading(releases=0, lead=(), failed=0, restore=(), used=None):
    return {"name": "x", "used": used or {"release": "merge", "branch": "main", "failure": "revert"},
            "githubNote": None, "releases": releases, "perWeek": round(releases / (90 / 7), 2), "leadHours": list(lead),
            "failed": failed, "restoreHours": list(restore)}


class Metrics(unittest.TestCase):
    def test_the_four_numbers_and_why(self):
        metrics = project_metrics(reading(45, [10, 20, 30], 3, [2, 100, 4]))
        self.assertEqual(metrics["deployFrequency"][:2], (45, 3.5))
        self.assertEqual(metrics["leadTime"][:2], (3, 20))
        self.assertEqual(metrics["changeFailure"][:2], (45, 3 * 100 / 45))
        self.assertEqual(metrics["timeToRestore"][:2], (3, 4))
        self.assertEqual(metrics["deployFrequency"][2], "45 releases (merges and pushes to main) in the last 90 days: 3.5 times a week.")
        self.assertEqual(metrics["leadTime"][2], "Your changes typically reached production 20 hours after they were written (the middle of 3 commits, "
                                                 "the last 90 days).")
        self.assertIn("(the middle of 3 commits in 2 releases, the last 90 days)", project_metrics({**reading(45, lead=(10, 20, 30)), "leadReleases": 2})["leadTime"][2])
        self.assertEqual(metrics["changeFailure"][2], "3 of 45 releases (6.7%) caused a failure in the last 90 days.")
        self.assertEqual(metrics["timeToRestore"][2], "After a failed release, service was typically back in 4 hours (the middle of 3 restores in the last 90 days).")

    def test_the_rules_are_named_in_the_words(self):
        used = {"release": "tag", "tagPattern": "v*", "failure": "incidentLabel", "incidentLabel": "sev1"}
        metrics = project_metrics(reading(4, [5], 1, [], used))
        self.assertIn("tags matching v*", metrics["deployFrequency"][2])
        self.assertEqual(metrics["changeFailure"][2], "1 of 4 releases caused a failure. Not enough releases yet for a rate (needs 5).")
        self.assertIn('a GitHub issue labelled "sev1"', project_metrics(reading(6, [5], 0, [], used))["changeFailure"][2])
        self.assertEqual(metrics["timeToRestore"][2], "1 release failed, and none is restored yet.")

    def test_nothing_released_is_a_real_answer(self):
        metrics = project_metrics(reading(0))
        self.assertEqual(metrics["deployFrequency"][:2], (1, 0.0), "the level is Basic, not 'not enough data'")
        for name in ("leadTime", "changeFailure", "timeToRestore"):
            self.assertEqual(metrics[name][:2], (0, None))

    def test_no_failures_and_no_lead_time(self):
        metrics = project_metrics(reading(3))
        self.assertEqual(metrics["leadTime"][:2], (0, None))
        self.assertIn("straight on the branch", metrics["leadTime"][2])
        self.assertEqual(metrics["changeFailure"][:2], (3, 0.0))
        self.assertIn("nothing to restore", metrics["timeToRestore"][2])

    def test_too_few_releases_for_a_rate(self):
        value, why = project_metrics(reading(4, failed=1))["changeFailure"][1:]
        self.assertEqual(why, "1 of 4 releases caused a failure. Not enough releases yet for a rate (needs 5).")

    def test_signals_are_named(self):
        metrics = project_metrics({**reading(10, failed=3), "failedBy": {"deploy": 1, "revert": 2}})
        self.assertEqual(metrics["changeFailure"][2], "3 of 10 releases (30%) caused a failure in the last 90 days. "
                                                      "Found by: 1 deploy that broke after it went out, 2 reverts.")

    def test_a_rule_that_matched_nothing_has_no_rate(self):
        quiet = {**reading(10), "ruleMatched": False, "fixesNamed": 21}
        value, why = project_metrics(quiet)["changeFailure"][1:]
        self.assertIsNone(value, "0% would only say the rule doesn't fit")
        self.assertEqual(why, "Your rule (a revert or a hotfix) found no failures. Nothing in the last 90 days matched it, so it may "
                              "not fit how this project marks fixes. 21 commits start with fix:. If some of them fixed a problem in "
                              "a release, add keywords: fix: in setup.")
        self.assertNotIn("fix:.", project_metrics({**quiet, "fixesNamed": 2})["changeFailure"][2], "too few for the hint")
        keywords = {"release": "merge", "branch": "main", "failure": "keywords", "keywords": ["fix:"]}
        self.assertNotIn("add keywords", project_metrics({**quiet, "used": keywords})["changeFailure"][2], "already counted")
        self.assertEqual(project_metrics({**reading(10), "ruleMatched": True})["changeFailure"][1:],
                         (0.0, "No release caused a failure your rule (a revert or a hotfix) could see in the last 90 days."))

    def test_phrases_for_every_release_answer(self):
        self.assertEqual(releases_phrase({"release": "branch", "branch": "production"}), "pushes to the production branch")
        self.assertEqual(releases_phrase({"release": "githubRelease"}), "GitHub releases")
        self.assertEqual(releases_phrase({"release": "githubDeployment", "environment": "prod"}), "successful GitHub deployments to prod")

    def test_times_read_as_the_now_column_does(self):
        metrics = project_metrics(reading(9, [48.4, 48.4, 48.4], 3, [0.5, 0.5, 0.5]))
        self.assertIn(" 48 hours after", metrics["leadTime"][2], "the same as 'Now', never '2 days'")
        self.assertIn(" back in 0.5 hours ", metrics["timeToRestore"][2])


class TimeToRestore(unittest.TestCase):
    """D4 v2: the middle time needs 3 restores, failures still broken are told apart, and the rule's silence is said."""

    def test_under_3_restores_each_time_is_told_with_no_middle(self):
        count, value, why = project_metrics(reading(9, failed=2, restore=[30, 2]))["timeToRestore"]
        self.assertEqual((count, value), (2, None))
        self.assertEqual(why, "Restored in 2 hours and 30 hours. Not enough failures yet for a typical time (needs 3).")
        self.assertEqual(project_metrics(reading(9, failed=1, restore=[1]))["timeToRestore"][2],
                         "Restored in 1 hour. Not enough failures yet for a typical time (needs 3).")

    def test_how_service_came_back_is_named(self):
        why = project_metrics({**reading(9, failed=4, restore=[1, 2, 3, 4]),
                               "restoredBy": {"rollback": 1, "revert": 2, "incident": 1}})["timeToRestore"][2]
        self.assertTrue(why.endswith(" Restored by: 1 rollback, 2 reverts shipped, 1 incident closed."), why)

    def test_failures_still_broken_are_told_apart(self):
        dec_14 = 1797206400  # 14 Dec 2026, 00:00 UTC
        one = project_metrics({**reading(9, failed=4, restore=[1, 2, 3]), "openHours": [120.0], "openSince": [dec_14]})
        count, value, why = one["timeToRestore"]
        self.assertEqual((count, value), (3, 2), "the open failure is not in the middle time")
        self.assertIn(" 1 failure is still not restored after 5 days (release of 14 Dec).", why)
        self.assertTrue(why.endswith("That is longer than your typical restore, so the middle time looks better than it is."))
        two = project_metrics({**reading(9, failed=2), "openHours": [5.0, 30.0], "openSince": [dec_14, dec_14 + 3600]})
        self.assertEqual(two["timeToRestore"][2], "2 releases failed, and none is restored yet. 2 failures are still not restored, "
                                                  "the oldest after 30 hours (release of 14 Dec).")
        short = project_metrics({**reading(9, failed=4, restore=[10, 20, 30]), "openHours": [2.0], "openSince": [dec_14]})
        self.assertNotIn("looks better", short["timeToRestore"][2], "open for less than the middle time")

    def test_a_rule_that_matched_nothing_has_no_restore(self):
        value, why = project_metrics({**reading(10), "ruleMatched": False})["timeToRestore"][1:]
        self.assertIsNone(value)
        self.assertEqual(why, "Your rule (a revert or a hotfix) found no failures in the last 90 days, so there is no restore "
                              "time to show.")


class Remotes(unittest.TestCase):
    def test_github_remotes_in_every_form(self):
        for url in ("https://github.com/acme/shop.git", "https://token@github.com/acme/shop", "git@github.com:acme/shop.git",
                    "ssh://git@github.com:22/acme/shop.git", "https://github.com/acme/shop/"):
            with self.subTest(url):
                self.assertEqual(github.parse_remote(url), github.Target("github.com", "acme", "shop"))
        self.assertEqual(github.parse_remote("git@github.example.com:team/app.git"), github.Target("github.example.com", "team", "app"))
        for url in ("https://gitlab.com/acme/shop.git", "/srv/git/shop.git", "https://github.com/acme/sh op", "https://github.com/-x;rm/shop"):
            with self.subTest(url):
                self.assertIsNone(github.parse_remote(url))

    def test_github_errors_say_what_went_wrong(self):
        target = github.Target("github.com", "acme", "shop")
        for answer, expected in (('{"message":"Not Found","status":"404"}', "GitHub has no acme/shop that your gh account can see"),
                                 ('{"message":"Bad credentials","status":"401"}', "your gh account has no access to acme/shop, or hit GitHub's rate limit"),
                                 ("", f"{github.FAILED} for acme/shop")):
            with self.subTest(answer):
                hub = github.GitHub(lambda command, limit: (False, answer))
                self.assertIsNone(hub.releases(target))
                self.assertEqual(hub.last_problem, expected)
        hub = github.GitHub(lambda command, limit: (True, "not json\n"))
        self.assertIsNone(hub.incidents(target, "incident", 0, NOW))
        self.assertEqual(hub.last_problem, f"{github.FAILED} for acme/shop", "an answer gh got but can't be read")

    def test_times_from_github(self):
        self.assertEqual(github.seconds("2026-12-01T00:00:00Z"), NOW - 9 * HOUR)
        self.assertIsNone(github.seconds("yesterday"))
        self.assertIsNone(github.seconds(None))


GIT = shutil.which("git")


@unittest.skipUnless(GIT, "git is not installed")
class RealGit(unittest.TestCase):
    """Real repositories with commits at chosen times."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="usage-coach-dora-")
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

    def commit(self, message, when, authored=None, email="test@example.com", file=None):
        if file:
            with open(os.path.join(self.repo, file), "a", encoding="utf-8") as handle:
                handle.write(message + "\n")
            self.git("add", file)
        self.git("commit", "-q", "--allow-empty", "-m", message, when=when, authored=authored, email=email)
        return self.git("rev-parse", "HEAD")

    def merge(self, branch, start, end, merged):
        self.git("checkout", "-q", "-b", branch)
        self.commit(f"Start {branch}", start)
        self.commit(f"Finish {branch}", end)
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--no-ff", branch, "-m", f"Merge branch '{branch}'", when=merged)

    def measure(self, setup, runner=run, hub=None, work=None):
        result = measure_project(self.repo, {"failure": "revert", **setup}, UNTIL, runner, hub, work)
        json.dumps(result)
        return result

    def test_merges_to_main(self):
        start = NOW - 30 * DAY_S
        self.commit("Add cart", start - 2 * HOUR)  # written and committed at once: no lead time
        self.merge("checkout", start, start + DAY_S, start + 2 * DAY_S)
        self.commit('Revert "Finish checkout"', start + 4 * DAY_S)
        self.commit("Old work", NOW - 100 * DAY_S)  # outside the period, and out of order
        result = self.measure({"release": "merge", "branch": "main"})
        self.assertEqual((result["releases"], result["leadHours"], result["failed"], result["restoreHours"]), (3, [48.0, 24.0], 1, [48.0]),
                         "one reading per commit the merge brought in; the commit made straight on main is left out")
        self.assertIsNone(result["githubNote"])
        self.assertNotIn("checkout", json.dumps(result).lower(), "no commit subject leaves the module")

    def test_a_deploy_branch(self):
        self.commit("Base", NOW - 20 * DAY_S)
        self.git("branch", "production")
        self.commit("Only on main", NOW - 10 * DAY_S)
        self.assertEqual(self.measure({"release": "branch", "branch": "production"})["releases"], 1)
        self.assertEqual(self.measure({"release": "branch", "branch": "origin/production"})["releases"], 1, "origin/ is accepted")
        self.assertEqual(self.measure({"release": "branch", "branch": "staging"}), {"name": "shop", "skipped": NO_BRANCH})

    def test_version_tags(self):
        self.commit("First", NOW - 120 * DAY_S)
        self.git("tag", "v1.0")  # before the period: marks where the first release in it begins
        self.commit("Login", NOW - 20 * DAY_S, authored=NOW - 22 * DAY_S)
        self.git("tag", "-a", "v1.1", "-m", "v1.1", when=NOW - 19 * DAY_S)
        self.commit('Revert "Login"', NOW - 18 * DAY_S)
        self.git("tag", "-a", "v1.2", "-m", "v1.2", when=NOW - 17 * DAY_S)
        self.git("tag", "nightly-1")  # another pattern
        result = self.measure({"release": "tag", "tagPattern": "v*"})
        self.assertEqual((result["releases"], result["failed"]), (2, 1))
        self.assertEqual(result["leadHours"], [72.0, 24.0], "from when the shipped work was written to the tag")
        self.assertEqual(result["restoreHours"], [48.0], "the revert shipped in v1.2, two days after v1.1, though committed after one")
        self.assertEqual(result["restoredBy"], {"rule": 1}, "no \"This reverts commit\" line, so the fix rule found it")
        old = self.measure({"release": "tag", "tagPattern": "v*", "restore": "fix"})
        self.assertEqual(old["restoreHours"], [48.0], "an old restore answer is no longer used")
        self.assertNotIn("restore", old["used"])
        self.assertIn("Restore time now ends when the fix reached production; your earlier answer to when service is restored is "
                      "no longer used.", old["evidence"]["notes"])
        self.assertNotIn("restore", " ".join(result["evidence"]["notes"]), "said only to someone who gave that answer")

    def test_failure_answers_on_real_history(self):
        self.commit("Ship pricing", NOW - 10 * DAY_S)
        self.commit("Rollback pricing", NOW - 9 * DAY_S)
        self.assertEqual(self.measure({"release": "merge", "branch": "main"})["failed"], 0, "not a revert or hotfix")
        self.assertEqual(self.measure({"release": "merge", "branch": "main", "failure": "keywords", "keywords": ["rollback"]})["failed"], 1)

    def test_not_deployed_or_not_a_repository(self):
        self.assertEqual(self.measure({"release": "none"}), {"name": "shop", "skipped": "you said this project is not deployed"})
        result = measure_project(os.path.join(self.folder, "missing"), {"release": "merge"}, UNTIL)
        self.assertEqual(result, {"name": "missing", "skipped": NOT_A_REPO})

    def test_github_falls_back_to_git_when_there_is_no_github_remote(self):
        self.commit("v", NOW - 5 * DAY_S)
        self.git("tag", "v2.0")
        result = self.measure({"release": "githubRelease", "failure": "incidentLabel", "incidentLabel": "incident"})
        self.assertEqual(result["githubNote"], github.NO_REMOTE)
        self.assertEqual((result["used"]["release"], result["used"]["tagPattern"], result["used"]["failure"]), ("tag", "*", "revert"))
        self.assertEqual(result["releases"], 1)

    # ---------- Your releases, with and without Claude ----------

    def split(self, work=None, setup=None):
        result = self.measure(setup or {"release": "merge", "branch": "main"}, work=work)
        return {group: result["you"][group]["releases"] for group in ("withClaude", "withoutClaude")}, result

    def test_without_an_email_nothing_is_yours(self):
        self.commit("One", NOW - 5 * DAY_S)

        def no_email(command, limit):  # as if neither the repository nor the person's own git settings set one
            return (False, "") if command[3:5] == ["config", "user.email"] else run(command, limit)

        result = self.measure({"release": "merge", "branch": "main"}, runner=no_email)
        self.assertEqual((result["you"], result["youNote"]), (None, NO_EMAIL))
        self.assertEqual(result["releases"], 1, "the team numbers don't need it")

    def test_the_three_signs_of_claude(self):
        self.git("config", "user.email", "Test@Example.com")  # compared without case
        self.commit("By hand", NOW - 30 * DAY_S)
        self.commit("Claude's co-author line\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>", NOW - 25 * DAY_S)
        self.commit("Claude committed in a chat", NOW - 20 * DAY_S)
        self.commit("You committed what Claude changed", NOW - 15 * DAY_S, file="cart.py")
        self.commit("You committed a file Claude changed long before", NOW - 10 * DAY_S, file="old.py")
        self.commit("A teammate, with Claude", NOW - 5 * DAY_S, email="someone@example.com")
        work = ClaudeWork(commits=(NOW - 20 * DAY_S + 90,), edits={"cart.py": (NOW - 15 * DAY_S - 3 * HOUR,), "old.py": (NOW - 12 * DAY_S,)})
        counts, result = self.split(work)
        self.assertEqual(counts, {"withClaude": 2 + 1, "withoutClaude": 2}, "co-author line, Claude's commit and Claude's file; by hand and the old file")
        self.assertEqual(result["releases"], 6, "the teammate's release is the team's only")
        self.assertNotIn("example.com", json.dumps(result).lower(), "no email leaves the module")
        self.assertNotIn("cart.py", json.dumps(result))
        counts, _ = self.split(ClaudeWork())
        self.assertEqual(counts, {"withClaude": 1, "withoutClaude": 4}, "without the logs, only the co-author line is left")

    def test_a_rebased_commit_keeps_its_written_time(self):
        self.git("config", "user.email", "test@example.com")
        self.commit("Rebased onto main a week later", NOW - 10 * DAY_S, authored=NOW - 17 * DAY_S)
        counts, _ = self.split(ClaudeWork(commits=(NOW - 17 * DAY_S + 30,)))
        self.assertEqual(counts, {"withClaude": 1, "withoutClaude": 0})
        counts, _ = self.split(ClaudeWork(commits=(NOW - 17 * DAY_S + 300,)))
        self.assertEqual(counts, {"withClaude": 0, "withoutClaude": 1}, "5 minutes apart is another commit")

    def test_a_merge_is_yours_with_claude_through_its_branch(self):
        self.git("config", "user.email", "test@example.com")
        self.commit("Base", NOW - 40 * DAY_S, email="someone@example.com")
        self.git("checkout", "-q", "-b", "feature")
        self.commit("Work\n\nCo-authored-by: Claude <noreply@anthropic.com>", NOW - 12 * DAY_S)
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--no-ff", "feature", "-m", "Merge branch 'feature'", when=NOW - 10 * DAY_S, email="someone@example.com")
        counts, _ = self.split()
        self.assertEqual(counts, {"withClaude": 1, "withoutClaude": 0})

    def test_failures_and_lead_times_follow_their_release(self):
        self.git("config", "user.email", "test@example.com")
        self.commit("Claude's change\n\nCo-Authored-By: Claude <noreply@anthropic.com>", NOW - 20 * DAY_S, authored=NOW - 21 * DAY_S)
        self.commit('Revert "Claude\'s change"', NOW - 19 * DAY_S)
        self.commit("Mine", NOW - 10 * DAY_S, authored=NOW - 13 * DAY_S)
        _, result = self.split()
        helped, alone = result["you"]["withClaude"], result["you"]["withoutClaude"]
        self.assertEqual((helped["releases"], helped["failed"], helped["leadHours"], helped["restoreHours"]), (1, 1, [24.0], []))
        self.assertEqual((alone["releases"], alone["failed"], alone["leadHours"]), (2, 0, [72.0]), "the revert itself is yours, without Claude")
        self.assertEqual(alone["restoreHours"], [24.0], "the restore goes to the side of the fix: you reverted it without Claude")
        self.assertEqual(result["you"]["restoreNoFix"], 0)
        self.assertEqual((result["releases"], result["failed"]), (3, 1))

    def test_tags_are_split_by_what_they_shipped(self):
        self.git("config", "user.email", "test@example.com")
        self.commit("First", NOW - 120 * DAY_S)
        self.git("tag", "v1")
        self.commit("Claude\n\nCo-Authored-By: Claude <noreply@anthropic.com>", NOW - 20 * DAY_S)
        self.commit("Teammate", NOW - 19 * DAY_S, email="someone@example.com")
        self.git("tag", "v2")
        self.commit("Teammate again", NOW - 10 * DAY_S, email="someone@example.com")
        self.git("tag", "v3")
        counts, result = self.split(setup={"release": "tag", "tagPattern": "v*"})
        self.assertEqual(counts, {"withClaude": 1, "withoutClaude": 0})
        self.assertEqual(result["releases"], 2)

    def test_claude_work_round_trips_and_ignores_junk(self):
        work = ClaudeWork((5, 1), {"a.py": (3,)})
        self.assertEqual(ClaudeWork.from_json(json.loads(json.dumps(work.to_json()))), ClaudeWork((1, 5), {"a.py": (3,)}))
        self.assertEqual(ClaudeWork.from_json({"commits": ["x", True, 2], "edits": {"b": [], 7: [1], "c": ["no"]}}), ClaudeWork((2,), {}))
        self.assertEqual(ClaudeWork.from_json(None), ClaudeWork())

    # ---------- GitHub through a fake gh ----------

    def github_runner(self, answers, signed_in=True):
        """Real git; gh answers from `answers`, keyed by the API path. Records every gh call."""
        calls = []

        def runner(command, limit):
            if command[0] != "gh":
                return run(command, limit)
            calls.append(command)
            if command[1:] == ["--version"]:
                return True, "gh version 2.60.0\n"
            if command[1:3] == ["auth", "status"]:
                return signed_in, ""
            self.assertEqual(command[1:6], ["api", "--hostname", "github.com", "-X", "GET"], "read-only calls only")
            path = next(arg for arg in command[6:] if arg.startswith("repos/"))
            answer = answers.get(path)
            if answer is None:
                return False, ""
            return True, "".join(json.dumps(row) + "\n" for row in answer) if isinstance(answer, list) else answer

        return runner, calls

    def test_github_releases(self):
        self.git("remote", "add", "origin", "git@github.com:acme/shop.git")
        self.commit("Old", NOW - 120 * DAY_S)
        self.git("tag", "v1.0")
        self.commit("Search", NOW - 12 * DAY_S, authored=NOW - 14 * DAY_S)
        self.git("tag", "v1.1")
        runner, calls = self.github_runner({"repos/acme/shop/releases": [
            {"tag": "v1.0", "at": "2026-08-01T00:00:00Z"}, {"tag": "v1.1", "at": "2026-11-20T09:00:00Z"},
            {"tag": "v1.2-not-fetched", "at": "2026-11-25T09:00:00Z"}]})
        result = self.measure({"release": "githubRelease"}, runner)
        self.assertIsNone(result["githubNote"])
        self.assertEqual(result["releases"], 2, "a release whose tag isn't fetched still counts")
        self.assertEqual(result["leadHours"], [72.0], "from when the work was written to the published release")
        self.assertTrue(all("--hostname" in call for call in calls if call[1] == "api"))

    def test_github_deployments_with_their_status(self):
        self.git("remote", "add", "origin", "https://github.com/acme/shop.git")
        first = self.commit("One", NOW - 40 * DAY_S)
        second = self.commit("Two", NOW - 10 * DAY_S, authored=NOW - 11 * DAY_S)
        runner, calls = self.github_runner({
            "repos/acme/shop/deployments": [{"id": 1, "sha": first, "at": "2026-10-22T09:00:00Z"},
                                            {"id": 2, "sha": second, "at": "2026-11-21T09:00:00Z"},
                                            {"id": 3, "sha": "f" * 40, "at": "2026-11-22T09:00:00Z"}],
            "repos/acme/shop/deployments/1/statuses": "success\n", "repos/acme/shop/deployments/2/statuses": "success\n",
            "repos/acme/shop/deployments/3/statuses": "failure\n"})
        result = self.measure({"release": "githubDeployment", "environment": "production", "branch": "main"}, runner)
        self.assertIsNone(result["githubNote"])
        self.assertEqual(result["releases"], 2, "the failed deployment doesn't count")
        listing = next(call for call in calls if "repos/acme/shop/deployments" in call)
        self.assertIn("environment=production", listing)

    def test_incident_issues(self):
        self.git("remote", "add", "origin", "https://github.com/acme/shop.git")
        self.commit("One", NOW - 10 * DAY_S)  # 21 November 2026, 09:00 UTC
        runner, calls = self.github_runner({"repos/acme/shop/issues": [
            {"opened": "2026-11-21T11:00:00Z", "closed": "2026-11-21T15:00:00Z"}, {"opened": "2026-05-01T00:00:00Z", "closed": None}]})
        result = self.measure({"release": "merge", "branch": "main", "failure": "incidentLabel", "incidentLabel": "sev 1"}, runner)
        self.assertEqual((result["failed"], result["restoreHours"]), (1, [6.0]))
        issues = next(call for call in calls if "repos/acme/shop/issues" in call)
        self.assertIn("labels=sev 1", issues, "the label goes as one argument, with no shell")

    def test_gh_signed_out_or_failing_falls_back_to_git(self):
        self.git("remote", "add", "origin", "https://github.com/acme/shop.git")
        self.commit("One", NOW - 10 * DAY_S)
        self.git("branch", "production")
        runner, _ = self.github_runner({}, signed_in=False)
        result = self.measure({"release": "githubDeployment", "environment": "production", "branch": "production"}, runner)
        self.assertEqual(result["githubNote"], "gh is not signed in to github.com")
        self.assertEqual((result["used"]["release"], result["releases"]), ("branch", 1))
        runner, _ = self.github_runner({"repos/acme/shop/releases": "not json\n"})
        result = self.measure({"release": "githubRelease"}, runner)
        self.assertEqual(result["githubNote"], f"{github.FAILED} for acme/shop")
        self.assertEqual(result["used"]["release"], "tag")

    def test_gh_is_checked_once_for_each_host(self):
        self.git("remote", "add", "origin", "https://github.com/acme/shop.git")
        runner, calls = self.github_runner({"repos/acme/shop/releases": []})
        hub = github.GitHub(runner)
        for _ in range(3):
            self.measure({"release": "githubRelease"}, runner, hub)
        self.assertEqual(sum(1 for call in calls if call[1:3] == ["auth", "status"]), 1)


if __name__ == "__main__":
    unittest.main()
