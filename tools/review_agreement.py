#!/usr/bin/env python3
"""Reviews the same chats several times with the real Claude, and shows whether the result stays the same.

    python3 tools/review_agreement.py tests/usage-coach/people/*.txt --runs 3
    python3 tools/review_agreement.py <data folder with a run in progress>

For development only; it is not part of the plugin. It uses your own Claude plan. A source is a file with a
made-up person, or the coach's data folder after its `collect` step. Made-up people also say what is expected.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

PLUGIN = Path(__file__).resolve().parent.parent / "plugins" / "usage-coach"
sys.dont_write_bytecode = True
sys.path.insert(0, str(PLUGIN / "scripts"))

from usage_coach.goals import LEVEL, METRICS  # noqa: E402
from usage_coach.insights import find_claude  # noqa: E402
from usage_coach.logs import Session, Turn  # noqa: E402
from usage_coach.metrics import Analysis, analyse  # noqa: E402
from usage_coach.review import Chat, chats_from, pages, parse_reviews, print_page  # noqa: E402
from usage_coach.store import CoachError  # noqa: E402

ASK = "\n\nReview every chat below. Reply with the review lines only, with no other text.\n\n"
ATTEMPTS = 3
METRIC_IDS = {metric.id for metric in METRICS}


def read_person(text: str) -> tuple[list[Session], dict[str, str]]:
    """The chats of a made-up person, and what a fair review should find."""
    sessions: list[Session] = []
    expected: dict[str, str] = {}
    said, models = "", []
    for line in filter(None, map(str.strip, text.split("\n"))):
        rule = re.fullmatch(r"expect (\w+): (.+)", line)
        if rule:
            if rule[1] not in METRIC_IDS:
                raise ValueError(f"Unknown metric: {rule[1]}")
            expected[rule[1]] = rule[2]
        elif line.startswith("model "):
            models = [line[6:].strip()]
        elif line.startswith("## "):
            sessions.append(Session(f"s{len(sessions)}", line[3:], line[3:], models=models))
            said = ""
        elif line.startswith(">"):
            said = line[1:].strip()
        else:
            session = sessions[-1]
            stopped = line.startswith("! ")
            session.turns.append(Turn(f"{session.id}t{len(session.turns)}", len(sessions), line[2:] if stopped else line, said, stopped))
    return sessions, expected


def load(source: Path) -> tuple[list[Session], list[dict[str, Any]], dict[str, str]]:
    if source.is_dir():
        run = json.loads((source / "work" / "run.json").read_text(encoding="utf-8"))
        return [Session.from_json(session) for session in run["sessions"]], run["projects"], {}
    sessions, expected = read_person(source.read_text(encoding="utf-8"))
    return sessions, [], expected


def ask_claude(prompt: str, model: str | None) -> tuple[str, float]:
    # Without setting sources, the tester's own CLAUDE.md can't influence the result.
    command = [find_claude() or "claude", "-p", "--tools", "", "--setting-sources", "", "--output-format", "json", "--no-session-persistence"]
    done = subprocess.run([*command, *(["--model", model] if model else [])], input=prompt, capture_output=True, encoding="utf-8", timeout=600, check=False)
    answer = json.loads(done.stdout)
    if answer.get("is_error"):
        raise RuntimeError(answer.get("result"))
    return answer["result"], answer.get("total_cost_usd", 0)


def review_all(chats: list[Chat], model: str | None) -> tuple[dict[str, Any], float, int]:
    """One complete run, page after page, as the skill does it."""
    guide = (PLUGIN / "skills" / "usage-coach" / "reference" / "review-guide.md").read_text(encoding="utf-8")
    reviews: dict[str, Any] = {}
    total, refused = 0.0, 0
    while waiting := pages(chats, reviews):
        prompt, problem = guide + ASK + print_page(waiting[0], reviews, {}), ""
        for _ in range(ATTEMPTS):
            text, cost = ask_claude(prompt + problem, model)
            total += cost
            try:
                reviews.update(parse_reviews(re.sub(r"^```\w*$", "", text, flags=re.MULTILINE), waiting[0]))
                break
            except CoachError as error:
                refused += 1
                print(f"refused: {str(error).splitlines()[-1]}", flush=True)
                problem = f"\n\nYour last answer was:\n\n{text}\n\nIt was refused. {error}"
                last_error = error
        else:
            raise RuntimeError(str(last_error))
    return reviews, total, refused


def as_expected(wanted: str, analysis: Analysis, metric: str) -> bool:
    result = next(x for x in analysis.results if x.metric.id == metric)
    if wanted in ("yes", "no"):
        return result.needs_work == (wanted == "yes")
    return result.goal["now"] in [level.strip() for level in wanted.split("|")]


def show(name: str, runs: list[Analysis], expected: dict[str, str], cost: float, refused: int) -> bool:
    """Prints one person's results, and says whether every expectation was met in every run."""
    print(f"\n== {name}: {len(runs)} runs, ${cost:.2f} at list price, {refused} refused answers")
    good = True
    for index, metric in enumerate(METRICS):
        shown = [f"{run.results[index].goal['now']}{f' ({run.results[index].value:.2f})' if metric.kind == LEVEL else ''}" for run in runs]
        # What the person sees: a level, or whether something is a habit.
        seen = Counter(run.results[index].goal["now"] if metric.kind == LEVEL else run.results[index].needs_work for run in runs)
        verdict = "same" if len(seen) == 1 else "DIFFERENT"
        if metric.id in expected:
            met = sum(as_expected(expected[metric.id], run, metric.id) for run in runs)
            good = good and met == len(runs)
            verdict += f", expected {expected[metric.id]}: {met} of {len(runs)}"
        print(f"  {metric.name:26} {' / '.join(shown):60} {verdict}")
    for run in runs:
        print(f"  top 3: {', '.join(result.metric.name for result in run.ranked[:3])}", flush=True)
    return good


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("sources", type=Path, nargs="+")
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--model")
    parser.add_argument("--save", type=Path, help="keep the reviews in this folder. They are about real chats, so keep them out of git")
    options = parser.parse_args()
    people = {source.stem: load(source) for source in options.sources if source.suffix != ".md"}
    with ThreadPoolExecutor(4) as pool:
        jobs = {name: [pool.submit(review_all, chats_from(sessions), options.model) for _ in range(options.runs)] for name, (sessions, _, _) in people.items()}
        good = True
        for name, (sessions, projects, expected) in people.items():
            answers = []
            for job in jobs[name]:
                # One bad run must not throw away the others.
                try:
                    answers.append(job.result())
                except Exception as error:
                    good = False
                    print(f"\n{name}: a run failed. {error}", flush=True)
            if not answers:
                continue
            if options.save:
                options.save.mkdir(parents=True, exist_ok=True)
                (options.save / f"{name}.json").write_text(json.dumps([reviews for reviews, _, _ in answers], ensure_ascii=False, indent=1), encoding="utf-8")
            analyses = [analyse(chats_from(sessions), reviews, projects) for reviews, _, _ in answers]
            good = show(name, analyses, expected, sum(cost for _, cost, _ in answers), sum(refused for _, _, refused in answers)) and good
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
