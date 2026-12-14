#!/usr/bin/env python3
"""Runs the whole coach for one made-up person, with the real Claude, and makes their report.

    python3 tools/demo_report.py tests/usage-coach/people/developer.txt demo

For development and demos only; it is not part of the plugin. It never reads your own logs or CLAUDE.md, but it
does use your Claude plan. The output folder must not be a temporary folder, because the coach skips projects there.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(REPO / "tools"), str(REPO / "tests" / "usage-coach")]

from helpers import DAY, MINUTE, PLUGIN, cli, human, reply, request, untagged, write_log  # noqa: E402
from review_agreement import ASK, ATTEMPTS, ask_claude, load  # noqa: E402

PACKAGE = '{"scripts": {"dev": "node src/server.js", "test": "jest", "lint": "eslint src"}}'


def write_person(source: Path, root: Path) -> None:
    """The person's chats as Claude Code logs, two days apart, and a small folder for each project."""
    sessions, _, _ = load(source)
    for index, session in enumerate(sessions):
        folder = root / "projects" / session.name
        (folder / "src").mkdir(parents=True, exist_ok=True)
        (folder / ".git").mkdir(exist_ok=True)
        (folder / "package.json").write_text(PACKAGE, encoding="utf-8")
        at, records = int(time.time() * 1000) - (len(sessions) - index) * 2 * DAY, []
        for turn in session.turns:
            if turn.before:
                records += [reply(at + 4 * MINUTE, turn.before), *(request(at + 4 * MINUTE, model=model) for model in session.models)]
            if turn.interrupted:
                records.append(untagged(at + 5 * MINUTE, "[Request interrupted by user]"))
            at += 6 * MINUTE
            records.append(human(at, turn.text))
        # The last reply has no next message to carry its text, but it still says which model answered.
        records += [request(at + MINUTE, model=model) for model in session.models]
        write_log(root / "claude" / "projects", session.id, [{**record, "cwd": str(folder)} for record in records])


def step(root: Path, *args: str, answer: str = "") -> str:
    done = cli(root, *args, answer=answer)
    if done.returncode:
        raise RuntimeError(done.stderr.strip())
    return done.stdout


def ask_until_accepted(root: Path, prompt: str, name: str, *args: str) -> str:
    problem = ""
    for _ in range(ATTEMPTS):
        answer, _cost = ask_claude(prompt + problem, None)
        answer = re.sub(r"^```\w*$", "", answer, flags=re.MULTILINE)
        try:
            return step(root, name, *args, answer=answer)
        except RuntimeError as error:
            print(f"{name}: refused once. {error}")
            problem = f"\n\nYour last answer was:\n\n{answer}\n\nIt was refused. {error}"
    raise RuntimeError(f"{name} was refused {ATTEMPTS} times")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("person", type=Path)
    parser.add_argument("output", type=Path)
    options = parser.parse_args()
    root = options.output.resolve() / f"work-{options.person.stem}"
    if root.exists():
        raise SystemExit(f"{root} already exists. Remove it first.")
    try:
        write_person(options.person, root)
        step(root, "accept")
        print(step(root, "collect", "--no-insights"))
        guide = step(root, "guide")
        while not (page := step(root, "chats")).startswith("All chats"):
            ask_until_accepted(root, guide + ASK + page, "review")
        skill = (PLUGIN / "skills" / "usage-coach" / "SKILL.md").read_text(encoding="utf-8")
        rules = skill[skill.index("**4. Write the advice.**"):skill.index("**5. Finish.**")]
        prompt = f"You coach a person on their use of Claude Code. Be kind and practical.\n\n{rules}\n\nReply with what you would send to `report`, and nothing else. These are the findings:\n\n{step(root, 'findings')}"
        result = json.loads(ask_until_accepted(root, prompt, "report", "--no-open"))
        target = options.output / f"{options.person.stem}-report.html"
        page = Path(result["report"]).read_text(encoding="utf-8")
        # Show the paths a real person would see, not the ones of this throwaway folder.
        target.write_text(page.replace(f"{root}/claude", "~/.claude").replace(f"{root}/projects", "~/projects"), encoding="utf-8")
        print(json.dumps({**result, "report": str(target)}, indent=1))
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    main()
