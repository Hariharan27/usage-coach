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

from usage_coach import dora
from usage_coach.claude_tools import run_checks
from usage_coach.delivery import DELIVERY_DAYS, ClaudeWork, measure_project
from usage_coach.dora_config import RETIRED, describe, parse_answers, validate
from usage_coach.drafts import personal_target, project_targets
from usage_coach.github import GitHub
from usage_coach.goals import DORA_VERSION, METRIC_VERSION
from usage_coach.insights import Facet, find_claude, read_facets, refresh_insights
from usage_coach.jenkins import Jenkins
from usage_coach.commits import git_work
from usage_coach.logs import Session, git_checkout, has_claude_md, is_real_project, read_sessions
from usage_coach.metrics import Analysis, analyse
from usage_coach.redact import snippet
from usage_coach.report import HELPER, findings_for, helper_data, open_page, parse_advice, render_page, report_data
from usage_coach.review import REVIEW_VERSION, Chat, chats_from, pages, parse_reviews, print_page
from usage_coach.setup import Setup, read_setup
from usage_coach.store import CoachError, Store, claude_dir
from usage_coach.tool_notes import misunderstood_sessions, tool_notes

# Raise this when the first-run notice covers more, so people are asked again.
NOTICE_VERSION = 9  # 8: says that the start of Claude's replies is read too. 9: the four quick checks
# /usage-coach:dora has a notice of its own; raise this when it covers more.
DORA_NOTICE_VERSION = 2  # 2: Jenkins and GitHub Actions
DORA_WORK = "dora-work"
DORA_SNAPSHOTS = "dora-snapshots"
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
        self.store.remove_folder(DORA_WORK)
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
        checks = self._checks(bool(excluded))
        for session in sessions:  # which copy of a repository each chat changed, for A1's parallel edits; and R1's commits
            session.checkout, session.repo = git_checkout(session.project) if session.project else (None, None)
            session.git_work = git_work(session.work)
        # Working files never hold a secret, or more of a message than the coach needs.
        for turn in (turn for session in sessions for turn in session.turns):
            turn.text, turn.before = snippet(turn.text, KEEP_CHARACTERS), snippet(turn.before, KEEP_CHARACTERS)
        folders = dict.fromkeys(session.project for session in sessions if is_real_project(session.project))
        projects = [{"folder": folder, "name": Path(folder).name.strip(), "covered": has_claude_md(folder)}
                    for folder in folders]
        self.store.write_json("work/run.json", {
            "days": days, "until": until, "project": wanted or None, "coverage": asdict(coverage), "insights": insights, "checks": checks,
            "projects": projects, "setup": read_setup(self.claude, projects, not wanted and not excluded).to_json(),
            "sessions": [session.to_json() for session in sessions],
        })
        show({
            "sessions": len(sessions), "messages": sum(len(session.turns) for session in sessions),
            "projects": list(dict.fromkeys(session.name for session in sessions)), "insights": insights["note"],
            "checks": [check["note"] for check in checks.values()], "coverage": asdict(coverage),
            "pagesToReview": len(pages(chats_from(sessions), self._reviews())),
        })

    def _insights(self, sessions: list[Session], some_excluded: bool) -> dict[str, str]:
        if self.options.no_insights:
            return {"status": "skipped", "note": "/insights was skipped. This report comes from the logs alone."}
        if some_excluded and not self.options.insights_anyway:
            return {"status": "skipped", "note": "/insights was skipped because it reads every project, including the ones you left out."}
        # The newest session is usually the one running this command, so it can't be covered yet.
        others = sorted(sessions, key=lambda session: session.last_at)[:-1]
        return refresh_insights(self.claude / "usage-data", max(session.turns[0].at for session in others), find_claude())

    def _checks(self, some_excluded: bool) -> dict[str, dict[str, Any]]:
        # They run from the coach's own folder, so no project's settings are read.
        return run_checks(find_claude(), self.store.root, some_excluded and not self.options.insights_anyway, self.options.no_checks)

    def _reviews(self) -> dict[str, dict[str, Any]]:
        """Claude's notes on each chat. They hold record IDs, never the messages, and belong to one version of the guide."""
        saved = self.store.read_json("reviews.json", {})
        return saved["chats"] if saved.get("version") == REVIEW_VERSION else {}

    def _context(self) -> Context:
        run = self.store.read_json("work/run.json")
        if not run:
            raise CoachError('There is no run in progress. Start with "collect".')
        use_facets = run["insights"]["status"] in ("ran", "recent", "saved")
        return Context(run, chats_from([Session.from_json(data) for data in run["sessions"]]), self._reviews(),
                       read_facets(self.claude / "usage-data") if use_facets else {})

    def guide(self) -> None:
        show((ROOT / "skills" / "usage-coach" / "reference" / "review-guide.md").read_text(encoding="utf-8"))

    def chats(self) -> None:
        context = self._context()
        waiting = pages(context.chats, context.reviews)
        if not waiting:
            return show("All chats are reviewed.")
        known = {chat.key: context.reviews[chat.key] for chat in context.chats if chat.key in context.reviews}
        show(f"Pages left after this one: {len(waiting) - 1}\n\n{print_page(waiting[0], known)}")

    def review(self) -> None:
        context = self._context()
        waiting = pages(context.chats, context.reviews)
        if not waiting:
            return show("All chats are reviewed.")
        context.reviews.update(parse_reviews(read_input(), waiting[0]))
        self.store.write_json("reviews.json", {"version": REVIEW_VERSION, "chats": context.reviews})
        show(f"Saved. Pages left: {len(waiting) - 1}")

    def _analysis(self, context: Context) -> Analysis:
        if pages(context.chats, context.reviews):
            raise CoachError('Some chats are not reviewed yet. Run "chats" first.')
        previous = {} if context.run["project"] else self._previous_month(local_date(context.run["until"])[:7])
        return analyse(context.chats, context.reviews, context.run["projects"], previous, Setup(**context.run["setup"]),
                       misunderstood_sessions([chat.session for chat in context.chats], context.facets))

    def _previous_month(self, month: str) -> dict[str, Any]:
        """The newest earlier month, if it used the same definitions."""
        names = [name for name in self.store.names("snapshots") if name < f"{month}.json"]
        snapshot = self.store.read_json(f"snapshots/{names[-1]}") if names else {}
        same = snapshot.get("metricVersion") == METRIC_VERSION and snapshot.get("review") == REVIEW_VERSION
        return snapshot["metrics"] if same else {}

    @staticmethod
    def _guide() -> dict[str, Any]:
        return json.loads((ROOT / "data" / "feature-guide.json").read_text(encoding="utf-8"))

    @staticmethod
    def _notes(context: Context, analysis: Analysis) -> dict[str, Any]:
        """What Claude Code's own tools add to each card. Made from the finished analysis, so it can't change a level."""
        reviews = [(chat.session.id, context.reviews[chat.key]) for chat in context.chats]
        return tool_notes(context.run.get("checks", {}), list(dict.fromkeys(chat.session for chat in context.chats)), context.facets, reviews,
                          {result.metric.id for result in analysis.results if result.needs_work})

    def _findings(self, context: Context, analysis: Analysis) -> list[dict[str, Any]]:
        return findings_for(analysis, self._guide(), {
            "memoryCoverage": project_targets(context.run["projects"], context.chats, context.reviews),
            "repeatedInstructions": [personal_target(analysis.rules)],
        }, self._notes(context, analysis)["cards"])

    def findings(self) -> None:
        context = self._context()
        show(self._findings(context, self._analysis(context)))

    def report(self) -> None:
        context = self._context()
        run, analysis = context.run, self._analysis(context)
        findings = self._findings(context, analysis)
        advice = parse_advice(read_input(), findings) if findings else {}
        created = int(time.time() * 1000)
        guide = self._guide()
        data = report_data(analysis, advice, guide, run, created, self._notes(context, analysis))
        page = render_page((ROOT / "assets" / "report.html").read_text(encoding="utf-8"), data)
        # The guide page sits next to the report, so the report's links to it work from disk.
        helper = render_page((ROOT / "assets" / "helper.html").read_text(encoding="utf-8"), helper_data(guide))
        self.store.write(f"reports/{HELPER}", helper)
        path = self.store.write(f"reports/usage-coach-{local_date(created)}{'-project' if run['project'] else ''}.html", page)
        if not run["project"]:
            month = local_date(run["until"])[:7]
            self.store.write_json(f"snapshots/{month}.json", {
                "month": month, "metricVersion": METRIC_VERSION, "review": REVIEW_VERSION, "totals": analysis.totals,
                "metrics": {result.metric.id: {"value": result.value, "nextValue": result.goal["nextValue"]} for result in analysis.results if result.goal["enough"]},
            })
        self.store.remove_folder("work")
        if not self.options.no_open:
            open_page(path)
        show({
            "report": str(path), "guide": str(path.with_name(HELPER)), "top": [result.metric.name for result in analysis.ranked[:3]],
            "metrics": [{"name": result.metric.name, **{key: result.goal[key] for key in ("now", "next", "target")}} for result in analysis.results],
        })


    # ---------- /usage-coach:dora ----------

    @property
    def dora_accepted(self) -> bool:
        return bool(self.config.get("doraAccepted")) and self.config.get("doraNotice") == DORA_NOTICE_VERSION

    def _dora_saved(self) -> dict[str, Any]:
        saved = self.store.read_json("dora.json", {})
        return saved.get("projects", {}) if isinstance(saved, dict) else {}

    def dora_status(self) -> None:
        show({"accepted": self.dora_accepted, "saved": [{"name": entry.get("name"), "setup": describe(entry["setup"])}
                                                        for entry in self._dora_saved().values() if entry.get("setup")]})

    def dora_accept(self) -> None:
        self.store.write_json("config.json", {**self.config, "doraAccepted": datetime.now().astimezone().isoformat(), "doraNotice": DORA_NOTICE_VERSION})
        show("Accepted. The DORA check can read git and GitHub now.")

    def dora_projects(self) -> None:
        if not self.dora_accepted:
            raise CoachError("Show the DORA notice and get a yes before reading git.")
        until = int(time.time() * 1000)
        excluded = {name.lower() for name in self.config["excluded"]}
        sessions, _ = read_sessions(self.claude / "projects", until - DELIVERY_DAYS * DAY_MS, until,
                                    lambda session: session.name.lower() not in excluded)
        folders = dict.fromkeys(session.project for session in sessions if session.project and is_real_project(session.project))
        repos = dora.repositories(folders)
        # What Claude did in each repository, for the split into your releases with and without Claude. It names files, so it
        # stays in the private working folder and is removed with the report.
        work = dora.claude_work(sessions, repos)
        projects = dora.describe_projects(repos, self._dora_saved(), until, work=work)
        self.store.write_json(f"{DORA_WORK}/claude-work.json", {path: found.to_json() for path, found in work.items()})
        self.store.write_json(f"{DORA_WORK}/projects.json", {"until": until, "projects": projects})
        if not projects:
            raise CoachError(f"No git project was found in your Claude Code chats of the last {DELIVERY_DAYS} days.")
        show({"projects": projects})

    def _dora_project(self, name: str) -> dict[str, Any]:
        listed = self.store.read_json(f"{DORA_WORK}/projects.json")
        if not listed:
            raise CoachError('There is no project list yet. Run "dora-projects" first.')
        found = [project for project in listed["projects"] if project["name"].lower() == name.strip().lower()]
        if not found:
            raise CoachError(f'"{name}" is not one of the projects: {", ".join(project["name"] for project in listed["projects"])}.')
        return found[0]

    def dora_setup(self) -> None:
        if not self.name:
            raise CoachError("Name the project to set up.")
        project = self._dora_project(self.name)
        setup = validate(parse_answers(read_input()), project.get("mainBranch"))
        saved = self.store.read_json("dora.json", {}) or {}
        projects = saved.get("projects", {}) if isinstance(saved, dict) else {}
        projects[project["path"]] = {"name": project["name"], "setup": setup, "saved": datetime.now().astimezone().isoformat()}
        self.store.write_json("dora.json", {"version": 1, "projects": projects})
        show({"project": project["name"], "setup": describe(setup)})

    def _drop_retired_answers(self) -> None:
        """Removes answers no longer used (such as "restore") from the saved setups once a report has said so."""
        saved = self.store.read_json("dora.json", {}) or {}
        projects = saved.get("projects", {}) if isinstance(saved, dict) else {}
        changed = False
        for entry in projects.values():
            setup = entry.get("setup") if isinstance(entry, dict) else None
            if isinstance(setup, dict) and any(key in setup for key in RETIRED):
                entry["setup"] = {key: value for key, value in setup.items() if key not in RETIRED}
                changed = True
        if changed:
            self.store.write_json("dora.json", {**saved, "projects": projects})

    def dora_report(self) -> None:
        if not self.dora_accepted:
            raise CoachError("Show the DORA notice and get a yes before reading git.")
        listed = self.store.read_json(f"{DORA_WORK}/projects.json")
        if not listed:
            raise CoachError('There is no project list yet. Run "dora-projects" first.')
        saved = self._dora_saved()
        names = [name.strip() for name in " ".join(self.options.names).split(",") if name.strip()]
        chosen = [self._dora_project(name) for name in names] if names else [project for project in listed["projects"] if project["path"] in saved]
        if not chosen:
            raise CoachError('No project has answers yet. Ask the questions, then run "dora-setup <project>".')
        missing = [project["name"] for project in chosen if project["path"] not in saved]
        if missing:
            raise CoachError(f'Ask the questions for {", ".join(missing)} first, then run "dora-setup <project>".')
        until = int(time.time() * 1000)
        month = local_date(until)[:7]
        snapshots = [snapshot for snapshot in (self.store.read_json(f"{DORA_SNAPSHOTS}/{name}") for name in self.store.names(DORA_SNAPSHOTS)
                                               if name < f"{month}.json") if snapshot.get("version") == DORA_VERSION]
        hub, jenkins = GitHub(), Jenkins()
        work = self.store.read_json(f"{DORA_WORK}/claude-work.json", {}) or {}
        sections = [dora.section(project["path"], project["name"],
                                 measure_project(project["path"], saved[project["path"]]["setup"], until, hub=hub,
                                                 work=ClaudeWork.from_json(work.get(project["path"])), jenkins=jenkins),
                                 self._guide(), snapshots) for project in chosen]
        data = dora.report_data(sections, until)
        page = render_page((ROOT / "assets" / "dora.html").read_text(encoding="utf-8"), data)
        path = self.store.write(f"reports/dora-{local_date(until)}.html", page)
        this_month = self.store.read_json(f"{DORA_SNAPSHOTS}/{month}.json", {}) or {}
        kept = this_month.get("projects", {}) if this_month.get("version") == DORA_VERSION else {}
        kept.update({project["path"]: part["snapshot"] for project, part in zip(chosen, sections) if "snapshot" in part})
        self.store.write_json(f"{DORA_SNAPSHOTS}/{month}.json", {"month": month, "version": DORA_VERSION, "projects": kept})
        self._drop_retired_answers()
        self.store.remove_folder(DORA_WORK)
        if not self.options.no_open:
            open_page(path)
        show({"report": str(path), "projects": [
            {"name": part["name"], "skipped": part["skipped"]} if "skipped" in part else
            {"name": part["name"], "level": part["card"]["level"], "rule": part["rule"], "evidence": part["evidence"], "notes": part["notes"],
             "withAndWithoutClaude": part["compared"] or part["youNote"] or "Not enough of your own releases yet to compare.",
             "metrics": [{"name": metric["name"], "now": metric["now"], "next": metric["nextShown"], "target": metric["target"]} for metric in part["metrics"]]}
            for part in sections]})


@dataclass
class Context:
    """The run in progress, with everything saved about it."""
    run: dict[str, Any]
    chats: list[Chat]
    reviews: dict[str, dict[str, Any]]
    facets: dict[str, Facet]


STEPS = ("status", "accept", "collect", "guide", "chats", "review", "findings", "report", "exclude", "include", "cancel",
         "dora-status", "dora-accept", "dora-projects", "dora-setup", "dora-report")


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise CoachError(message)


def main() -> int:
    # The logs are UTF-8 on every system, but the terminal may not be.
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    parser = Parser(prog="usage-coach", allow_abbrev=False)
    parser.add_argument("step", choices=STEPS)
    parser.add_argument("names", nargs="*", help="the project, for exclude, include, dora-setup and dora-report")
    parser.add_argument("--data", help="where reports and settings are kept")
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--project", help="only this project")
    for flag in ("--no-insights", "--insights-anyway", "--no-checks", "--no-open"):
        parser.add_argument(flag, action="store_true")
    try:
        options = parser.parse_intermixed_args()
        getattr(Coach(options), options.step.replace("-", "_"))()
        return 0
    except CoachError as error:
        print(error, file=sys.stderr)
    except Exception as error:  # the person should see one clear line, not a stack trace
        print(f"Unexpected problem: {type(error).__name__}: {error}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
