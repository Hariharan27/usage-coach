"""The whole coach, from logs to report, through its real command line."""
from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
import time
import unittest

from helpers import DAY, MINUTE, PLUGIN, REPO, SandboxCase, cli, fake_claude, human, reply, tool, write_log

from usage_coach.goals import METRICS

SECRET = "hunter2-very-secret"


def review(text):
    """Stands in for Claude: every chat started unclear, and ended with the same rule."""
    blocks = []
    for number, messages in re.findall(r"^# Chat (\d+)(.*?)(?=^# Chat|\Z)", text, re.MULTILINE | re.DOTALL):
        first, *_, last = re.findall(r"^(\d+)(?: \([^)]*\))*:", messages, re.MULTILINE)
        blocks += [f"# {number}", "about: Fix a bug", "prompting: basic", "steering: advanced", "work: demanding", f"note {first} prompt: The wrong bug was fixed", f"rule {last}: Keep it short"]
    return "\n".join(blocks)


class Flow(SandboxCase):
    def setUp(self):
        super().setUp()
        now = int(time.time() * 1000)
        for i in range(6):
            at = now - (i + 1) * DAY
            write_log(self.root / "claude" / "projects", f"s{i}", [
                human(at, f"Fix bug {i}, password: {SECRET}"), reply(at + MINUTE, "Fixed </script>"),
                human(at + 2 * MINUTE, "No, the other one. Keep it short"), reply(at + 3 * MINUTE, "Done")])

    def step(self, *args, answer=""):
        result = cli(self.root, *args, answer=answer)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def fails(self, expected, *args, answer=""):
        result = cli(self.root, *args, answer=answer)
        self.assertEqual(result.returncode, 1, args)
        self.assertRegex(result.stderr, expected)
        self.assertNotIn("Traceback", result.stderr)

    def run_all(self, *extra):
        collected = json.loads(self.step("collect", *extra))
        while not (text := self.step("chats")).startswith("All chats"):
            self.assertNotIn(SECRET, text)
            self.step("review", answer=review(text))
        findings = json.loads(self.step("findings"))
        advice = []
        for finding in findings:
            advice += [f"# {finding['id']}", "tip: Do this", "detail: This is why", "step: First", "step: Then"]
            for candidate in finding["candidates"][:1]:
                advice += [f"better {candidate['n']}: Better prompt"]
            for draft in finding["drafts"]:
                advice += [f"draft {draft['draft']}", "# Rules", "- Keep it short", "end draft"]
        return collected, findings, json.loads(self.step("report", "--no-open", answer="\n".join(advice)))

    def test_nothing_is_read_before_the_person_says_yes(self):
        self.fails("get a yes", "collect")
        self.assertFalse((self.root / "data").exists())

    def test_people_are_asked_again_when_the_notice_changes(self):
        (self.root / "data").mkdir()
        (self.root / "data" / "config.json").write_text('{"accepted": "2026-12-01", "excluded": []}', encoding="utf-8")
        self.assertFalse(json.loads(self.step("status"))["accepted"])
        self.fails("get a yes", "collect")

    def test_a_full_run_makes_a_private_report_and_cleans_up(self):
        self.step("accept")
        collected, findings, report = self.run_all("--no-insights")
        self.assertEqual(collected["sessions"], 6)
        self.assertEqual({finding["id"] for finding in findings}, {"clearPrompts", "repeatedInstructions", "powerFeatures"})
        data = self.root / "data"
        page = (data / "reports" / report["report"].rsplit("/", 1)[1]).read_text(encoding="utf-8")
        self.assertNotIn(SECRET, page)
        shown = json.loads(re.search(r'id="data">(.*?)</script>', page, re.DOTALL)[1])
        self.assertEqual(len(shown["metrics"]), len(METRICS))
        self.assertEqual(shown["helper"], "usage-coach-guide.html")
        self.assertEqual(shown["groups"], [group for group in dict.fromkeys(m["group"] for m in shown["metrics"])], "the page shows every group once")
        guide_page = data / "reports" / shown["helper"]
        self.assertEqual(report["guide"].rsplit("/", 1)[1], guide_page.name)
        guide_text = guide_page.read_text(encoding="utf-8")
        explained = json.loads(re.search(r'id="data">(.*?)</script>', guide_text, re.DOTALL)[1])
        self.assertEqual([m["id"] for m in explained["metrics"]], [m["id"] for m in shown["metrics"]], "every metric in the report has a card")
        self.assertNotRegex(guide_text, f"{SECRET}|Fix bug|Keep it short|/work/app", "the guide page holds nothing about the person")
        self.assertEqual(next(m["now"] for m in shown["metrics"] if m["id"] == "repeatedInstructions"), "In 6 of 6 chats")
        repeated = next(m for m in shown["metrics"] if m["id"] == "repeatedInstructions")
        self.assertEqual((repeated["next"], repeated["nextShown"], repeated["target"]), ("1 chat or fewer", "Reach the target", "1 chat or fewer"))
        self.assertEqual(next(m["examples"][0]["happened"] for m in shown["metrics"] if m["id"] == "clearPrompts"), "The wrong bug was fixed")
        [draft] = next(m["drafts"] for m in shown["metrics"] if m["id"] == "repeatedInstructions")
        self.assertEqual(draft, {"label": "all your projects", "path": str(self.root / "claude" / "CLAUDE.md"), "exists": False, "inGit": False, "text": "# Rules\n- Keep it short"})
        self.assertFalse((self.root / "claude" / "CLAUDE.md").exists(), "a draft is only a suggestion")
        trend = next(m for m in shown["metrics"] if m["id"] == "messagesPerChat")
        self.assertEqual((trend["now"], trend["next"], trend["trend"], trend["exact"], trend["guide"]), ("2 messages", "No target", True, True, None))
        # The page reads these by name.
        self.assertEqual(set(shown["coverage"]), {"files", "unreadableFiles", "unreadableLines", "copiedTurns"})
        self.assertFalse((data / "work").exists(), "working files are removed")
        [snapshot] = (data / "snapshots").iterdir()
        self.assertNotRegex(snapshot.read_text(encoding="utf-8"), "Fix|short|app", "snapshots hold numbers only")
        self.assertNotRegex((data / "reviews.json").read_text(encoding="utf-8"), f"{SECRET}|Fix bug|other one", "reviews hold no message text")

    def test_safety_problems_reach_the_top_of_the_report(self):
        (self.root / "claude" / "settings.json").write_text('{"permissions": {"allow": ["Bash(*)"]}}', encoding="utf-8")
        at = int(time.time() * 1000) - DAY // 2
        write_log(self.root / "claude" / "projects", "risky", [human(at, "Fix the login", permissionMode="bypassPermissions"), *tool(at + MINUTE, "Bash", command="cat .env"), human(at + 2 * MINUTE, "Thanks")])
        self.step("accept")
        _, _, report = self.run_all("--no-insights")
        self.assertEqual(report["top"], ["Skip-permissions mode", "Risky allow rules", "Secret files touched"])
        self.assertEqual({metric["name"]: metric["now"] for metric in report["metrics"]}["Risky allow rules"], "100%")

    def test_running_again_needs_no_new_review(self):
        self.step("accept")
        _, _, first = self.run_all("--no-insights")
        collected, _, second = self.run_all("--no-insights")
        self.assertEqual(collected["pagesToReview"], 0)
        self.assertEqual(first["metrics"], second["metrics"])

    def test_insights_runs_inside_the_command(self):
        self.step("accept")
        fake_claude(self.root, f"""if [ "$1" = auth ]; then echo '{{"loggedIn": true}}'; else echo "$@" > "{self.root}/called"; echo '{{"is_error":false}}'; fi""")
        self.assertIn("Ran /insights", json.loads(self.step("collect"))["insights"])
        self.assertTrue((self.root / "called").read_text(encoding="utf-8").startswith("-p /insights "))
        fake_claude(self.root, "exit 1")
        self.assertIn("logs alone", json.loads(self.step("collect"))["insights"])

    def test_left_out_projects_are_never_read_into_a_run(self):
        self.step("accept")
        self.assertEqual(json.loads(self.step("exclude", "Other", "Project")), {"excluded": ["Other Project"]})
        self.assertIn("reads every project", json.loads(self.step("collect"))["insights"])
        self.step("exclude", "APP")
        self.fails("Only 0 sessions", "collect")
        self.assertEqual(json.loads(self.step("include", "app")), {"excluded": ["Other Project"]})

    def test_one_project_only(self):
        self.step("accept")
        self.assertEqual(json.loads(self.step("collect", "--no-insights", "--project", "App"))["projects"], ["app"])
        self.fails('Only 0 sessions were found for "other"', "collect", "--project", "other")

    def test_mistakes_give_a_clear_message(self):
        self.fails("invalid choice", "run_all")
        self.fails("--nope", "collect", "--nope")
        self.fails("no run in progress", "chats")
        self.step("accept")
        self.fails("1 to 90", "collect", "--days", "0")
        self.fails("invalid int", "collect", "--days", "many")
        self.step("collect", "--no-insights")
        self.fails("not reviewed yet", "report", answer="none")
        self.fails("Nothing was saved", "review", answer="none")
        self.step("cancel")
        self.fails("no run in progress", "chats")
        self.assertIn("# How to review", self.step("guide"))


class Package(unittest.TestCase):
    def test_the_plugin_is_ready_for_the_marketplace(self):
        manifest = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        market = json.loads((REPO / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        self.assertRegex(manifest["name"], r"^[a-z0-9][a-z0-9-]{0,62}[a-z0-9]$")
        self.assertEqual([(p["name"], p["source"]) for p in market["plugins"]], [(manifest["name"], "./plugins/usage-coach")])
        for key in ("version", "description", "author"):
            self.assertTrue(manifest[key])
        self.assertGreater(len((PLUGIN / "README.md").read_text(encoding="utf-8").split()), 40)
        # What git would ship: tracked and new files, without ignored ones such as .DS_Store.
        listed = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "."], cwd=PLUGIN, capture_output=True, encoding="utf-8", check=True)
        files = [PLUGIN / name for name in listed.stdout.split("\0") if name and (PLUGIN / name).exists()]
        self.assertIn(PLUGIN / "scripts" / "cli.py", files)
        for path in files:
            with self.subTest(path.name):
                self.assertNotRegex(path.name, r"^(\.DS_Store|Thumbs\.db|desktop\.ini)$|\.pyc$")
                self.assertTrue(path.is_file() and not path.is_symlink() and path.stat().st_size < 256 * 1024)

    @unittest.skipUnless(hasattr(sys, "stdlib_module_names"), "needs Python 3.10")
    def test_no_packages_need_installing(self):
        for path in (PLUGIN / "scripts").rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                names = [alias.name for alias in node.names] if isinstance(node, ast.Import) else [node.module] if isinstance(node, ast.ImportFrom) and not node.level else []
                for name in names:
                    self.assertIn(name.split(".")[0], {*sys.stdlib_module_names, "usage_coach"}, path.name)

    def test_metrics_and_features_match_the_requirements(self):
        requirements = (REPO / "docs" / "requirements-v4.md").read_text(encoding="utf-8").replace("`", "")
        guide = json.loads((PLUGIN / "data" / "feature-guide.json").read_text(encoding="utf-8"))["entries"]
        for metric in METRICS:
            if metric.trend:
                self.assertNotIn(metric.id, guide, "a trend has nothing to fix")
                self.assertIn(f"| {metric.name} | {metric.measure} |", requirements, metric.name)
                continue
            entry = guide[metric.id]
            for text in (f"| {metric.name} | {metric.measure} |", f"| {entry['feature']} | {entry['how']} | {entry['related']} |", f"]({entry['docs']})"):
                self.assertIn(text, requirements, metric.name)


if __name__ == "__main__":
    unittest.main()
