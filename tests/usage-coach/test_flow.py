"""The whole coach, from logs to report, through its real command line."""
from __future__ import annotations

import ast
import json
import re
import shutil
import subprocess
import sys
import time
import unittest

from helpers import DAY, MINUTE, PLUGIN, REPO, SandboxCase, cli, fake_claude, human, native_claude, reply, tool, write_log

from usage_coach.goals import DORA_METRICS, GROUPS, METRICS

SECRET = "hunter2-very-secret"


def review(text):
    """Stands in for Claude: every chat started without its goal, was corrected once, clearly, and ended with the same rule."""
    blocks = []
    for number, messages in re.findall(r"^# Chat (\d+)(.*?)(?=^# Chat|\Z)", text, re.MULTILINE | re.DOTALL):
        first, *_, last = re.findall(r"^(\d+)(?: \([^)]*\))*:", messages, re.MULTILINE)
        later_part = re.match(r", part (\d+) of", messages) and not messages.startswith(", part 1 of")
        blocks += [f"# {number}", "about: Fix a bug", "prompting: basic", "steering: advanced", "work: demanding", f"note {first} prompt: The wrong bug was fixed",
                   f"rule {last}: Keep it short", *([] if later_part else [f"task {first}: goal no, done yes"]), "restart: none", f"correction {last}: clear"]
    return "\n".join(blocks)


class Flow(SandboxCase):
    def setUp(self):
        super().setUp()
        now = int(time.time() * 1000)
        for i in range(6):
            at = now - (i + 1) * DAY
            write_log(self.root / "claude" / "projects", f"s{i}", [
                human(at, f"Fix bug {i}, password: {SECRET}"), *tool(at + MINUTE // 3, "Grep", pattern="bug"), *tool(at + MINUTE // 2, "Read", file_path="/work/app/a.py"),
                reply(at + MINUTE, "Fixed </script>"),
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
            for candidate in finding["candidates"][:1] if finding["rewritePrompts"] else []:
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
        # Every task was corrected once: 10 per 10 tasks.
        self.assertEqual({finding["id"] for finding in findings},
                         {"goalStated", "contextGiven", "correctionsPerSession", "repeatedInstructions", "powerFeatures"},
                         "no headless run in the sample: A4 has no level, so it is no finding")
        data = self.root / "data"
        page = (data / "reports" / report["report"].rsplit("/", 1)[1]).read_text(encoding="utf-8")
        self.assertNotIn(SECRET, page)
        shown = json.loads(re.search(r'id="data">(.*?)</script>', page, re.DOTALL)[1])
        self.assertEqual(len(shown["metrics"]), len(METRICS))
        self.assertEqual(shown["helper"], "usage-coach-guide.html")
        self.assertEqual(shown["groups"], list(GROUPS), "the page shows all 8 cards in order")
        self.assertEqual([group for group in shown["groups"] if any(m["group"] == group for m in shown["metrics"])],
                         list(dict.fromkeys(m["group"] for m in shown["metrics"])), "metrics follow the card order")
        self.assertEqual([card["name"] for card in shown["cards"]], list(GROUPS))
        statuses = {card["name"]: card["status"] for card in shown["cards"]}
        self.assertNotIn("notMeasured", statuses.values(), "every card has its sub-parameters now")
        self.assertNotIn("Delivery (DORA)", statuses, "DORA has its own command, /usage-coach:dora")
        self.assertTrue(all(card["level"] in (None, "Basic", "Practicing", "Advanced") for card in shown["cards"]))
        guide_page = data / "reports" / shown["helper"]
        self.assertEqual(report["guide"].rsplit("/", 1)[1], guide_page.name)
        guide_text = guide_page.read_text(encoding="utf-8")
        explained = json.loads(re.search(r'id="data">(.*?)</script>', guide_text, re.DOTALL)[1])
        self.assertEqual([m["id"] for m in explained["metrics"]], [m["id"] for m in shown["metrics"]], "every metric in the report has a card")
        self.assertNotRegex(guide_text, f"{SECRET}|Fix bug|Keep it short|/work/app", "the guide page holds nothing about the person")
        self.assertEqual(next(m["now"] for m in shown["metrics"] if m["id"] == "repeatedInstructions"), "100%")
        repeated = next(m for m in shown["metrics"] if m["id"] == "repeatedInstructions")
        self.assertEqual((repeated["next"], repeated["target"]), ("55% or less", "10% or less"))
        self.assertEqual(next(m["examples"][0]["happened"] for m in shown["metrics"] if m["id"] == "goalStated"),
                         "This request started a task without saying the outcome it was for. You then corrected Claude 1 time on this task.")
        [draft] = next(m["drafts"] for m in shown["metrics"] if m["id"] == "repeatedInstructions")
        self.assertEqual(draft, {"label": "all your projects", "path": str(self.root / "claude" / "CLAUDE.md"), "exists": False, "inGit": False, "text": "# Rules\n- Keep it short"})
        self.assertFalse((self.root / "claude" / "CLAUDE.md").exists(), "a draft is only a suggestion")
        # The page reads these by name.
        self.assertEqual(set(shown["coverage"]), {"files", "unreadableFiles", "unreadableLines", "copiedTurns"})
        self.assertFalse((data / "work").exists(), "working files are removed")
        [snapshot] = (data / "snapshots").iterdir()
        self.assertNotRegex(snapshot.read_text(encoding="utf-8"), "Fix|short|app", "snapshots hold numbers only")
        self.assertNotRegex((data / "reviews.json").read_text(encoding="utf-8"), f"{SECRET}|Fix bug|other one", "reviews hold no message text")

    def test_safety_problems_reach_the_top_of_the_report(self):
        (self.root / "claude" / "settings.json").write_text('{"permissions": {"allow": ["Bash(*)"]}}', encoding="utf-8")
        at = int(time.time() * 1000) - DAY // 2
        write_log(self.root / "claude" / "projects", "risky", [human(at, "Fix the login", permissionMode="bypassPermissions"), *tool(at + MINUTE, "Bash", command="cat .env", said=f"API_KEY={SECRET}"),
                                                         human(at + 2 * MINUTE, "Thanks")])
        self.step("accept")
        _, _, report = self.run_all("--no-insights")
        self.assertEqual(report["top"], ["Skip-permissions mode", "Risky allow rules", "Secret files touched"])
        self.assertEqual({metric["name"]: metric["now"] for metric in report["metrics"]}["Risky allow rules"], "1 rule")
        page = (self.root / "data" / "reports" / report["report"].rsplit("/", 1)[1]).read_text(encoding="utf-8")
        self.assertIn("API_KEY", page, "the secret is named")
        self.assertNotIn(SECRET, page, "but its value is never shown")

    def test_running_again_needs_no_new_review(self):
        self.step("accept")
        _, _, first = self.run_all("--no-insights")
        collected, _, second = self.run_all("--no-insights")
        self.assertEqual(collected["pagesToReview"], 0)
        self.assertEqual(first["metrics"], second["metrics"])

    def test_insights_runs_inside_the_command(self):
        self.step("accept")
        fake_claude(self.root, f"""if [ "$1" = auth ]; then echo '{{"loggedIn": true}}'; else echo "$@" >> "{self.root}/called"; echo '{{"is_error":false}}'; fi""")
        self.assertIn("Ran /insights", json.loads(self.step("collect"))["insights"])
        self.assertIn("-p /insights ", (self.root / "called").read_text(encoding="utf-8"))
        fake_claude(self.root, "exit 1")
        self.assertIn("logs alone", json.loads(self.step("collect"))["insights"])

    def test_saved_insights_reach_the_report_when_a_run_fails(self):
        self.step("accept")
        facets = self.root / "claude" / "usage-data" / "facets"
        facets.mkdir(parents=True)
        (facets / "s1.json").write_text('{"session_id": "s1", "underlying_goal": "Ship the login", "outcome": "fully_achieved"}', encoding="utf-8")
        fake_claude(self.root, """if [ "$1" = auth ]; then echo '{"loggedIn": true}'; else echo '{"is_error":true,"api_error_status":401}'; exit 1; fi""")
        collected, _, report = self.run_all()
        self.assertRegex(collected["insights"], "could not be refreshed.*claude auth login.*Used the results saved")
        results = next(card for card in self.shown(report)["cards"] if card["name"] == "Results")
        self.assertEqual([note["text"] for note in results["tools"]], ["Whether 1 chat reached the goal: 1 fully."])

    def test_the_tools_explain_the_cards_and_never_change_a_number(self):
        self.step("accept")
        _, _, alone = self.run_all("--no-insights", "--no-checks")
        before = self.shown(alone)
        facets = self.root / "claude" / "usage-data" / "facets"
        facets.mkdir(parents=True)
        for i in range(4):
            (facets / f"s{i}.json").write_text(json.dumps({"session_id": f"s{i}", "outcome": "fully_achieved", "friction_counts": {"misunderstood_request": 1},
                                                           "friction_detail": f"Fixed the wrong bug, password: {SECRET}"}), encoding="utf-8")
        fake_claude(self.root, native_claude(self.root))
        shutil.rmtree(self.root / "data" / "snapshots")
        (self.root / "data" / "reviews.json").unlink()  # reviewed again, with the tools' results at hand
        collected, findings, report = self.run_all()
        self.assertEqual(collected["checks"], [f"Ran {name} for this report." for name in ("/usage", "/skill-doctor", "/context", "claude doctor")])
        after = self.shown(report)
        self.assertEqual(before["metrics"], after["metrics"], "every number, level and example is the same")
        self.assertEqual([{**card, "tools": []} for card in after["cards"]], [{**card, "tools": []} for card in before["cards"]])
        self.assertEqual(before["cards"][0]["tools"], [])
        [prompting] = after["cards"][0]["tools"]
        self.assertEqual((prompting["period"], prompting["text"]), ("Covers 4 of your 6 chats", "Claude misunderstood the request in 4 of the 4 chats it covers."))
        self.assertIn("wrong bug", prompting["lines"][0])
        self.assertNotIn(SECRET, json.dumps([after, findings]), "a secret in a note is hidden")
        self.assertEqual([note["tool"] for note in after["setup"]], ["/usage", "claude doctor"])
        self.assertIn("/insights", [note["tool"] for note in next(f for f in findings if f["id"] == "goalStated")["alsoSeen"]])

    def test_the_report_is_made_when_every_tool_fails(self):
        self.step("accept")
        for body in ("exit 1", "echo '{}'", "echo '{\"is_error\": true, \"result\": \"Not logged in\"}'", "echo 'A new format'"):
            with self.subTest(body):
                fake_claude(self.root, body)
                collected, _, report = self.run_all()
                self.assertEqual(sum("was not used" in note for note in collected["checks"]), 4)
                shown = self.shown(report)
                self.assertEqual((shown["setup"], [card["tools"] for card in shown["cards"]]), ([], [[]] * len(GROUPS)))
                self.assertEqual(len(shown["checks"]), 4, "the report says why each one is missing")

    def shown(self, report):
        page = (self.root / "data" / "reports" / report["report"].rsplit("/", 1)[1]).read_text(encoding="utf-8")
        return json.loads(re.search(r'id="data">(.*?)</script>', page, re.DOTALL)[1])

    def test_left_out_projects_are_never_read_into_a_run(self):
        self.step("accept")
        self.assertEqual(json.loads(self.step("exclude", "Other", "Project")), {"excluded": ["Other Project"]})
        fake_claude(self.root, native_claude(self.root))
        collected = json.loads(self.step("collect"))
        self.assertIn("reads every project", collected["insights"])
        self.assertEqual(["reads every project" in note for note in collected["checks"]], [True, True, False, False])
        called = (self.root / "called").read_text(encoding="utf-8")
        self.assertNotRegex(called, "/insights|/usage|/skill-doctor", "a tool that reads every project is never started")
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
    def test_only_the_coach_command_is_offered(self):
        offered = sorted(path.parent.name for path in (PLUGIN / "skills").glob("*/SKILL.md"))
        self.assertEqual(offered, ["usage-coach"], "DORA is parked in parked/dora")
        self.assertNotIn("usage-coach:dora", (PLUGIN / "README.md").read_text(encoding="utf-8"))

    def test_the_skill_names_only_metrics_and_fields_that_exist(self):
        skill = (PLUGIN / "skills" / "usage-coach" / "SKILL.md").read_text(encoding="utf-8")
        ids = {metric.id for metric in METRICS}
        fields = {"alsoSeen", "rewritePrompts", "alreadyInFile", "rulesToCover", "inGit"}  # fields of a finding the skill tells Claude to read
        named = set(re.findall(r"`([a-z]+[A-Z]\w*)`", skill)) | set(re.findall(r"^# ([a-z]+[A-Z]\w*)$", skill, re.MULTILINE))
        self.assertTrue(named)
        self.assertEqual(sorted(named - ids - fields), [])

    def test_the_readme_lists_every_metric_under_its_card(self):
        readme = (PLUGIN / "README.md").read_text(encoding="utf-8")
        for group in GROUPS:
            with self.subTest(group):
                [row] = [line for line in readme.splitlines() if line.startswith(f"| **{group}**")]
                for metric in (m for m in METRICS if m.group == group):
                    self.assertIn(metric.name.lower(), row.lower())
        self.assertIn(f"It looks at {len(METRICS)} things, grouped into {len(GROUPS)} cards", readme)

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

    def test_metrics_match_the_parameters_doc_and_have_a_guide_entry(self):
        """docs/parameters-9-main-43-sub.md is the doc of record: one row for each sub-parameter, in the report's order."""
        doc = (REPO / "docs" / "parameters-9-main-43-sub.md").read_text(encoding="utf-8").replace("`", "")
        rows = re.findall(r"^\| [A-Z][0-9] \| ([^|]+?) \|", doc, re.MULTILINE)
        every = (*METRICS, *DORA_METRICS)
        self.assertEqual(rows, [metric.name for metric in every], "the same names, in the same order, with Delivery last")
        guide = json.loads((PLUGIN / "data" / "feature-guide.json").read_text(encoding="utf-8"))["entries"]
        self.assertEqual(set(guide), {metric.id for metric in every})
        for metric in every:
            entry = guide[metric.id]
            self.assertTrue(all(entry[field].strip() for field in ("feature", "how", "related")), metric.id)
            self.assertTrue(entry["docs"].startswith("https://code.claude.com/docs/"), metric.id)


if __name__ == "__main__":
    unittest.main()
