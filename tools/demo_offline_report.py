#!/usr/bin/env python3
"""Makes the full demo report for the made-up developer in demo_persona.py, offline and the same way every time.

    python3 tools/demo_offline_report.py demo

For development and demos only; it is not part of the plugin. It runs the coach's real command line, step by step, as
the skill does, in a throwaway Claude folder under the output folder. Where the skill would ask Claude (the review of
each chat, and the advice), it sends the answers written in demo_persona.py instead, so it needs no Claude sign-in and
uses none of your plan. It never reads your own logs, settings or CLAUDE.md.

The output folder must not be a temporary folder, because the coach skips projects there. It gets:
    demo-report.html, usage-coach-guide.html   the report and its feature guide, ready to open
    work-demo/                                  the demo person's files, only with --keep
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parent.parent
PLUGIN = REPO / "plugins" / "usage-coach"
sys.dont_write_bytecode = True
sys.path[:0] = [str(REPO / "tools"), str(PLUGIN / "scripts")]

from demo_builder import ChatLog  # noqa: E402
from demo_persona import ADVICE, DRAFTS, build  # noqa: E402
from usage_coach.logs import Session  # noqa: E402
from usage_coach.review import REVIEW_VERSION, chats_from, pages  # noqa: E402

REPORT_NAME = "demo-report.html"
GUIDE_NAME = "usage-coach-guide.html"
MAX_PAGES = 50  # a guard: the demo has a few pages, so more means something is wrong


class DemoError(Exception):
    """A step of the demo failed; the message says which and why."""


def cli(root: Path, *args: str, answer: str = "") -> str:
    """Runs one step of the coach's real command line in the demo person's folder, with nothing from the real home."""
    environment = {**os.environ, "HOME": str(root), "CLAUDE_CONFIG_DIR": str(root / "claude"), "LC_ALL": "C",
                   "PATH": f"{root / 'bin'}{os.pathsep}/usr/bin{os.pathsep}/bin"}
    done = subprocess.run([sys.executable, str(PLUGIN / "scripts" / "cli.py"), *args, "--data", str(root / "data")],
                          input=answer, capture_output=True, encoding="utf-8", env=environment, check=False)
    if done.returncode:
        raise DemoError(f"The {args[0]} step failed: {done.stderr.strip()}")
    return done.stdout


def _no_claude(root: Path) -> None:
    """A `claude` that always fails, first on the PATH, so no step can reach the real one or the person's plan."""
    path = root / "bin" / "claude"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\necho 'The offline demo never calls Claude.' >&2\nexit 1\n", encoding="utf-8")
    path.chmod(0o755)


def review_page(root: Path, logs: dict[str, ChatLog]) -> str | None:
    """The review of the next page of chats, as Claude would send it, or None when every chat is reviewed."""
    run = json.loads((root / "data" / "work" / "run.json").read_text(encoding="utf-8"))
    saved_path = root / "data" / "reviews.json"
    saved = json.loads(saved_path.read_text(encoding="utf-8")) if saved_path.exists() else {}
    reviews = saved.get("chats", {}) if saved.get("version") == REVIEW_VERSION else {}
    waiting = pages(chats_from([Session.from_json(session) for session in run["sessions"]]), reviews)
    if not waiting:
        return None
    lines: list[str] = []
    for chat in waiting[0]:
        log = logs.get(chat.session.id)
        if log is None:
            raise DemoError(f"Session {chat.session.id} is not part of the demo person")
        if chat.parts != 1:
            raise DemoError(f"Session {chat.session.id} is too long for one review page; keep demo chats shorter")
        if len(chat.items) != len(log.turns):
            raise DemoError(f"Session {chat.session.id} has {len(chat.items)} messages in the logs but {len(log.turns)} in the demo")
        lines += log.review_lines(chat.number, chat.items[0].number)
    return "\n".join(lines)


def _better_prompts(finding: dict[str, Any], logs: dict[str, ChatLog], numbers: dict[int, tuple[str, int]]) -> list[str]:
    """The better ways to write the finding's own examples, where the demo has one."""
    lines = []
    for candidate in finding["candidates"]:
        session, index = numbers.get(candidate["n"], ("", -1))
        better = logs[session].turns[index].better.get(finding["id"]) if session in logs else None
        if better and len(lines) < 3:
            lines.append(f"better {candidate['n']}: {better}")
    return lines


def advice_for(findings: list[dict[str, Any]], logs: dict[str, ChatLog], numbers: dict[int, tuple[str, int]]) -> str:
    """The advice for every finding, as Claude would send it to the report step."""
    missing = [finding["id"] for finding in findings if finding["id"] not in ADVICE]
    if missing:
        raise DemoError(f"demo_persona.ADVICE has no advice for: {', '.join(missing)}")
    lines: list[str] = []
    for finding in findings:
        advice = ADVICE[finding["id"]]
        lines += [f"# {finding['id']}", f"tip: {advice['tip']}", f"detail: {advice['detail']}", *(f"step: {step}" for step in advice["steps"])]
        lines += _better_prompts(finding, logs, numbers)
        for target in finding["drafts"]:
            text = DRAFTS.get(target["label"])
            if text is None:
                raise DemoError(f"demo_persona.DRAFTS has no draft for {target['label']}")
            lines += [f"draft {target['draft']}", text, "end draft"]
    return "\n".join(lines)


def message_numbers(root: Path) -> dict[int, tuple[str, int]]:
    """Each message number in the review, with its session and its place in that session."""
    run = json.loads((root / "data" / "work" / "run.json").read_text(encoding="utf-8"))
    return {item.number: (chat.session.id, index) for chat in chats_from([Session.from_json(data) for data in run["sessions"]])
            for index, item in enumerate(chat.items)}


def run_demo(output: Path, keep: bool = False, now: int | None = None) -> dict[str, Any]:
    """Builds the demo person under `output`, runs the coach on it, and returns the report step's result."""
    output = output.resolve()
    if any(output == Path(base).resolve() or Path(base).resolve() in output.parents for base in {tempfile.gettempdir(), "/tmp", "/private/tmp"}):
        raise DemoError(f"{output} is inside a temporary folder, where the coach skips projects. Choose another folder.")
    root = output / "work-demo"
    if root.exists():
        raise DemoError(f"{root} already exists. Remove it first.")
    output.mkdir(parents=True, exist_ok=True)
    try:
        _no_claude(root)
        logs = {log.id: log for log in build(root, now or int(time.time() * 1000))}
        cli(root, "accept")
        cli(root, "collect", "--no-insights")
        for _ in range(MAX_PAGES):
            page = review_page(root, logs)
            if page is None:
                break
            cli(root, "review", answer=page)
        else:
            raise DemoError(f"The review did not finish in {MAX_PAGES} pages")
        numbers = message_numbers(root)
        findings = json.loads(cli(root, "findings"))
        result = json.loads(cli(root, "report", "--no-open", answer=advice_for(findings, logs, numbers)))
        report, guide = Path(result["report"]), Path(result["guide"])
        # Show the paths a real person would see, not the ones of this throwaway folder.
        page = report.read_text(encoding="utf-8").replace(str(root / "claude"), "~/.claude").replace(str(root / "projects"), "~/projects")
        (output / REPORT_NAME).write_text(page, encoding="utf-8")
        shutil.copyfile(guide, output / GUIDE_NAME)
        return {**result, "report": str(output / REPORT_NAME), "guide": str(output / GUIDE_NAME)}
    finally:
        if not keep:
            shutil.rmtree(root, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("output", type=Path, help="where to put the report; not a temporary folder")
    parser.add_argument("--keep", action="store_true", help="keep the demo person's logs, projects and settings in output/work-demo")
    options = parser.parse_args()
    try:
        result = run_demo(options.output, options.keep)
    except DemoError as error:
        print(error, file=sys.stderr)
        return 1
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
