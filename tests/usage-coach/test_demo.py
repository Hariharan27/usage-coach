"""The offline demo: its building blocks, and the full report it makes for the demo persona."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from helpers import REPO

sys.path.insert(0, str(REPO / "tools"))

from demo_builder import DAY_MS, HOUR_MS, MINUTE_MS, ChatLog, GitRepo  # noqa: E402
from demo_offline_report import DemoError, run_demo  # noqa: E402
from demo_persona import ADVICE, DRAFTS  # noqa: E402
from usage_coach.goals import CARDS, METRICS  # noqa: E402
from usage_coach.report import LIMITS, MAX_STEPS  # noqa: E402

NOW = int(time.time() * 1000)
HAS_GIT = shutil.which("git") is not None


def usage(log: ChatLog) -> list[dict]:
    return [record["message"]["usage"] for record in log.records if "requestId" in record]


class ChatLogs(unittest.TestCase):
    def setUp(self) -> None:
        self.log = ChatLog("s1", Path("/work/app"), NOW - DAY_MS, "claude-sonnet-5-5")

    def test_review_lines_number_each_message_from_the_first(self):
        (self.log.say("fix it", notes=[("prompt", "No file was named.")])
         .say("still wrong", correction="vague", rule="Use pnpm, not npm", mistake="Used npm")
         .say("do a, b and c", bundled=True, routine="Lint, test, push")
         .reviewed("Fix a bug", "basic", "practicing", "demanding", "no", "no", restart="no"))
        self.assertEqual(self.log.review_lines(4, 20), [
            "# 4", "about: Fix a bug", "prompting: basic", "steering: practicing", "work: demanding", "example: none",
            "restart: no", "task 20: goal no, done no", "note 20 prompt: No file was named.", "correction 21: vague", "rule 21: Use pnpm, not npm", "mistake 21: Used npm",
            "bundled 22", "routine 22: Lint, test, push"])

    def test_a_chat_without_a_review_is_refused(self):
        with self.assertRaises(ValueError):
            self.log.say("hello").review_lines(1, 1)

    def test_a_message_that_reads_as_a_command_is_refused(self):
        with self.assertRaises(ValueError):
            self.log.say("/clear")

    def test_requests_read_the_cache_until_a_long_break_or_a_model_change(self):
        self.log.say("first").read("a.py").say("second").wait(61).say("after lunch", wait=0).use_model("claude-opus-5-5").say("bigger model")
        first, second, cold, switched = usage(self.log)
        self.assertGreater(first["cache_read_input_tokens"], first["cache_creation_input_tokens"])
        self.assertGreater(second["cache_read_input_tokens"], second["cache_creation_input_tokens"])
        self.assertEqual(cold["cache_read_input_tokens"], 0)
        self.assertEqual(switched["cache_read_input_tokens"], 0)

    def test_tool_calls_have_matching_results_and_times_move_forward(self):
        self.log.say("go").edit("a.py", failed=True).bash("pnpm test")
        calls = [part for record in self.log.records for part in record["message"].get("content", []) if isinstance(part, dict) and part.get("type") == "tool_use"]
        results = [part for record in self.log.records for part in record["message"].get("content", []) if isinstance(part, dict) and part.get("type") == "tool_result"]
        self.assertEqual([call["id"] for call in calls], [result["tool_use_id"] for result in results])
        self.assertEqual([result["is_error"] for result in results], [True, False])
        self.assertEqual(calls[0]["input"]["file_path"], "/work/app/a.py")
        stamps = [record["timestamp"] for record in self.log.records]
        self.assertEqual(stamps, sorted(stamps))
        self.assertEqual(len({record["uuid"] for record in self.log.records}), len(self.log.records))

    def test_permission_mode_and_entrypoint_are_written_on_the_records(self):
        log = ChatLog("s2", Path("/w"), NOW - DAY_MS, "m", mode="plan", entrypoint="sdk-cli").say("plan it").set_mode(None).say("go")
        typed = [record for record in log.records if record.get("origin")]
        self.assertEqual([record.get("permissionMode") for record in typed], ["plan", None])
        self.assertTrue(all(record["entrypoint"] == "sdk-cli" for record in log.records))

    def test_saved_where_claude_code_keeps_logs(self):
        with tempfile.TemporaryDirectory() as folder:
            path = self.log.say("hello").save(Path(folder))
            self.assertEqual(path.name, "s1.jsonl")
            self.assertEqual(path.parent.parent, Path(folder) / "projects")
            self.assertEqual(len(path.read_text(encoding="utf-8").splitlines()), len(self.log.records))


@unittest.skipUnless(HAS_GIT, "git is not installed")
class GitHistories(unittest.TestCase):
    def test_merges_and_direct_commits_keep_the_dates_given(self):
        with tempfile.TemporaryDirectory() as folder:
            repo = GitRepo(Path(folder) / "repo", Path(folder))
            (Path(folder) / "repo").mkdir()
            (Path(folder) / "repo" / "README.md").write_text("x", encoding="utf-8")
            start = NOW - 10 * DAY_MS
            repo.init(start).feature("feat", start + DAY_MS, start + 2 * DAY_MS).direct("Hotfix: x", start + 2 * DAY_MS + HOUR_MS)
            lines = repo.git("log", "--first-parent", "--format=%H|%P|%ct|%s", "main").splitlines()
            hotfix, merge, initial = (line.split("|") for line in lines)
            self.assertEqual(int(hotfix[2]), (start + 2 * DAY_MS + HOUR_MS) // 1000)
            self.assertEqual(len(merge[1].split()), 2)
            self.assertEqual(int(merge[2]), (start + 2 * DAY_MS) // 1000)
            self.assertEqual(initial[3], "Initial commit")
            branch_start = repo.git("log", "--format=%at", f"{merge[0]}^2", f"^{merge[0]}^1").split()
            self.assertEqual(min(map(int, branch_start)), (start + DAY_MS) // 1000)

    def test_a_branch_must_start_before_it_is_merged(self):
        with tempfile.TemporaryDirectory() as folder:
            repo = GitRepo(Path(folder) / "repo", Path(folder)).init(NOW - DAY_MS)
            with self.assertRaises(ValueError):
                repo.feature("late", NOW, NOW - MINUTE_MS)


class Advice(unittest.TestCase):
    def test_every_metric_has_advice_the_report_accepts(self):
        self.assertEqual(set(ADVICE), {metric.id for metric in METRICS})
        for name, advice in ADVICE.items():
            with self.subTest(name):
                self.assertLessEqual(len(advice["tip"]), LIMITS["tip"])
                self.assertLessEqual(len(advice["detail"]), LIMITS["detail"])
                self.assertTrue(2 <= len(advice["steps"]) <= MAX_STEPS)
                self.assertTrue(all(len(step) <= LIMITS["step"] for step in advice["steps"]))

    def test_drafts_cover_the_projects_without_a_claude_md_and_the_personal_file(self):
        self.assertEqual(set(DRAFTS), {"shop-api", "billing-service", "all your projects"})


@unittest.skipUnless(HAS_GIT, "git is not installed")
class FullDemo(unittest.TestCase):
    """Runs the whole demo once, offline, and checks the report it makes."""

    @classmethod
    def setUpClass(cls) -> None:
        # The coach skips projects in temporary folders, so the demo runs in a folder of its own under the repository.
        cls.output = Path(tempfile.mkdtemp(prefix=".demo-test-", dir=REPO))
        cls.result = run_demo(cls.output)
        page = Path(cls.result["report"]).read_text(encoding="utf-8")
        cls.data = json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', page, re.DOTALL)[1])
        cls.page = page

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.output, ignore_errors=True)

    def test_every_metric_has_enough_data(self):
        thin = [metric["name"] for metric in self.result["metrics"] if metric["now"] == "Not enough data yet"]
        self.assertEqual(thin, [])
        self.assertEqual(len(self.result["metrics"]), len(METRICS))

    def test_every_card_has_its_planned_level(self):
        levels = {card["id"]: card["level"] for card in self.data["cards"]}
        self.assertEqual(levels, {
            "prompting": "Practicing", "steering": "Practicing", "planning": "Basic", "context": "Practicing", "memory": "Basic",
            "automation": "Practicing", "results": "Advanced", "safety": "Practicing", "delivery": "Practicing"})
        self.assertEqual(len(levels), len(CARDS))

    def test_safety_comes_first(self):
        self.assertEqual(self.result["top"][:2], ["Skip-permissions mode", "Secret files touched"])

    def test_the_report_and_its_guide_are_next_to_each_other(self):
        self.assertTrue(Path(self.result["guide"]).is_file())
        self.assertEqual(Path(self.result["guide"]).parent, Path(self.result["report"]).parent)

    def test_the_throwaway_folder_is_removed_and_its_paths_are_not_shown(self):
        self.assertFalse((self.output / "work-demo").exists())
        self.assertNotIn(str(self.output / "work-demo"), self.page)

    def test_a_second_run_into_the_same_folder_with_kept_files_is_refused(self):
        (self.output / "work-demo").mkdir()
        try:
            with self.assertRaises(DemoError):
                run_demo(self.output)
        finally:
            (self.output / "work-demo").rmdir()

    def test_a_temporary_output_folder_is_refused(self):
        with tempfile.TemporaryDirectory() as folder, self.assertRaises(DemoError):
            run_demo(Path(folder))


class CommandLine(unittest.TestCase):
    def test_help(self):
        done = subprocess.run([sys.executable, str(REPO / "tools" / "demo_offline_report.py"), "--help"], capture_output=True, encoding="utf-8", check=False)
        self.assertEqual(done.returncode, 0)
        self.assertIn("offline", done.stdout)


if __name__ == "__main__":
    unittest.main()
