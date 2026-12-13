"""Rules and calculations, one module at a time."""
from __future__ import annotations

import json
import os
import stat
import time
import unittest
from pathlib import Path
from unittest import mock

from helpers import DAY, MINUTE, SandboxCase, compaction, human, record, reply, untagged, write_log

from usage_coach.goals import METRICS, goal_for, level_for, progress_for
from usage_coach.insights import Facet, find_claude, read_facets, refresh_insights, run
from usage_coach.judge import batches, number_turns, parse_groups, parse_judgements, print_batch
from usage_coach.logs import Coverage, Session, Turn, classify, is_real_project, project_for, read_sessions
from usage_coach.metrics import analyse
from usage_coach.redact import redact, snippet
from usage_coach.report import parse_advice, render_page
from usage_coach.store import CoachError, Store

START = 1796115600000  # 1 December 2026
METRIC = {metric.id: metric for metric in METRICS}


class Redaction(unittest.TestCase):
    def test_secrets_are_hidden(self):
        # Built from parts so that secret scanners don't flag this file.
        secrets = ["sk-" + "ant-api03-" + "a1B2" * 6, "ghp_" + "a1B2c3" * 5, "AKIA" + "ABCDEFGH12345678", "gsk_" + "a1B2c3" * 5,
                   "123456789:" + "AbCdE" * 7, "eyJ" + "hbGciOiJI.eyJzdWIiOiIx.abcDEF123"]
        for secret in secrets:
            for text in (f"use {secret} now", f"இது{secret}"):
                with self.subTest(text[:10]):
                    self.assertNotIn(secret, redact(text))
        for text in ("password: hunter2!", "API_KEY=hunter2!", 'token is "hunter2!"', "my passcode = hunter2!",
                     "postgres://admin:hunter2!@db/app", "Authorization: Bearer hunter2hunter2"):
            with self.subTest(text):
                self.assertNotIn("hunter2", redact(text))
        self.assertEqual(redact("-----BEGIN RSA " + "PRIVATE KEY-----\nabc\ndef"), "[hidden]")
        self.assertEqual(redact("Fix the token refresh in session.ts"), "Fix the token refresh in session.ts")

    def test_email_addresses_are_hidden_and_git_addresses_are_not(self):
        self.assertEqual(redact("Mail jo.b+x@mail.example.co.uk, then push to git@example.org:team/app.git"),
                         "Mail [email], then push to git@example.org:team/app.git")

    def test_a_cut_never_leaves_part_of_a_secret(self):
        self.assertNotIn("abc", snippet("x" * 10 + " password=abcdefghijkl", 24))
        self.assertEqual(snippet("a  b\n c", 10), "a b c")


class Logs(SandboxCase):
    def read(self):
        return read_sessions(self.root, START - DAY, START + DAY)

    def test_only_messages_the_person_typed_are_turns(self):
        for expected, entry in (
            ("turn", human(START, "Fix it")),
            ("turn", human(START, "/Users/me/app is broken")),  # a path is not a command
            ("turn", untagged(START, "Older version")),
            ("command", human(START, "/clear")),
            ("command", human(START, "<bash-input>ls</bash-input>")),
            ("interrupt", untagged(START, "[Request interrupted by user]")),
            ("other", human(START, "x", isSidechain=True)),
            ("other", human(START, "x", isCompactSummary=True)),
            ("other", human(START, "done", origin={"kind": "task-notification"})),
            ("other", untagged(START, [{"type": "tool_result"}])),
            ("other", untagged(START, "<task-notification>done")),
            ("other", record("user", START, message=None)),
            ("turn", record("user", START, message={"content": [None, 5]}, origin="odd")),  # unknown parts count as an attachment
        ):
            with self.subTest(entry.get("message")):
                self.assertEqual(classify(entry)[0], expected)
        self.assertEqual(classify(human(START, "<system-reminder>hidden</system-reminder>Fix it"))[1], "Fix it")
        self.assertEqual(classify(human(START, [{"type": "image"}]))[1], "(attachment only)")

    def test_copies_bad_lines_and_other_dates(self):
        first = [human(START, "Fix it"), reply(START + MINUTE, "Done"), compaction(START + MINUTE), compaction(START + MINUTE, "manual"),
                 human(START + 2 * MINUTE, "Thanks")]
        write_log(self.root, "original", [human(START - 40 * DAY, "Old"), *first, "{broken", "", "null", "[" * 100000])
        time.sleep(0.02)
        write_log(self.root, "copy", [*first, human(START + 3 * MINUTE, "Next task"), record("user", START, timestamp=5), record("user", START, timestamp="soon")])
        sessions, coverage = self.read()
        self.assertEqual([[turn.text for turn in session.turns] for session in sessions], [["Fix it", "Thanks"], ["Next task"]])
        self.assertEqual([session.auto_compactions for session in sessions], [1, 0])
        self.assertEqual(coverage, Coverage(files=2, unreadable_lines=3, copied_turns=2))

    def test_a_message_with_a_unicode_line_separator_is_kept(self):
        write_log(self.root, "a", [human(START, "one two three\x85four"), human(START + MINUTE, "x" * 200000)])
        sessions, coverage = self.read()
        self.assertEqual([len(turn.text) for turn in sessions[0].turns], [18, 200000])
        self.assertEqual(coverage.unreadable_lines, 0)

    def test_active_time_caps_breaks_and_interrupts_mark_the_next_message(self):
        write_log(self.root, "a", [human(START, "Fix it"), reply(START + 2 * MINUTE, "Working"), untagged(START + 3 * MINUTE, "[Request interrupted by user]"),
                                   human(START + 63 * MINUTE, "No, the other file"), reply(START + 64 * MINUTE, "Done")])
        turns = self.read()[0][0].turns
        self.assertEqual([turn.active_ms / MINUTE for turn in turns], [3, 6])
        self.assertEqual([turn.interrupted for turn in turns], [False, True])
        self.assertEqual(turns[1].before, "Working")

    def test_projects_are_found_by_git_root_then_top_folder(self):
        app, inner = self.root / "app", self.root / "app" / "src"
        inner.mkdir(parents=True)
        self.assertEqual(project_for([str(inner), str(inner), str(app)]), str(app))
        (inner / ".git").mkdir()
        self.assertEqual(project_for([str(inner), str(inner), str(app)]), str(inner))
        real = lambda path, temporary=(): is_real_project(str(path), home=str(self.root), temporary=temporary)
        self.assertTrue(real(inner))
        self.assertFalse(real(inner, [str(app)]), "temporary folder")
        self.assertFalse(real(self.root), "home")
        self.assertFalse(real(self.root / "gone"))


class Goals(unittest.TestCase):
    def test_next_month_follows_the_halfway_rule(self):
        for metric, value, previous, expected in (
            ("clearPrompts", 52, None, "61% or more"), ("clearPrompts", 60, None, "70% or more"),
            ("corrections", 2.3, None, "1.9 or less"), ("corrections", 1.8, None, "Under 1.5"),
            ("overlong", 21, None, "15% or less"), ("overlong", 9.9, None, "Keep it"), ("memoryCoverage", 10, None, "100%"),
            ("clearPrompts", 55, 61, "61% or more"),  # missed: the same target stays
            ("clearPrompts", 40, 61, "61% or more"),  # it never gets easier
            ("clearPrompts", 62, 61, "70% or more"),  # met: a new target is set
            ("overlong", 10, 10, "Under 10%"),  # exactly 10% does not meet "under 10%"
        ):
            with self.subTest(metric=metric, value=value, previous=previous):
                self.assertEqual(goal_for(METRIC[metric], value, 50, previous)["next"], expected)

    def test_halves_round_up(self):
        self.assertEqual(goal_for(METRIC["clearPrompts"], 12.5, 50)["now"], "13%")

    def test_thin_evidence_gives_no_number_target_or_level(self):
        goal = goal_for(METRIC["clearPrompts"], 50, 4)
        self.assertEqual((goal["enough"], goal["now"], goal["next"]), (False, "Not enough data yet", None))
        self.assertIsNone(level_for(METRIC["clearPrompts"], 50, 4))
        self.assertTrue(goal_for(METRIC["memoryCoverage"], 100, 1)["met"])
        with self.assertRaises(ValueError):
            goal_for(METRIC["clearPrompts"], 101, 9)

    def test_levels_change_on_their_thresholds(self):
        order = ["Basic", "Practicing", "Practicing", "Advanced"]
        for metric, values in (("clearPrompts", (34.9, 35, 69.9, 70)), ("corrections", (3.01, 3, 1.5, 1.49)), ("overlong", (30.1, 30, 10, 9.9))):
            self.assertEqual([level_for(METRIC[metric], value, 50)["name"] for value in values], order, metric)
        self.assertEqual(level_for(METRIC["clearPrompts"], 66, 50)["closeTo"], "Advanced")

    def test_progress_compares_with_last_months_target(self):
        previous = {"value": 52, "nextValue": 61}
        for value, expected in ((61, "Target met"), (58, "Improved"), (57, "No change yet"), (40, "Slipped")):
            self.assertEqual(progress_for(METRIC["clearPrompts"], value, previous)["status"], expected)
        for damaged in (None, {}, {"value": "52", "nextValue": 61}):
            self.assertIsNone(progress_for(METRIC["clearPrompts"], 50, damaged))


def make_session(name, ids, minutes=2, compactions=0):
    return Session(name, "/work/app", "app", [Turn(i, START, f"text {i}", active_ms=minutes * MINUTE) for i in ids], compactions, START)


class Judging(unittest.TestCase):
    """t1 is an unclear task with two corrections, t4 a clear one, and t5 a question in a second session."""

    def setUp(self):
        self.sessions = [make_session("s1", ["t1", "t2", "t3", "t4"], compactions=1), make_session("s2", ["t5"])]
        self.items = number_turns(self.sessions)
        self.decisions = {
            "t1": {"start": True, "goal": "a", "kind": "code", "clear": False}, "t2": {"start": False, "correction": True},
            "t3": {"start": False, "correction": True, "instruction": "keep it short"},
            "t4": {"start": True, "goal": "b", "kind": "code", "clear": True}, "t5": {"start": True, "goal": "c", "kind": "research", "clear": None},
        }

    def analyse(self, groups=()):
        return analyse(self.items, self.decisions, list(groups), [{"name": "app", "covered": False}])

    def test_numbers_come_from_the_decisions(self):
        analysis = self.analyse()
        self.assertEqual({x.metric.id: x.value for x in analysis.results},
                         {"clearPrompts": 50, "corrections": 2 / 3, "overlong": 50, "repeatedInstructions": 0, "memoryCoverage": 0})
        self.assertEqual(analysis.totals, {"sessions": 2, "tasks": 3, "messages": 5, "corrections": 2, "activeMinutes": 10})
        self.assertEqual([x.metric.id for x in analysis.ranked], ["memoryCoverage"], "thin evidence is not ranked")

    def test_an_instruction_counts_only_from_three_sessions(self):
        analysis = self.analyse([{"label": "keep it short", "turns": ["t3", "t5"]}])
        self.assertEqual(next(x.value for x in analysis.results if x.metric.id == "repeatedInstructions"), 0)

    def test_no_message_is_counted_twice_in_the_savings(self):
        sessions = [make_session(f"s{s}", [f"s{s}t{i}" for i in range(5)], minutes=20) for s in range(6)]
        items = number_turns(sessions)
        decisions = {x.turn.id: {"start": True, "goal": "g", "kind": "code", "clear": False} if x.first else {"start": False, "correction": True} for x in items}
        groups = [{"label": "keep it short", "turns": [f"s{s}t1" for s in range(6)]}]
        savings = {x.metric.id: x.saving for x in analyse(items, decisions, groups, []).results}
        # 6 repeated messages = 120 min. The other 18 corrections = 360 min, less the 30% allowed by the target.
        self.assertEqual(savings["repeatedInstructions"], "30–90 min")
        self.assertEqual(savings["clearPrompts"], "63–189 min")
        self.assertEqual(savings["corrections"], "Under 1 min", "its corrections are already counted above")

    def test_judgements_are_checked_completely_before_saving(self):
        [batch] = batches(self.items, {})
        good = ["1 | start | code | unclear | Fix a | b", "#2 | correction", "3 | same | rule: keep it short", "", "4|start|code|clear|Second task", "5 | start | other | open | Third"]
        saved = parse_judgements("\r\n".join(good), batch, {})
        self.assertEqual(saved, {
            "t1": {"start": True, "kind": "code", "clear": False, "goal": "Fix a b"}, "t2": {"start": False, "correction": True},
            "t3": {"start": False, "correction": False, "instruction": "keep it short"},
            "t4": {"start": True, "kind": "code", "clear": True, "goal": "Second task"}, "t5": {"start": True, "kind": "other", "clear": None, "goal": "Third"},
        })
        self.assertEqual(batches(self.items, saved), [])
        for index, line, expected in (
            (5, "", "missing: #5"), (3, "99 | same", '"99 | same" does not begin'), (3, "2 | same", "#2 is judged twice"), (5, "5 | same", "must be a start"),
            (0, "1 | start | poem | clear | a", "kind must be"), (0, "1 | start | code | yes | a", "clear, unclear or open"), (0, "1 | start | code | clear", "short goal"),
            (0, "1 | start", "kind must be"), (1, "2 | maybe", "start, same or correction"), (1, "2", "start, same or correction"), (1, "2 | same | code", "only a start"),
            (2, "3 | same | rule:", "rule is empty"), (1, "rule: x", "does not begin"),
        ):
            with self.subTest(line):
                bad = [*good]
                bad[index] = line
                with self.assertRaises(CoachError) as caught:
                    parse_judgements("\n".join(bad), batch, {})
                self.assertIn(expected, str(caught.exception))

    def test_saved_decisions_are_reused(self):
        del self.decisions["t5"]
        self.assertEqual([[x.number for x in batch] for batch in batches(self.items, self.decisions)], [[5]])

    def test_only_the_last_messages_come_along_as_context(self):
        self.sessions[0].turns.append(Turn("new", START, "new one", before="Earlier reply", interrupted=True))
        [batch] = batches(number_turns(self.sessions), self.decisions)
        self.assertEqual([x.number for x in batch], [2, 3, 4, 5])
        text = print_batch(batch, self.decisions, {"s1": Facet("Ship it", "", START - 1)})
        self.assertIn("goal (out of date): Ship it", text)
        self.assertEqual(text.count("for context only"), 3)
        self.assertIn("Claude had said: Earlier reply\n#5 (sent after stopping Claude): new one", text)

    def test_big_inputs_are_split(self):
        split = batches(number_turns([Session(f"m{i}", turns=[Turn(f"x{i}", START, "y" * 900)]) for i in range(40)]), {})
        self.assertGreater(len(split), 1)
        self.assertEqual(sum(map(len, split)), 40)

    def test_groups_use_known_messages_once(self):
        self.assertEqual(parse_groups("Style: short: #3", self.items, self.decisions), [{"label": "Style: short", "turns": ["t3"]}])
        self.assertEqual(parse_groups("None\n", self.items, self.decisions), [])
        for text, expected in (("", 'or "none"'), ("short: 1", "no instruction"), ("a: 3\nb: 3", "two groups"), ("short", "must look like")):
            with self.subTest(text), self.assertRaisesRegex(CoachError, expected):
                parse_groups(text, self.items, self.decisions)


class Report(unittest.TestCase):
    def test_advice_can_only_point_at_examples_it_was_given(self):
        findings = [{"id": "clearPrompts", "candidates": [{"n": 1}]}]
        tip = "tip: Say the file. password: hunter2"
        parse = lambda *lines: parse_advice("\n".join(["# clearPrompts", *lines]), findings)
        self.assertEqual(parse(tip, "example 1: Two corrections: both small", "better #1: Fix x in y"), {"clearPrompts": {
            "tip": "Say the file. password: [hidden]", "examples": [{"n": 1, "happened": "Two corrections: both small"}], "better": {"n": 1, "text": "Fix x in y"}}})
        for lines, expected in (
            ((tip, "example 2: x"), "#2 is not one of the examples"), ((tip, "better: x"), "not one of the examples"), ((tip,), "at least one example"),
            (("example 1: x",), "missing its tip"), (("tip: " + "x" * 401,), "over 400"), (("hello",), 'must be a "# finding"'),
            (("# other",), "not a finding"), (("# clearPrompts",), "there twice"),
        ):
            with self.subTest(lines[-1][:20]), self.assertRaisesRegex(CoachError, expected):
                parse(*lines)
        with self.assertRaises(CoachError):
            parse_advice("none", findings)

    def test_a_prompt_cannot_break_out_of_the_page(self):
        said = "</script><script>alert(1)</script> \\1 \\g<0>"
        page = render_page("<script>__REPORT_DATA__</script>", {"said": said})
        self.assertEqual(page.count("</script>"), 1)
        self.assertEqual(json.loads(page[8:-9])["said"], said)
        with self.assertRaises(ValueError):
            render_page("no marker", {})


class Files(SandboxCase):
    def test_the_store_keeps_files_private_and_never_hides_damage(self):
        store = Store(self.root / "new" / "data")
        path = store.write_json("a/b.json", {"x": "lone \ud83d surrogate"})
        if os.name == "posix":
            self.assertEqual([stat.S_IMODE(p.stat().st_mode) for p in (path, path.parent, store.root, self.root / "new")], [0o600, 0o700, 0o700, 0o700])
        self.assertEqual(store.read_json("a/b.json"), {"x": "lone ? surrogate"})
        self.assertEqual([p.name for p in path.parent.iterdir()], ["b.json"], "no temporary file is left")
        self.assertIsNone(store.read_json("none.json"))
        path.write_text("{", encoding="utf-8")
        with self.assertRaises(CoachError):
            store.read_json("a/b.json")

    def test_claude_is_found_off_the_path(self):
        program = self.root / ".local" / "bin" / "claude"
        program.parent.mkdir(parents=True)
        program.touch(mode=0o755)
        with mock.patch.dict(os.environ, {"PATH": ""}):
            self.assertEqual(find_claude(self.root), str(program))

    def test_damaged_insights_files_are_skipped(self):
        (self.root / "facets").mkdir()
        for name, text in (("a", '{"session_id":"s1","underlying_goal":"Ship","friction_detail":5}'), ("b", "{"), ("c", "[]")):
            (self.root / "facets" / f"{name}.json").write_text(text, encoding="utf-8")
        facets = read_facets(self.root)
        self.assertEqual([(key, facet.goal, facet.friction) for key, facet in facets.items()], [("s1", "Ship", "")])

    def test_a_program_that_fails_or_hangs_is_a_result(self):
        self.assertEqual(run(["/does/not/exist"], 5), (False, ""))
        self.assertFalse(run(["/bin/sleep", "5"], 0.05)[0])


class Insights(SandboxCase):
    def setUp(self):
        super().setUp()
        self.report = self.root / "report.html"

    def refresh(self, login='{"loggedIn": true}', result=(True, "{}"), claude="/bin/claude"):
        def runner(command, limit):
            if "auth" in command:
                return True, login
            self.report.write_text("new", encoding="utf-8")
            return result
        return refresh_insights(self.root, 0, claude, runner)

    def old_report(self):
        self.report.write_text("full", encoding="utf-8")
        two_days_ago = time.time() - 2 * DAY / 1000
        os.utime(self.report, (two_days_ago, two_days_ago))

    def test_it_explains_why_insights_was_not_used(self):
        self.assertIn("not found", self.refresh(claude=None)["note"])
        self.assertIn("not signed in", self.refresh(login='{"loggedIn": false}')["note"])

    def test_recent_results_are_reused(self):
        self.report.write_text("full", encoding="utf-8")
        self.assertEqual(self.refresh()["status"], "recent")
        self.assertEqual(self.report.read_text(encoding="utf-8"), "full")

    def test_a_failed_run_puts_the_last_report_back(self):
        for result in ((False, ""), (True, '{"is_error": true}')):
            self.old_report()
            self.assertEqual(self.refresh(result=result)["status"], "unavailable")
            self.assertEqual(self.report.read_text(encoding="utf-8"), "full")
        self.old_report()
        self.assertEqual(self.refresh()["status"], "ran")
        self.assertEqual([path.name for path in self.root.iterdir()], ["report.html"], "no backup is left")


if __name__ == "__main__":
    unittest.main()
