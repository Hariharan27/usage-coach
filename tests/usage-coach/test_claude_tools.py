"""Claude Code's own checks: running them, reading what they print, and putting it next to the cards."""
from __future__ import annotations

import json
import threading
import unittest

from helpers import CONTEXT_TEXT, DOCTOR, SKILLS, USAGE, SandboxCase

from usage_coach.claude_tools import CHECKS, parse_context, parse_doctor, parse_skills, parse_usage, run_checks
from usage_coach.goals import AUTOMATION, CONTEXT, GROUPS, MEMORY, METRICS, PLANNING, PROMPTING, RESULTS, SAFETY, STEERING
from usage_coach.insights import Facet, run
from usage_coach.logs import Session
from usage_coach.tool_notes import misunderstood_sessions, tool_notes


def printed(command, limit=0):
    """A runner that answers like Claude Code."""
    if "doctor" in command:
        return False, DOCTOR  # it found problems, so its exit code says it failed
    text = {"/usage": USAGE, "/skill-doctor": SKILLS, "/context": CONTEXT_TEXT}[command[2]]
    return True, json.dumps({"is_error": False, "result": text})


class Reading(unittest.TestCase):
    def test_usage_keeps_the_last_7_days(self):
        self.assertEqual(parse_usage(USAGE)["findings"], [
            {"share": 75, "text": "Start fresh when you switch tasks", "tip": "run /clear"},
            {"share": 47, "text": "Check which models your subagents use", "tip": "share covers whole sessions, not only subagents"},
            {"share": 24, "text": "Turn off tracker when you don't need it", "tip": ""}])

    def test_skills_leave_out_the_coach(self):
        self.assertEqual(parse_skills(SKILLS)["skills"], [
            {"name": "never-used", "contextTokens": 20, "weekTokens": None, "uses": 0},
            {"name": "notes:weekly", "contextTokens": 200, "weekTokens": 12500, "uses": 5}])

    def test_context_counts_only_what_a_new_chat_holds(self):
        self.assertEqual(parse_context(CONTEXT_TEXT), {"tokens": 30300, "limit": 1000000, "parts": [
            {"name": "System tools", "tokens": 22100}, {"name": "System prompt", "tokens": 3300}, {"name": "Messages", "tokens": 888}]})

    def test_doctor_lists_problems_with_their_fix(self):
        self.assertEqual(parse_doctor(DOCTOR)["problems"], [
            {"text": "Native installation exists but ~/.local/bin is not in your PATH", "fix": "Open a new terminal"},
            {"text": "Config install method is 'unknown'", "fix": ""}])
        self.assertEqual(parse_doctor("Claude Code doctor\n\nNo installation issues found.\n"), {"problems": []})

    def test_a_text_it_does_not_know_is_not_a_result(self):
        for parse in (parse_usage, parse_skills, parse_context, parse_doctor):
            for text in ("", "Something new", "Estimated cost: $0.00", "| a | b | c |", "3 warnings found\n"):
                with self.subTest(parse.__name__, text=text):
                    self.assertIsNone(parse(text))


class Running(SandboxCase):
    def test_each_check_is_a_result(self):
        checks = run_checks("claude", self.root, runner=printed)
        self.assertEqual({key: check["status"] for key, check in checks.items()}, dict.fromkeys(CHECKS, "ran"))

    def test_they_run_side_by_side(self):
        together = threading.Barrier(len(CHECKS), timeout=10)  # breaks unless all four are running at once

        def runner(command, limit):
            together.wait()
            return printed(command)
        self.assertEqual({check["status"] for check in run_checks("claude", self.root, runner=runner).values()}, {"ran"})

    def test_a_left_out_project_skips_the_tools_that_read_every_project(self):
        started = []

        def runner(command, limit):
            started.append(command[-1] if "doctor" in command else command[2])
            return printed(command)
        checks = run_checks("claude", self.root, some_excluded=True, runner=runner)
        self.assertEqual({key: check["status"] for key, check in checks.items()}, {"usage": "skipped", "skills": "skipped", "context": "ran", "doctor": "ran"})
        self.assertEqual(sorted(started), ["/context", "doctor"])

    def test_it_says_why_a_check_was_not_used(self):
        def note(result, claude="claude"):
            return run_checks(claude, self.root, runner=lambda command, limit: result)["usage"]["note"]
        self.assertIn("command was not found", note((True, ""), claude=None))
        self.assertIn("over 30 seconds", note((False, "")))
        self.assertIn("failed with: Not logged in.", note((False, '{"is_error": true, "result": "Not logged in"}')))
        self.assertIn("nothing Usage Coach could read", note((True, '{"is_error": false, "result": "A new format"}')))
        for damaged in ("{", "[]", "null", '{"result": 5}'):
            self.assertIn("was not used", note((True, damaged)))
        self.assertEqual({check["status"] for check in run_checks("claude", self.root, skip=True, runner=printed).values()}, {"skipped"})

    def test_a_program_runs_from_the_folder_given(self):
        self.assertEqual(run(["/bin/pwd", "-P"], 5, self.root)[1].strip(), str(self.root.resolve()))


def session(key, at=1000):
    made = Session.__new__(Session)
    made.__dict__.update(id=key, name="app", last_at=at)
    return made


class Notes(unittest.TestCase):
    def setUp(self):
        self.checks = {key: {"tool": CHECKS[key][0], "status": "ran", **CHECKS[key][2](text)}
                       for key, text in (("usage", USAGE), ("skills", SKILLS), ("context", CONTEXT_TEXT), ("doctor", DOCTOR))}

    def test_each_finding_goes_to_its_card(self):
        notes = tool_notes(self.checks, [], {}, [], {"overlong", "memoryHealth"})
        self.assertEqual({card: [note["tool"] for note in found] for card, found in notes["cards"].items()}, {
            CONTEXT: ["/usage", "/context", "explain-usage"], AUTOMATION: ["/usage", "/skill-doctor"], MEMORY: ["/doctor"]})
        self.assertEqual(notes["cards"][CONTEXT][0]["lines"], ["75% of usage: Start fresh when you switch tasks (run /clear)"])
        self.assertEqual(notes["cards"][AUTOMATION][1]["lines"], [
            "Never used: never-used, about 20 tokens in every chat", "Used the most tokens in the last 7 days: notes:weekly, 12.5k"])
        self.assertEqual([(note["tool"], note["lines"]) for note in notes["setup"]], [
            ("/usage", ["24% of usage: Turn off tracker when you don't need it"]),
            ("claude doctor", ["Native installation exists but ~/.local/bin is not in your PATH. Fix: Open a new terminal", "Config install method is 'unknown'"])])

    def test_pointers_show_only_when_they_are_needed(self):
        self.assertEqual(tool_notes({}, [], {}, [], set()), {"cards": {}, "setup": []})
        self.assertLessEqual({"overlong", "coldRestarts", "memoryHealth"}, {metric.id for metric in METRICS}, "the metrics that bring up a pointer exist")

    def test_insights_explains_cards_and_says_what_it_covers(self):
        facets = {"a": Facet("", "Changed the wrong page", 2000, "fully_achieved", {"misunderstood_request": 2}),
                  "b": Facet("", "Broke the build", 2000, "partially_achieved", {"buggy_code": 1, "wrong_approach": 1, "tool_failure": 3}),
                  "old": Facet("", "Out of date", 500, "not_achieved", {"misunderstood_request": 1})}
        sessions = [session("a"), session("b"), session("old"), session("none")]
        cards = tool_notes({}, sessions, facets, [("b", {"mistake": [("t", "Used npm")]}), ("a", {})], set())["cards"]
        self.assertEqual(set(cards), {PROMPTING, STEERING, PLANNING, MEMORY, RESULTS})
        self.assertNotIn(SAFETY, cards)
        self.assertLessEqual(set(cards), set(GROUPS))
        self.assertEqual({note["period"] for notes in cards.values() for note in notes}, {"Covers 2 of your 4 chats"})
        self.assertEqual(cards[PROMPTING][0]["text"], "Claude misunderstood the request in 1 of the 2 chats it covers.")
        self.assertEqual(cards[PROMPTING][0]["lines"], ["app: Changed the wrong page"])
        self.assertEqual(cards[MEMORY][0]["lines"], ["app: Broke the build"])
        self.assertEqual(cards[RESULTS][0]["text"], "Whether 2 chats reached the goal: 1 fully, 1 partly.")
        self.assertNotIn("Out of date", str(cards), "a chat that went on since then has an old note")
        self.assertEqual(misunderstood_sessions(sessions, facets), {"a"}, "not b, which had other problems, nor the old note")
        self.assertEqual(misunderstood_sessions(sessions, {}), set())


if __name__ == "__main__":
    unittest.main()
