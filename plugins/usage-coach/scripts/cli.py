#!/usr/bin/env python3
"""Command line used by the usage-coach skill. See the README for what it reads and writes."""
from __future__ import annotations

import sys

if sys.version_info < (3, 9):
    sys.exit("Usage Coach needs Python 3.9 or later.")
sys.dont_write_bytecode = True  # leave no extra files in the plugin folder

import argparse
import json
import time
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from usage_coach.drafts import personal_target, project_targets
from usage_coach.goals import METRIC_VERSION
from usage_coach.insights import Facet, find_claude, read_facets, refresh_insights
from usage_coach.judge import RUBRIC_VERSION, Item, batches, number_turns, parse_groups, parse_judgements, print_batch, with_instructions
from usage_coach.logs import Session, has_claude_md, is_real_project, read_sessions
from usage_coach.metrics import Analysis, analyse
from usage_coach.redact import snippet
from usage_coach.report import findings_for, open_page, parse_advice, render_page, report_data
from usage_coach.store import CoachError, Store, claude_dir

# Raise this when the first-run notice covers more, so people are asked again.
NOTICE_VERSION = 2
DAY_MS = 24 * 60 * 60 * 1000
MINIMUM_SESSIONS = 5
KEEP_CHARACTERS = 1000
ROOT = Path(__file__).resolve().parent.parent


def show(value: Any) -> None:
    print(value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=1))


def read_input() -> str:
    if sys.stdin.isatty():
        raise CoachError("Send the answer on standard input.")
    return sys.stdin.read()


def local_date(at: int) -> str:
    """YYYY-MM-DD in the person's own time zone."""
    return datetime.fromtimestamp(at / 1000).strftime("%Y-%m-%d")


class Coach:
    """One command. Each public method is a step."""

    def __init__(self, options: argparse.Namespace) -> None:
        self.options = options
        self.claude = claude_dir()
        # An unfilled placeholder means the skill was started outside a plugin.
        data = options.data if options.data and "${" not in options.data else self.claude / "usage-coach"
        self.store = Store(data)
        self.config = {"accepted": None, "excluded": [], **self.store.read_json("config.json", {})}
        self.accepted = bool(self.config["accepted"]) and self.config.get("notice") == NOTICE_VERSION
        self.name = " ".join(options.names).strip()

    def status(self) -> None:
        show({"accepted": self.accepted, "excluded": self.config["excluded"], "reportsAndSettingsFolder": str(self.store.root)})

    def accept(self) -> None:
        self.store.write_json("config.json", {**self.config, "accepted": datetime.now().astimezone().isoformat(), "notice": NOTICE_VERSION})
        show("Accepted. The coach can read the logs now.")

    def exclude(self) -> None:
        if not self.name:
            raise CoachError("Name the project to leave out.")
        self._save_excluded([*self._excluded_except(self.name), self.name])
        self.store.remove_folder("work")

    def include(self) -> None:
        self._save_excluded(self._excluded_except(self.name))

    def _excluded_except(self, name: str) -> list[str]:
        return [entry for entry in self.config["excluded"] if entry.lower() != name.lower()]

    def _save_excluded(self, excluded: list[str]) -> None:
        self.store.write_json("config.json", {**self.config, "excluded": excluded})
        show({"excluded": excluded})

    def cancel(self) -> None:
        self.store.remove_folder("work")
        show("The run was cancelled and its working files were removed.")

    def collect(self) -> None:
        if not self.accepted:
            raise CoachError("Show the first-run notice and get a yes before reading any log.")
        days = self.options.days
        if not 1 <= days <= 90:
            raise CoachError("--days must be a whole number from 1 to 90.")
        until = int(time.time() * 1000)
        wanted = (self.options.project or "").strip()
        excluded = {name.lower() for name in self.config["excluded"]}
        sessions, coverage = read_sessions(
            self.claude / "projects", until - days * DAY_MS, until,
            lambda session: session.name.lower() not in excluded and (not wanted or session.name.lower() == wanted.lower()))
        if len(sessions) < MINIMUM_SESSIONS:
            where = f' for "{wanted}"' if wanted else ""
            raise CoachError(f"Only {len(sessions)} sessions were found{where}. The coach needs at least {MINIMUM_SESSIONS} to say anything useful.")
        insights = self._insights(sessions, bool(excluded))
        # Working files never hold a secret, or more of a message than the coach needs.
        for turn in (turn for session in sessions for turn in session.turns):
            turn.text, turn.before = snippet(turn.text, KEEP_CHARACTERS), snippet(turn.before, KEEP_CHARACTERS)
        folders = dict.fromkeys(session.project for session in sessions if is_real_project(session.project))
        self.store.write_json("work/run.json", {
            "days": days, "until": until, "project": wanted or None, "coverage": asdict(coverage), "insights": insights,
            "projects": [{"folder": folder, "name": Path(folder).name.strip(), "covered": has_claude_md(folder)} for folder in folders],
            "sessions": [session.to_json() for session in sessions],
        })
        show({
            "sessions": len(sessions), "messages": sum(len(session.turns) for session in sessions),
            "projects": list(dict.fromkeys(session.name for session in sessions)), "insights": insights["note"], "coverage": asdict(coverage),
            "batchesToJudge": len(batches(number_turns(sessions), self._decisions()["turns"])),
        })

    def _insights(self, sessions: list[Session], some_excluded: bool) -> dict[str, str]:
        if self.options.no_insights:
            return {"status": "skipped", "note": "/insights was skipped. This report comes from the logs alone."}
        if some_excluded and not self.options.insights_anyway:
            return {"status": "skipped", "note": "/insights was skipped because it reads every project, including the ones you left out."}
        # The newest session is usually the one running this command, so it can't be covered yet.
        others = sorted(sessions, key=lambda session: session.last_at)[:-1]
        return refresh_insights(self.claude / "usage-data", max(session.turns[0].at for session in others), find_claude())

    def _decisions(self) -> dict[str, Any]:
        """Decisions hold labels and record IDs only, and belong to one rubric version."""
        saved = self.store.read_json("decisions.json")
        return saved if saved and saved.get("rubric") == RUBRIC_VERSION else {"rubric": RUBRIC_VERSION, "turns": {}, "groups": []}

    def _context(self) -> Context:
        run = self.store.read_json("work/run.json")
        if not run:
            raise CoachError('There is no run in progress. Start with "collect".')
        use_facets = run["insights"]["status"] in ("ran", "recent")
        return Context(run, number_turns([Session.from_json(data) for data in run["sessions"]]), self._decisions(),
                       read_facets(self.claude / "usage-data") if use_facets else {})

    def rubric(self) -> None:
        show((ROOT / "skills" / "usage-coach" / "reference" / "rubric.md").read_text(encoding="utf-8"))

    def batch(self) -> None:
        context = self._context()
        waiting = batches(context.items, context.turns)
        if not waiting:
            return show("All messages are judged.")
        show(f"Batches left after this one: {len(waiting) - 1}\n\n{print_batch(waiting[0], context.turns, context.facets)}")

    def judge(self) -> None:
        context = self._context()
        waiting = batches(context.items, context.turns)
        if not waiting:
            return show("All messages are judged.")
        context.turns.update(parse_judgements(read_input(), waiting[0], context.turns))
        self.store.write_json("decisions.json", context.decisions)
        show(f"Saved. Batches left: {len(waiting) - 1}")

    def instructions(self) -> None:
        context = self._context()
        found = with_instructions(context.items, context.turns)
        order = list(dict.fromkeys(item.session for item, _ in found))
        show("\n".join(f"#{item.number} (session {order.index(item.session) + 1}): {instruction}" for item, instruction in found)
             or 'No standing instructions were found. Send "none" to group.')

    def group(self) -> None:
        context = self._context()
        context.decisions["groups"] = parse_groups(read_input(), context.items, context.turns)
        self.store.write_json("decisions.json", context.decisions)
        show(f"Saved {len(context.decisions['groups'])} groups.")

    def _analysis(self, context: Context) -> Analysis:
        if batches(context.items, context.turns):
            raise CoachError('Some messages are not judged yet. Run "batch" first.')
        previous = {} if context.run["project"] else self._previous_month(local_date(context.run["until"])[:7])
        return analyse(context.items, context.turns, context.decisions["groups"], context.run["projects"], previous)

    def _previous_month(self, month: str) -> dict[str, Any]:
        """The newest earlier month, if it used the same definitions."""
        names = [name for name in self.store.names("snapshots") if name < f"{month}.json"]
        snapshot = self.store.read_json(f"snapshots/{names[-1]}") if names else {}
        same = snapshot.get("metricVersion") == METRIC_VERSION and snapshot.get("rubric") == RUBRIC_VERSION
        return snapshot["metrics"] if same else {}

    @staticmethod
    def _guide() -> dict[str, Any]:
        return json.loads((ROOT / "data" / "feature-guide.json").read_text(encoding="utf-8"))

    def _findings(self, context: Context, analysis: Analysis) -> list[dict[str, Any]]:
        return findings_for(analysis, self._guide(), context.facets, {
            "memoryCoverage": project_targets(context.run["projects"], context.items, context.turns),
            "repeatedInstructions": [personal_target(context.decisions["groups"], context.items)],
        })

    def findings(self) -> None:
        context = self._context()
        show(self._findings(context, self._analysis(context)))

    def report(self) -> None:
        context = self._context()
        run, analysis = context.run, self._analysis(context)
        findings = self._findings(context, analysis)
        advice = parse_advice(read_input(), findings) if findings else {}
        created = int(time.time() * 1000)
        data = report_data(analysis, advice, self._guide(), context.items, run, created)
        page = render_page((ROOT / "assets" / "report.html").read_text(encoding="utf-8"), data)
        path = self.store.write(f"reports/usage-coach-{local_date(created)}{'-project' if run['project'] else ''}.html", page)
        if not run["project"]:
            month = local_date(run["until"])[:7]
            self.store.write_json(f"snapshots/{month}.json", {
                "month": month, "metricVersion": METRIC_VERSION, "rubric": RUBRIC_VERSION, "totals": analysis.totals,
                "metrics": {result.metric.id: {"value": result.value, "nextValue": result.goal["nextValue"]} for result in analysis.results if result.goal["enough"]},
            })
        self.store.remove_folder("work")
        if not self.options.no_open:
            open_page(path)
        show({
            "report": str(path), "top": [result.metric.name for result in analysis.ranked[:3]],
            "metrics": [{"name": result.metric.name, **{key: result.goal[key] for key in ("now", "next", "target")}} for result in analysis.results],
        })


@dataclass
class Context:
    """The run in progress, with everything saved about it."""
    run: dict[str, Any]
    items: list[Item]
    decisions: dict[str, Any]
    facets: dict[str, Facet]

    @property
    def turns(self) -> dict[str, dict[str, Any]]:
        return self.decisions["turns"]


STEPS = ("status", "accept", "collect", "rubric", "batch", "judge", "instructions", "group", "findings", "report", "exclude", "include", "cancel")


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise CoachError(message)


def main() -> int:
    # The logs are UTF-8 on every system, but the terminal may not be.
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    parser = Parser(prog="usage-coach", allow_abbrev=False)
    parser.add_argument("step", choices=STEPS)
    parser.add_argument("names", nargs="*", help="the project, for exclude and include")
    parser.add_argument("--data", help="where reports and settings are kept")
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--project", help="only this project")
    for flag in ("--no-insights", "--insights-anyway", "--no-open"):
        parser.add_argument(flag, action="store_true")
    try:
        options = parser.parse_intermixed_args()
        getattr(Coach(options), options.step)()
        return 0
    except CoachError as error:
        print(error, file=sys.stderr)
    except Exception as error:  # the person should see one clear line, not a stack trace
        print(f"Unexpected problem: {type(error).__name__}: {error}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
