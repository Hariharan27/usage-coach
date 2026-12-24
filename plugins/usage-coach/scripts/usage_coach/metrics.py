"""Turns the logs and Claude's reviews into numbers, levels and a ranked list. All of it is worked out in code."""
from __future__ import annotations

import os
import statistics
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Collection

from .activity import COMPACT, HEADLESS, PLAN, SKILLS, SUBAGENTS, WORKTREES, is_top_model, model_label
from .goals import CARDS, METRICS, Metric, card_level, goal_for, level_for, progress_for, round_half_up
from .logs import Session, is_git_only, is_inside, is_list
from .redact import snippet
from .review import REPEATS, Chat, Item
from .safety import is_too_wide
from .setup import EVERYWHERE, HOOKS, MAX_LINES, MCP, MEMORY, Setup, is_connector
from .work import SUBCOMMAND_PROGRAMS, is_code

MINUTE_MS = 60 * 1000
HABIT_CHATS = 2
SETUP_SHARE = 0.1  # no chat shows what a setup problem costs, so it gets a small fixed weight
MAX_NAMES = 5
MAX_RAN = 3  # destructive commands named in one chat's example (F4)
QUICK_MESSAGES = 3
CHARACTERS_PER_TOKEN = 4  # a rough rule for English text and code
PASTE_KINDS = {"log": "log", "code": "piece of code", "document": "text"}
# What to do next time, for each kind: reading a whole file costs the same as pasting it, so the saving comes from reading
# only the part that is needed, or from keeping a document that must be read whole out of the later messages.
PASTE_NEXT = {"log": "Next time, point to the file with @ and ask for the part you need.",
              "code": "Next time, point to the file with @ and ask for the part you need.",
              "document": "Next time, have a subagent read it and send back only the answer, or summarise it and go on in a fresh chat."}
QUICK_FILES = 2
QUICK_CALLS = 20  # model calls: more means Claude did a long piece of work, which the review can't see from the messages alone
BIG_CHANGE = 4  # files: a change this size deserves a plan first
LARGE_CHANGE = 15  # files: a change this size is hard to review
MANY_TASKS = 6  # tasks in one chat: enough to carry a lot of unrelated history
SIDE_TOKENS = 20_000  # what Claude's own searching and reading added to the main chat for one request: worth a subagent (about 10% of a 200k context)
SLOW_RESULT_MINUTES = 45
COMPARE_MINIMUM = 5  # tasks needed on each side before the cost with and without a goal, or a file, is compared
GOAL_GAP = 0.2  # more corrections per task without a goal than with one: a smaller gap is too small to call a cost
PER_TASKS = 10  # corrections are shown per 10 tasks, so one decimal is enough: "2.5 per 10 tasks"
QUOTE_LIMIT = 60  # characters of a correction quoted in an example
REPLY_LIMIT = 100  # characters of Claude's reply quoted before a vague correction
MAX_QUOTES = 3  # corrections quoted for one task
LOOP_CORRECTIONS = 3  # corrections on one task that make a long loop: after 2 that don't work, a fresh start is better
STOPPABLE_MS = MINUTE_MS  # a round of Claude's this long gave the person time to stop it before correcting it
RESTART_MS = 30 * MINUTE_MS  # a new chat in the same project this soon after a chat ended is a fresh start of the same work

Counted = "tuple[int, float | None, float, str, list[Evidence]]"  # instances, value, share of chats it touches, why, examples


@dataclass(frozen=True)
class Evidence:
    item: Item
    happened: str
    cost: float = 0  # what it cost, where that is known: examples that cost more come first
    noted: bool = False  # /insights noted the same kind of problem in this chat: first among examples that cost the same

@dataclass
class Result:
    """One metric for this person and period."""
    metric: Metric
    value: float | None
    goal: dict[str, Any]
    level: dict[str, Any] | None
    progress: dict[str, str] | None
    why: str
    evidence: list[Evidence]
    priority: float

    @property
    def needs_work(self) -> bool:
        return self.goal["enough"] and not self.goal["met"]


@dataclass
class Analysis:
    results: list[Result]
    totals: dict[str, int]
    rules: list[str]  # rules typed in two or more chats

    @property
    def cards(self) -> list[dict[str, Any]]:
        """The 8 cards in report order, each with the level of its metrics put together."""
        return [card_level(card, [result.level for result in self.results if result.metric.group == card.name]) for card in CARDS]

    @property
    def ranked(self) -> list[Result]:
        return sorted((x for x in self.results if x.needs_work and not x.metric.supports), key=lambda x: (-x.metric.urgent, -x.priority, -len(x.evidence)))


def _one_for_each_chat_first(evidence: list[Evidence]) -> list[Evidence]:
    """The costliest first, then those in a chat /insights noted, then the newest, but a second example from the same chat only after one from every chat."""
    seen: dict[Session, int] = defaultdict(int)
    order = []
    for found in sorted(evidence, key=lambda x: (-x.cost, not x.noted, -x.item.turn.at)):
        order.append((seen[found.item.session], found))
        seen[found.item.session] += 1
    return [found for _, found in sorted(order, key=lambda x: x[0])]


def _repeated(chats: list[Chat], reviews: dict[str, dict[str, Any]], kind: str, by_turn: dict[str, Item]) -> dict[str, list[Item]]:
    """Rules or routines that came up in two or more chats, by their label."""
    names: dict[str, str] = {}
    found: dict[str, list[Item]] = defaultdict(list)
    for chat in chats:
        for entry in reviews[chat.key].get(kind, []):
            label = entry["label"].rstrip(".").casefold()
            names.setdefault(label, entry["label"].rstrip("."))
            found[label].append(by_turn[entry["turn"]])
    repeated = {names[label]: items for label, items in found.items() if len({item.session for item in items}) >= HABIT_CHATS}
    return dict(sorted(repeated.items(), key=lambda pair: -len({item.session for item in pair[1]})))


def _listed(names: list[str]) -> str:
    return ", ".join(names[:MAX_NAMES]) + (" and more" if len(names) > MAX_NAMES else "")


def _count(sessions: list[Session], projects: list[dict[str, Any]], setup: Setup) -> dict[str, tuple[int, float | None, float, str]]:
    """Every metric that needs no judgement: how many things were looked at, the percentage, the share of chats it touches, and why."""
    total = len(sessions)

    def percent(part: float, whole: float) -> float | None:
        return part * 100 / whole if whole else None

    unchecked = [session for session in sessions if session.unchecked_turns]

    wide = _wide_rules(setup, sessions)


    return {
        "coldRestarts": _cold_restarts(sessions, total),
        "cacheBreaks": _cache_breaks(sessions, total),
        "riskyRules": (len(setup.rules), sum(len(rules) for _, rules, _, _ in wide), 1 if wide else 0, _risky_why(wide, setup)),
        "secretFiles": _secret_files(sessions, total),
        "skipPermissions": (total, percent(len(unchecked), total), len(unchecked) / total if total else 0, _skip_why(unchecked, total, setup)),
    }


POWER_FEATURES = "powerFeatures"  # A1
POWER_MINIMUM_CHATS = 5  # chats in the period before A1 shows a number: fewer can't show which features fit the work
# A1: the metric that measures what going without a feature cost, and the line that says what the feature does there.
# Features with no such metric (MCP servers, allow rules, headless runs) are counted but show no cost.
FEATURE_OWNERS = {
    SUBAGENTS: ("sideWork", "A subagent keeps a wide search out of your chat"),
    PLAN: ("planFirst", "Plan mode (Shift+Tab) lets you fix the plan before a big change"),
    COMPACT: ("overlong", "/compact at a natural stop keeps a long chat from filling up"),
    MEMORY: ("memoryCoverage", "A CLAUDE.md tells Claude your project's rules once"),
    SKILLS: ("pastedProcedures", "A skill runs steps you ask for again with one command"),
    HOOKS: ("repeatedMistakes", "A hook stops a mistake that keeps coming back"),
}
WORKTREE_TIP = "A worktree gives each chat its own copy of the project"


def _day(at: int) -> str:
    when = datetime.fromtimestamp(at / 1000)
    return f"{when.day} {when:%b}"


def _parallel_edits(sessions: list[Session], by_turn: dict[str, Item]) -> tuple[int, list[tuple[Evidence, set[Session]]]]:
    """Two chats in one repository, open at the same time, that both changed files while both were open: how many times,
    and the times they shared one copy, so their edits could collide. Chats in different checkouts (worktrees), or a chat
    that moved into a worktree itself, were kept apart."""
    by_repo: dict[str, list[Session]] = defaultdict(list)
    for session in sessions:
        if session.repo and session.checkout and session.turns:
            by_repo[session.repo].append(session)

    def changes(session: Session, start: int, end: int) -> tuple[set[str], list[Item]]:
        """The files a chat changed while it worked between `start` and `end`, and the messages it changed them for. A message
        is worked on from when it was sent until the next one, or the chat's last record."""
        ends = [turn.at for turn in session.turns[1:]] + [max(session.last_at, session.turns[-1].at)]
        turns = [turn for turn, until in zip(session.turns, ends) if turn.work.get("edited") and turn.at <= end and until >= start]
        return {path for turn in turns for path in turn.work["edited"]}, [by_turn[turn.id] for turn in turns if turn.id in by_turn]

    times, shared = 0, []
    for group in by_repo.values():
        group.sort(key=lambda session: session.turns[0].at)
        for index, first in enumerate(group):
            for second in group[index + 1:]:
                start = max(first.turns[0].at, second.turns[0].at)
                end = min(first.last_at or first.turns[-1].at, second.last_at or second.turns[-1].at)
                if end <= start:
                    continue
                (first_files, first_items), (second_files, second_items) = changes(first, start, end), changes(second, start, end)
                if not first_items or not second_items:
                    continue
                times += 1
                if first.checkout != second.checkout or WORKTREES in first.features or WORKTREES in second.features:
                    continue
                counts = sorted((len(first_files), len(second_files)))
                item = min(first_items + second_items, key=lambda found: found.turn.at)
                happened = (f"On {_day(item.turn.at)}, 2 chats changed {os.path.basename(first.repo or '') or first.name}'s files at the same time "
                            f"({counts[0]} and {_plural(counts[1], 'file')}), in one copy, so their edits could collide. "
                            "Start the second one with claude --worktree, so each chat has its own copy.")
                shared.append((Evidence(item, happened, counts[0] + counts[1]), {first, second}))
    return times, shared


HEADLESS_RUNS = "headlessRuns"  # A4
CI_RUNS = 4  # runs a GitHub workflow that runs Claude counts as: it runs on every push or schedule, so it is a job in use


def _job_key(text: str) -> str:
    """Runs of one job start with the same prompt, give or take case and spacing."""
    return " ".join(text.split()).casefold()


def _headless_runs(sessions: list[Session], setup: Setup, results: dict[str, Result], by_turn: dict[str, Item]) -> Counted:
    """A4: the person's own headless runs, grouped into jobs by their first prompt, and GitHub workflows that run Claude. None
    when there are neither: the work may not need one, so it gets no level."""
    jobs: dict[str, list[Session]] = defaultdict(list)
    for session in sessions:
        if HEADLESS in session.features and session.turns:
            jobs[_job_key(session.turns[0].text)].append(session)
    runs = sum(map(len, jobs.values()))
    ci = setup.ci_jobs
    total = len(sessions)
    if not runs and not ci:
        return total, None, SETUP_SHARE, "", []
    found = []
    if runs:
        found.append(f"{_plural(runs, 'headless run')} of {_plural(len(jobs), 'job')}")
    if ci:
        places = [f"{job['file']} in {job['where']}" for job in ci]
        found.append(f"Claude runs in {_listed(places)} on GitHub, counted as {CI_RUNS} runs each")
    why = "You had " + " and ".join(found) + ". Run a job on a schedule (cron or a scheduled task) or in CI, so it runs without you."
    routines = results.get("pastedProcedures")
    if routines and routines.needs_work:
        why += (f" You also asked for the same steps again in other chats ({routines.goal['now']} in Repeated steps): steps that need no "
                "decisions can run as a job too.")

    def job_found(group: list[Session]) -> Evidence:
        group = sorted(group, key=lambda session: session.turns[0].at)
        first, last = group[0].turns[0], group[-1].turns[0]
        when = f"on {_day(first.at)}" if len(group) == 1 else f"from {_day(first.at)} to {_day(last.at)}"
        happened = (f'Your job "{snippet(first.text.strip(), QUOTE_LIMIT)}" ran {_plural(len(group), "time")} {when}, with claude -p. '
                    "Run it on a schedule, or in CI, so it runs without you.")
        return Evidence(by_turn[last.id], happened, len(group))

    evidence = sorted((job_found(group) for group in jobs.values() if group[-1].turns[0].id in by_turn), key=lambda found: -found.cost)
    return total, float(runs + CI_RUNS * len(ci)), SETUP_SHARE, why, evidence


def chosen_features(sessions: list[Session], setup: Setup) -> set[str]:
    """The features the person chose in the period, or has set up (see ToolWatch for what counts as chosen): a skill of
    their own that Claude ran counts, a skill that comes with Claude doesn't; a chat in a worktree counts."""
    chosen = {*setup.features, *(feature for session in sessions for feature in session.features)}
    own_servers = {server["key"] for server in setup.servers}
    if any(key in own_servers or is_connector(key) for session in sessions for key in session.servers):
        chosen.add(MCP)
    if any(is_custom_skill(name, setup.skills) for session in sessions for name in (session.work or {}).get("skillsUsed", [])):
        chosen.add(SKILLS)
    if setup.ci_jobs:  # a GitHub workflow that runs Claude is a headless job the person set up (A4)
        chosen.add(HEADLESS)
    if any(session.checkout and session.repo and session.checkout != session.repo for session in sessions):
        chosen.add(WORKTREES)
    return chosen


def _power_features(sessions: list[Session], setup: Setup, results: dict[str, Result], by_turn: dict[str, Item], ease: float) -> Counted:
    """A1: the features the person chose, out of those that apply. Each feature left unused shows what going without it
    cost, from the metric that measures that, with its costliest example; the costliest feature comes first."""
    applies = list(setup.applies)
    chosen = chosen_features(sessions, setup)
    used, unused = [x for x in applies if x in chosen], [x for x in applies if x not in chosen]
    total = len(sessions)
    evidence: list[tuple[str, Evidence]] = []
    for feature in unused:
        if feature == WORKTREES:
            _, shared = _parallel_edits(sessions, by_turn)
            if shared:
                found, _ = max(shared, key=lambda pair: pair[0].cost)
                touched = {session for _, pair in shared for session in pair}
                happened = f"{WORKTREE_TIP}: you didn't use one this period. Two chats shared one copy {_plural(len(shared), 'time')}. {found.happened}"
                evidence.append((feature, Evidence(found.item, happened, len(touched) / total * ease if total else 0)))
            continue
        owner, tip = FEATURE_OWNERS.get(feature, (None, ""))
        found_owner = results.get(owner or "")
        if found_owner and found_owner.needs_work and found_owner.evidence:
            top = found_owner.evidence[0]
            happened = f"{tip}: you didn't use it this period. {found_owner.metric.name} ({found_owner.goal['now']}): {top.happened}"
            evidence.append((feature, Evidence(top.item, happened, found_owner.priority)))
    evidence.sort(key=lambda pair: -pair[1].cost)
    why = f"You chose {len(used)} of the {len(applies)} features: {', '.join(used) or 'none'}. Not used yet: {', '.join(unused) or 'none'}."
    if evidence:
        names = [feature for feature, _ in evidence]
        why += (f" The one that would have helped most: {names[0]}" + (f", then {_listed(names[1:])}" if len(names) > 1 else "") + ".")
    value = _percent(len(used), len(applies)) if total >= POWER_MINIMUM_CHATS else None
    return len(applies), value, SETUP_SHARE, why, [found for _, found in evidence]


def _percent(part: float, whole: float) -> float | None:
    return part * 100 / whole if whole else None


def _plural(count: int, word: str, many: str | None = None) -> str:
    return f"{count} {word if count == 1 else many or word + 's'}"


def is_custom_skill(name: str, custom: list[str]) -> bool:
    """A skill the person added: one of their own skill folders, or from a plugin they installed ("plugin:skill")."""
    return any(name == own or name.startswith(f"{own}:") for own in custom)


def _side_tokens(request: dict[str, Any]) -> int:
    """What Claude's own looking around added to the main chat for one request: its searches, and the files it read but did not change."""
    edited = set(request.get("edited", []))
    chars = sum(count for key, count in request.get("lookedChars", {}).items() if key not in edited)
    return round(chars / CHARACTERS_PER_TOKEN)


def _item_at(session: Session, at: int | None, by_turn: dict[str, Item]) -> Item:
    """The message Claude was working on at that time, or the chat's first message."""
    turns = [turn for turn in session.turns if at is None or turn.at <= at] or session.turns[:1]
    return by_turn[max(turns, key=lambda turn: turn.at).id]


def _active_until(session: Session, at: int) -> int:
    """Active time from a chat's first message to a moment: the time between log entries, each gap capped (logs.IDLE_CAP_MS),
    so a break counts as a few minutes at most."""
    return sum(max(0, min(turn.active_ms, at - turn.at)) for turn in session.turns if turn.at <= at)


def _result_why(reached: int, middle: float | None, never: int) -> str:
    """R2's finding: the middle time, and the chats that changed files but never reached a result."""
    why = (f"Over {_plural(reached, 'new chat')} that changed files and reached a passing check or a commit, "
           f"the middle one took {_plural(round_half_up(middle or 0), 'active minute')}.") if reached else ""
    if never:
        why += (f" {_plural(never, 'more chat')} changed files and never reached a passing check or a commit: "
                "Checked changes shows where no check was run.")
    return why.strip()


# Commands Claude Code runs without asking anyway, or that only read: no rule is needed for them.
READ_ONLY_COMMANDS = frozenset({"ls", "cat", "pwd", "echo", "head", "tail", "grep", "rg", "find", "wc", "cd", "which", "sed", "awk", "sort",
                                "diff", "tree", "stat", "file", "true", "test", "printf", "date", "sleep", "cut", "uniq", "jq", "basename",
                                "dirname", "realpath", "ps", "git status", "git diff", "git log", "git show", "git branch", "git rev-parse"})
# Commands that should keep asking: they delete, overwrite, reach the network or another machine, or run any program.
NEVER_ALLOW = frozenset({"rm", "mv", "dd", "chmod", "chown", "kill", "pkill", "killall", "curl", "wget", "scp", "rsync", "ssh", "open",
                         "git push", "git reset", "git clean", "git checkout", "git rebase", "docker", "docker compose", "podman", "kubectl", "claude"})
NARROW_RULES = 3  # narrow rules suggested in place of a wide one


def _wide_rules(setup: Setup, sessions: list[Session]) -> list[tuple[str, list[str], list[Session], Counter[str]]]:
    """F2: each settings file with too-wide allow rules: where it is, the rules, the chats it covers, and the commands
    Claude ran in them. Most commands first."""
    places: dict[tuple[str, str], list[str]] = defaultdict(list)
    for rule in setup.rules:
        if rule["tooWide"]:
            places[(rule["file"], rule["where"])].append(rule["rule"])
    found = []
    for (file, where), rules in places.items():
        chats = [session for session in sessions if where == EVERYWHERE or session.name == where]
        ran: Counter[str] = Counter()
        for session in chats:
            ran.update(session.work.get("commandNames", {}))
        found.append((f"{file} {'in your own settings' if where == EVERYWHERE else 'for ' + where}", rules, chats, ran))
    return sorted(found, key=lambda place: -sum(place[3].values()))


def _narrow_rules(ran: Counter[str]) -> list[str]:
    """The narrow rules to allow instead: the commands Claude ran most that ask today, none of which runs anything."""
    names = [name for name, _ in ran.most_common() if name not in READ_ONLY_COMMANDS and name.split()[0] not in READ_ONLY_COMMANDS
             and name not in NEVER_ALLOW and name.split()[0] not in NEVER_ALLOW - {"docker", "podman", "kubectl"} and not is_too_wide(f"Bash({name} *)")
             and name not in SUBCOMMAND_PROGRAMS]  # Bash(git *) would allow git push too: only "git add" and the like
    return [f"Bash({name} *)" for name in names[:NARROW_RULES]]


def _rule_text(place: str, rules: list[str], ran: Counter[str]) -> str:
    count = sum(ran.values())
    text = f"{_listed(rules)} in {place}: " + (f"Claude ran {_plural(count, 'command')} there this month, and none of them had to ask."
                                                if count else "Claude ran no commands there this month.")
    narrow = _narrow_rules(ran)
    return text + (f" Replace it with {_listed(narrow)}." if narrow else " Remove it, and allow the exact commands you use when Claude asks.")


def _risky_why(wide: list[tuple[str, list[str], list[Session], Counter[str]]], setup: Setup) -> str:
    if not wide:
        return "" if setup.rules else "You have no allow rules, so every command asks or goes through auto mode's checks."
    return (" ".join(_rule_text(place, rules, ran) for place, rules, _, ran in wide) + " Auto mode drops rules like these while it is on "
            "and brings them back when you leave it. A team can allow only its own rules with allowManagedPermissionRulesOnly in managed settings.")


def _unchecked_work(session: Session) -> tuple[int, int, list[str]]:
    """F1: in a chat's messages sent with permission checks off, the messages, the files Claude changed, and the dangerous
    commands it ran (F4's kinds). A command belongs to the latest message sent before it."""
    off = set(session.unchecked_turns)
    files = {path for turn in session.turns if turn.id in off for path in turn.work.get("edited", [])}

    def sent_with_checks_off(at: Any) -> bool:
        before = [turn for turn in session.turns if isinstance(at, int) and turn.at <= at]
        return bool(before) and max(before, key=lambda turn: turn.at).id in off

    kinds = [entry["kind"] for entry in session.work.get("destructive", []) if sent_with_checks_off(entry.get("at"))]
    return len(off), len(files), list(dict.fromkeys(kinds))


def _skip_why(unchecked: list[Session], total: int, setup: Setup) -> str:
    """F1's finding: where a setting turns the checks off, and what Claude did with them off."""
    why = "".join(f"{entry['file']} {'in your own settings' if entry['where'] == EVERYWHERE else 'in ' + entry['where']} sets defaultMode to "
                  "bypassPermissions, so every chat there starts with permission checks off. " for entry in setup.bypass_defaults)
    if not unchecked:
        return why.strip()
    done = [_unchecked_work(session) for session in unchecked]
    messages, files = sum(found[0] for found in done), sum(found[1] for found in done)
    kinds = list(dict.fromkeys(kind for found in done for kind in found[2]))
    why += (f"In {len(unchecked)} of your {_plural(total, 'chat')}, permission checks were off for {_plural(messages, 'message')}, "
            f"and Claude changed {_plural(files, 'file')} without asking.")
    if kinds:
        why += f" It also ran {_listed(kinds)} with no check (Destructive commands)."
    return why


def _secrets_in(session: Session) -> list[dict[str, Any]]:
    """F3: the secret files a chat touched that put a secret value into it. A run collected before version 45 has no `shown`, so nothing counts."""
    return [found for found in session.secret_files if found.get("shown")]


def _secret_files(sessions: list[Session], total: int) -> tuple[int, float | None, float, str]:
    """F3: chats where a key or password from a secret file went into the chat, out of all chats."""
    found = [session for session in sessions if _secrets_in(session)]
    if not found:
        return total, 0.0 if total else None, 0, ""
    names = list(dict.fromkeys(name for session in found for entry in _secrets_in(session) for name in entry["shown"]))
    files = list(dict.fromkeys(entry["file"] for session in found for entry in _secrets_in(session)))
    why = (f"In {len(found)} of {total} sessions, a key or password from a secret file went into the chat: {_listed(names)}, "
           f"from {_listed(files)}. Once in the chat, it is sent to the model and kept in the chat's log on your computer.")
    return total, len(found) * 100 / total, len(found) / total, why


def _secret_evidence(sessions: list[Session], by_turn: dict[str, Item]) -> list[Evidence]:
    """F3: one example per chat, most secrets first, on the first message where one went into the chat."""
    found = []
    for session in sessions:
        entries = _secrets_in(session)
        if not entries:
            continue
        shown: dict[tuple[str, str], list[str]] = {}
        for entry in entries:
            names = shown.setdefault((entry["happened"], entry["file"]), [])
            names += [name for name in entry["shown"] if name not in names]
        parts = [f"{'printed' if happened == 'opened' else 'wrote'} {_listed(names)} {'from' if happened == 'opened' else 'into'} {name}"
                 for (happened, name), names in shown.items()]
        count = len({name for names in shown.values() for name in names})
        found.append(Evidence(by_turn[entries[0]["turn"]], f"Claude {'; '.join(parts)}.", count))
    return sorted(found, key=lambda evidence: -evidence.cost)


def _skip_evidence(sessions: list[Session], by_turn: dict[str, Item]) -> list[Evidence]:
    """F1: one example per chat, most files changed first, on its first message sent with the checks off."""
    found = []
    for session in (session for session in sessions if session.unchecked_turns):
        messages, files, kinds = _unchecked_work(session)
        did = f"Claude changed {_plural(files, 'file')} without asking" if files else "Claude could have run anything without asking"
        ran = f", and ran {_listed(kinds)}" if kinds else ""
        happened = f'"{snippet(session.turns[0].text.strip(), QUOTE_LIMIT)}": {_plural(messages, "message")} with permission checks off; {did}{ran}.'
        found.append(Evidence(by_turn[session.unchecked_turns[0]], happened, files + len(kinds) * 10))
    return sorted(found, key=lambda evidence: -evidence.cost)


def _work_committed(in_git: list[Session], uncommitted: list[Session], by_turn: dict[str, Item], share: float) -> Counted:
    """R1: chats whose changes to tracked files were committed afterwards, by Claude or by the person within a day."""
    files = sum(session.git_work["files"] for session in uncommitted)
    chats = _plural(len(in_git), "chat")
    why = (f"{len(uncommitted)} of your {chats} that changed files in a git project left {_plural(files, 'changed file')} uncommitted. "
           "If something breaks, there's no saved point to go back to." if uncommitted else
           f"All {chats} that changed files in a git project were committed: by Claude in the chat, or by you within a day.")

    def found(session: Session) -> Evidence:
        count = session.git_work["files"]
        happened = (f'"{snippet(session.turns[0].text.strip(), QUOTE_LIMIT)}": {_plural(count, "file")} changed and never committed. '
                    "Ask Claude to commit once the check passes.")
        return Evidence(_item_at(session, session.git_work.get("lastEditAt"), by_turn), happened, count)

    return len(in_git), _percent(len(in_git) - len(uncommitted), len(in_git)), share, why, [found(session) for session in uncommitted]


def _models_text(sessions: list[Session]) -> str:
    return " and ".join(dict.fromkeys(model_label(model) for session in sessions for model in session.models))


def _model_fit(quick: list[Session], oversized: list[Session], setup: Setup, first: Any, share: float) -> Counted:
    """A5: quick, simple chats a top model did, out of all quick chats, with the tokens they used. No level when the
    organisation's managed settings pick the model: the person may not be able to choose."""
    if setup.model_by_org:
        return len(quick), None, 0, "", []
    tokens = sum(session.tokens for session in oversized)
    why = f"In {len(oversized)} of your {_plural(len(quick), 'quick chat')}, the work was simple, but a top model did it"
    why += (f": about {_tokens_text(tokens)} tokens on {_models_text(oversized)}. " if tokens else ". ")
    why += ("The everyday model costs less per token and counts less against your plan's limits. Make it your default "
            '("model": "sonnet" in ~/.claude/settings.json), and switch up with /model for hard work at the start of a chat, not partway.')

    def found(session: Session) -> Evidence:
        used = f" with about {_tokens_text(session.tokens)} tokens" if session.tokens else ""
        happened = (f'"{snippet(session.turns[0].text.strip(), QUOTE_LIMIT)}": quick and simple, done on {_models_text([session])}{used}. '
                    "Start a chat like this on the everyday model: /model sonnet before your first message.")
        return Evidence(first(session), happened, session.tokens)

    return len(quick), _percent(len(oversized), len(quick)), share, why, [found(session) for session in oversized]


def _from_work(chats: list[Chat], sessions: list[Session], by_turn: dict[str, Item], demanding: set[Session], setup: Setup) -> dict[str, Counted]:
    """Everything counted from what Claude did in each chat: messages, file changes, checks, commits and commands."""
    total = len(sessions)
    work = {session: session.work or {} for session in sessions}

    def share(found: Any) -> float:
        return len(found) / total if total else 0

    def first(session: Session) -> Item:
        return by_turn[session.turns[0].id]

    messages = [turn for session in sessions for turn in session.turns]
    pasted = [(session, turn) for session in sessions for turn in session.turns if turn.pasted]

    def reread(session: Session, turn: Any) -> tuple[int, int]:
        """A paste's size in tokens, and how many of the person's later messages in the chat sent it to Claude again."""
        return round(turn.paste_chars / CHARACTERS_PER_TOKEN), len(session.turns) - session.turns.index(turn) - 1

    def paste_found(session: Session, turn: Any) -> Evidence:
        tokens, later = reread(session, turn)
        what = PASTE_KINDS.get(turn.paste_kind, "text")
        happened = (f"A long {what} (about {tokens:,} tokens) was pasted here" +
                    (f", and Claude read it again with {_plural(later, 'later message')}: about {tokens * later:,} tokens." if later else ".") +
                    " " + PASTE_NEXT.get(turn.paste_kind, PASTE_NEXT["document"]))
        return Evidence(by_turn[turn.id], happened, tokens * later)

    reread_total = sum(tokens * later for tokens, later in (reread(session, turn) for session, turn in pasted))

    side = [(session, turn, tokens) for session in sessions for turn in session.turns if (tokens := _side_tokens(turn.work)) >= SIDE_TOKENS]
    alone = [(session, turn, tokens) for session, turn, tokens in side if not turn.work.get("subagent")]

    def side_found(session: Session, turn: Any, tokens: int) -> Evidence:
        later = len(session.turns) - session.turns.index(turn) - 1
        looked = [_plural(count, kind) for count, kind in ((turn.work.get("searches", 0), "time"), (turn.work.get("reads", 0), "file")) if count]
        did = f"Claude searched {looked[0]} and read {looked[1]}" if len(looked) == 2 else (
            f"Claude searched {looked[0]}" if turn.work.get("searches") else f"Claude read {looked[0]}" if looked else "Claude looked around")
        again = " It was read again with your next message." if later == 1 else f" It was read again with each of your next {later} messages." if later else ""
        return Evidence(by_turn[turn.id], f"{did} here, adding about {_tokens_text(tokens)} tokens to the chat.{again} "
                                          "Next time, say: use a subagent to find where X is handled.", tokens * later)

    side_again = sum(found.cost for found in (side_found(*one) for one in alone))
    quick = [session for session in sessions if not session.continued and len(session.turns) <= QUICK_MESSAGES
             and session.files_changed <= QUICK_FILES and session.requests <= QUICK_CALLS]
    oversized = [session for session in quick if session not in demanding and session.models and all(map(is_top_model, session.models))]
    in_git = [session for session in sessions if session.git_work]
    uncommitted = sorted((session for session in in_git if not session.git_work["by"]), key=lambda session: -session.git_work["files"])

    # R2: new chats that changed files, timed in active minutes to their first passing check or commit after the first change.
    minutes: dict[Session, float] = {}
    never: list[Session] = []
    for session in sessions:
        first_change = work[session].get("firstEditAt")
        if session.continued or first_change is None:
            continue
        done = [check["at"] for check in work[session].get("checks", []) if check["passed"]] + list(work[session].get("commits", []))
        done = [at for at in done if at >= first_change]
        if done:
            minutes[session] = _active_until(session, min(done)) / MINUTE_MS
        else:
            never.append(session)
    middle = statistics.median(minutes.values()) if minutes else None
    slow = sorted((session for session, taken in minutes.items() if taken > SLOW_RESULT_MINUTES), key=lambda session: -minutes[session])
    destructive = [(session, entry) for session in sessions for entry in work[session].get("destructive", [])]

    return {
        "longPastes": (len(messages), _percent(len(pasted), len(messages)), share({session for session, _ in pasted}),
                       f"{_plural(len(pasted), 'message')} held a very long paste, which Claude reads again with every later message in the chat"
                       + (f": about {reread_total:,} tokens in all. Most of that comes from the cache, which costs less than new input, "
                          "but it still fills the chat." if reread_total else "."),
                       [paste_found(session, turn) for session, turn in pasted]),
        "sideWork": (len(side), _percent(len(side) - len(alone), len(side)), share({session for session, _, _ in alone}),
                     f"In {len(alone)} of your {_plural(len(side), 'request')} where Claude's own searching and reading added {_tokens_text(SIDE_TOKENS)} tokens or more, "
                     "it did it in your main chat." + (f" That text was read again with every later message: about {_tokens_text(side_again)} tokens." if side_again else ""),
                     [side_found(*one) for one in alone]),
        "modelFit": _model_fit(quick, oversized, setup, first, share(oversized)),
        "workCommitted": _work_committed(in_git, uncommitted, by_turn, share(uncommitted)),
        "timeToResult": (len(minutes), middle, share(slow), _result_why(len(minutes), middle, len(never)),
                         [Evidence(first(session), f'"{snippet(session.turns[0].text.strip(), QUOTE_LIMIT)}": {_plural(round_half_up(minutes[session]), "active minute")} '
                                   'to the first passing check or commit. Give Claude a check to run in your first message, such as '
                                   '"…and run the tests when done".', minutes[session]) for session in slow]),
        "destructiveCommands": _destructive_commands(destructive, total, by_turn),
    }


def _ran(entry: dict[str, Any]) -> str:
    """One destructive command as the report names it: "rm -rf data/calls src", "git reset --hard b018310", "a force push to main"."""
    targets = " ".join(entry.get("targets") or [])  # a run collected before version 46 has none
    if entry["kind"] == "force push":
        return f"a force push to {targets}" if targets else "a force push"
    command = "git reset --hard" if entry["kind"] == "reset --hard" else entry["kind"]
    return f"{command} {targets}".strip()


def _destructive_commands(found: list[tuple[Session, dict[str, Any]]], total: int, by_turn: dict[str, Item]) -> Counted:
    """F4: chats where Claude ran rm -rf on something that was there before the chat, a force push or git reset --hard, and it ran.
    One example per chat, most removed first, naming what each command removed."""
    by_session: dict[Session, list[dict[str, Any]]] = {}
    for session, entry in found:
        by_session.setdefault(session, []).append(entry)
    kinds = list(dict.fromkeys(_ran({"kind": entry["kind"]}) for _, entry in found))
    named = f"{', '.join(kinds[:-1])} or {kinds[-1]}" if len(kinds) > 1 else "".join(kinds)
    why = (f"In {len(by_session)} of {total} sessions, Claude ran {named} on work that was there before the chat. "
           "That can't be undone: /rewind doesn't bring back what a shell command removed." if found else "")
    evidence = []
    for session, entries in by_session.items():
        ran = list(dict.fromkeys(_ran(entry) for entry in entries))
        more = f", and {_plural(len(ran) - MAX_RAN, 'more command')}" if len(ran) > MAX_RAN else ""
        cost = len(entries) + sum(len(entry.get("targets") or []) for entry in entries)
        evidence.append(Evidence(_item_at(session, entries[0]["at"], by_turn), f"Claude ran {'; '.join(ran[:MAX_RAN])}{more}.", cost))
    return total, _percent(len(by_session), total), 1, why, sorted(evidence, key=lambda one: -one.cost)


def _from_reviews(chats: list[Chat], reviews: dict[str, dict[str, Any]], by_turn: dict[str, Item], misunderstood: Collection[str] = ()) -> dict[str, Counted]:
    """What Claude's review marked in each chat, added up. `misunderstood` only decides which examples of Goal stated come first."""
    sessions = list(dict.fromkeys(chat.session for chat in chats))
    total = len(sessions)

    def share(found: Any) -> float:
        return len({item.session for item in found}) / total if total else 0

    # A message laid out as a list is easy to follow, whatever the review says, so it is never a bundle.
    marked = [(by_turn[entry["turn"]], entry["missed"]) for chat in chats for entry in reviews[chat.key].get("bundled", [])
              if isinstance(entry, dict) and not is_list(by_turn[entry["turn"]].turn.text)]
    bundled = [item for item, _ in marked]
    missed = {item for item, was_missed in marked if was_missed}
    corrections = [(by_turn[entry["turn"]], entry["clear"]) for chat in chats for entry in reviews[chat.key].get("corrections", [])]
    vague = [item for item, clear in corrections if not clear]

    # Every request that starts a new task, with whether it said the outcome it was for. The first message of a chat that goes on
    # with earlier work (begun before the period, or resumed) only looks like a start, so it is left out.
    starts = sorted(((by_turn[entry["turn"]], entry) for chat in chats for entry in reviews[chat.key].get("tasks", [])
                     if not (chat.session.continued and by_turn[entry["turn"]].turn is chat.session.turns[0])), key=lambda start: start[0].number)
    tasks = [(item, entry["goal"]) for item, entry in starts]
    done_of = {item: entry.get("done", False) for item, entry in starts}
    # "Commit and push" needs no goal. It stays in `tasks`, so a correction after it is not charged to the task before.
    goal_tasks = [(item, goal) for item, goal in tasks if not is_git_only(item.turn.text)]
    goal_yes = [item for item, goal in goal_tasks if goal]
    goal_no = [item for item, goal in goal_tasks if not goal]
    corrected_on = _corrections_per_task([item for item, _ in tasks], [item for item, _ in corrections])

    # Corrections per task: only corrections that belong to a counted task, so the count and the divisor match. What each cost
    # is the time of the rounds it started: the person's reading and typing before it, and Claude's work after it.
    owned = _correction_owners([item for item, _ in tasks], [item for item, _ in corrections])
    rework: dict[Item, list[Item]] = defaultdict(list)
    for correction, task in owned.items():
        rework[task].append(correction)
    corrected_tasks = sorted(rework, key=lambda task: task.number)
    rework_minutes = sum(correction.turn.active_ms for correction in owned) / MINUTE_MS

    def fixes_of(task: Item) -> list[Item]:
        return sorted(rework[task], key=lambda item: item.number)

    def minutes_of(fixes: list[Item]) -> float:
        return sum(item.turn.active_ms for item in fixes) / MINUTE_MS

    def corrected_text(fixes: list[Item]) -> str:
        quoted = "; ".join(f'"{snippet(item.turn.text, QUOTE_LIMIT)}"' for item in fixes[:MAX_QUOTES])
        if len(fixes) > MAX_QUOTES:
            quoted += f" and {len(fixes) - MAX_QUOTES} more"
        return f"You corrected Claude {_plural(len(fixes), 'time')} on this task: {quoted}."

    def corrected_task(task: Item) -> Evidence:
        fixes = fixes_of(task)
        minutes = minutes_of(fixes)
        return Evidence(task, f"{corrected_text(fixes)} {_minutes_text(minutes)} went on the rework.", cost=minutes)

    # Long loops: tasks with 3 or more corrections. Their cost is the rounds after the 2nd correction, which a fresh start would have saved.
    loops = [task for task in corrected_tasks if len(rework[task]) >= LOOP_CORRECTIONS]
    after_second = sum(minutes_of(fixes_of(task)[LOOP_CORRECTIONS - 1:]) for task in loops)

    def looping_task(task: Item) -> Evidence:
        fixes = fixes_of(task)
        minutes = minutes_of(fixes[LOOP_CORRECTIONS - 1:])
        return Evidence(task, f"{corrected_text(fixes)} {_minutes_text(minutes)} went on the corrections after the 2nd.", cost=minutes)

    # Early stops: each redirect is a message sent right after a stop (stopped early), or a correction after a round Claude was let
    # finish. A stop before the chat's first message, or one followed by a new task, is no redirect. A correction after a short round
    # had nothing to stop, and one on a chat's first message has no round before it.
    position = {turn.id: index for chat in chats for index, turn in enumerate(chat.session.turns)}
    task_turns = {entry["turn"] for chat in chats for entry in reviews[chat.key].get("tasks", [])}

    def round_before(item: Item) -> float:
        """Minutes of the round before this message: the message before it, and Claude's work on it."""
        return item.session.turns[position[item.turn.id] - 1].active_ms / MINUTE_MS

    stopped = [item for chat in chats for item in chat.items
               if item.turn.interrupted and position[item.turn.id] > 0 and item.turn.id not in task_turns]
    let_finish = [item for item, _ in corrections
                  if not item.turn.interrupted and position[item.turn.id] > 0 and round_before(item) * MINUTE_MS >= STOPPABLE_MS]
    redirects = len(stopped) + len(let_finish)
    stops_why = f"You stopped Claude before {len(stopped)} of the {_plural(redirects, 'redirect')}."
    if let_finish:
        let_minutes = sum(round_before(item) for item in let_finish)
        stops_why += (f" The other {len(let_finish)} {'time' if len(let_finish) == 1 else 'times'}, you let a round of a minute or more finish before "
                      f"you corrected it: {_plural(round_half_up(let_minutes), 'minute')} in all.")
    if min(len(stopped), len(let_finish)) >= COMPARE_MINIMUM:
        stopped_round, let_round = (sum(round_before(item) for item in found) / len(found) for found in (stopped, let_finish))
        if let_round > stopped_round:
            stops_why += f" Rounds you stopped took {stopped_round:.1f} minutes on average, against {let_round:.1f} when you let Claude finish."

    def finished_round(item: Item) -> Evidence:
        minutes = round_before(item)
        return Evidence(item, f"You let Claude finish a round of {_plural(round_half_up(minutes), 'minute')} before this correction. "
                              "Pressing Esc as soon as it went the wrong way could have saved part of it.", cost=minutes)

    # Correction quality: whether the same task needed another correction afterwards, after a vague one and after a clear one.
    followed = {correction for correction, task in owned.items() if any(later.number > correction.number for later in rework[task])}
    clear_items = [item for item, clear in corrections if clear]
    quality_why = f"{len(vague)} of {_plural(len(corrections), 'correction')} said something was wrong, but not what was expected."
    if min(len(clear_items), len(vague)) >= COMPARE_MINIMUM:
        after_vague, after_clear = (_percent(sum(item in followed for item in found), len(found)) for found in (vague, clear_items))
        if after_vague > after_clear:
            quality_why += (f" After a vague one, the task needed another correction {round_half_up(after_vague)}% of the time, "
                            f"against {round_half_up(after_clear)}% after a clear one.")

    def vague_correction(item: Item) -> Evidence:
        reply = snippet(item.turn.before, REPLY_LIMIT)
        said = f' Claude had just said: "{reply}".' if reply else ""
        again = " You then had to correct Claude again on this task." if item in followed else ""
        return Evidence(item, f"This correction said something was wrong, but not what was expected.{said}{again}", cost=1 if item in followed else 0)

    # Fresh restart: of the tasks stuck after 2 corrections, those started fresh. Kept going: a 3rd correction. Fresh start: the
    # 2nd correction ended its chat, and a new chat (not a resumed one) began in the same project soon after, which is how /clear
    # and a new chat look in the logs. Tasks where neither happened were put right, or left, and are not counted.
    starts_at = [session for session in sessions if session.turns and not session.continued]

    def started_fresh(task: Item) -> bool:
        second, session = fixes_of(task)[LOOP_CORRECTIONS - 2], task.session
        if second.turn is not session.turns[-1]:
            return False
        ended = max(session.last_at, second.turn.at)
        return any(other is not session and other.project == session.project and 0 <= other.turns[0].at - ended <= RESTART_MS
                   for other in starts_at)

    fresh = [task for task in corrected_tasks if len(rework[task]) == LOOP_CORRECTIONS - 1 and started_fresh(task)]
    stuck = len(fresh) + len(loops)
    restart_why = (f"In {len(loops)} of the {_plural(stuck, 'task')} where 2 corrections still left the work wrong, you sent a 3rd correction "
                   "instead of starting fresh.")
    if loops:
        restart_why += f" {_minutes_text(after_second)} went on the corrections from the 3rd on."

    def kept_going(task: Item) -> Evidence:
        fixes = fixes_of(task)
        minutes = minutes_of(fixes[LOOP_CORRECTIONS - 1:])
        return Evidence(fixes[LOOP_CORRECTIONS - 1], f'This was the 3rd correction on the task "{snippet(task.turn.text, QUOTE_LIMIT)}". '
                        f"{_minutes_text(minutes)} went on the corrections from here. A new chat with what you had learned is usually faster.",
                        cost=minutes)

    # Plan before big changes: a task's work runs from its first message to the next task in the chat. A task that changed
    # BIG_CHANGE or more files was planned when, before its first change, plan mode was on, or Claude answered one of its
    # messages without changing anything, so the person saw the approach and replied before the changes began.
    next_start: dict[Item, Item] = {}
    for earlier, later in zip(tasks, tasks[1:]):
        if earlier[0].session is later[0].session:
            next_start[earlier[0]] = later[0]

    def task_turns(task: Item) -> list[Any]:
        turns = task.session.turns
        end = position[next_start[task].turn.id] if task in next_start else len(turns)
        return turns[position[task.turn.id]:end]

    big: list[tuple[Item, int, bool]] = []  # each big task, the files it changed, and whether it was planned
    changing: list[tuple[Item, int]] = []  # each task that changed a file, and how many
    coding: list[tuple[Item, int, bool]] = []  # each task that changed code, its code files, and whether a check ran after the last change
    last_checks: list[tuple[Item, dict[str, Any]]] = []  # each task that ran a check, and its last check
    for task, _ in tasks:
        turns = task_turns(task)
        changed = {path for turn in turns for path in turn.work.get("edited", [])}
        if changed:
            changing.append((task, len(changed)))
        ran = [check for turn in turns for check in turn.work.get("checks", [])]
        if ran:
            last_checks.append((task, max(ran, key=lambda check: check["at"])))
        code_changes = [turn.work["codeChangedAt"] for turn in turns if turn.work.get("codeChangedAt") is not None]
        if code_changes:
            last = max(code_changes)
            checked = any(check["at"] > last for turn in turns for check in turn.work.get("checks", []))
            coding.append((task, len({path for path in changed if is_code(path)}), checked))
        if len(changed) >= BIG_CHANGE:
            first = next(index for index, turn in enumerate(turns) if turn.work.get("edited"))
            planned = first > 0 or any(turn.work.get("plan") for turn in turns[:first + 1])
            big.append((task, len(changed), planned))
    at_once = [(task, files) for task, files, planned in big if not planned]
    plan_why = f"In {len(at_once)} of the {_plural(len(big), 'task')} that changed {BIG_CHANGE} or more files, Claude began changing them at once, with no plan to look at first."
    planned_tasks = [task for task, _, planned in big if planned]
    if min(len(planned_tasks), len(at_once)) >= COMPARE_MINIMUM:
        without, with_plan = (sum(corrected_on[task] for task in found) / len(found) for found in ([task for task, _ in at_once], planned_tasks))
        if without > with_plan:
            plan_why += f" Those needed {without:.1f} corrections each on average, against {with_plan:.1f} when you saw a plan first."

    def changed_at_once(task: Item, files: int) -> Evidence:
        times = corrected_on[task]
        after = f" You then corrected Claude {_plural(times, 'time')} on this task." if times else ""
        return Evidence(task, f"This task changed {files} files, and Claude began changing them at once, with no plan to look at first.{after}", cost=files)

    # Change size: a task that changed LARGE_CHANGE or more files in one go is hard to check, whatever the chat around it did.
    large = [(task, files) for task, files in changing if files >= LARGE_CHANGE]
    size_why = (f"In {len(large)} of the {_plural(len(changing), 'task')} that changed files, Claude changed {LARGE_CHANGE} or more files in one go, "
                "which is hard to check.")

    def changed_in_one_go(task: Item, files: int) -> Evidence:
        times = corrected_on[task]
        after = f" You then corrected Claude {_plural(times, 'time')} on this task." if times else ""
        return Evidence(task, f"This task changed {files} files in one go, which is hard to check.{after}", cost=files)

    # Checked changes: a task that changed code was checked when a test, lint, type check or build ran after its last code change,
    # before the next task. Running the changed script alone shows it runs, not that the change is right, so it doesn't count.
    unchecked = [(task, files) for task, files, checked in coding if not checked]
    checked_tasks = [task for task, _, checked in coding if checked]
    checks_why = (f"In {len(unchecked)} of the {_plural(len(coding), 'task')} that changed code, no test, lint or build ran after the last change.")
    if min(len(checked_tasks), len(unchecked)) >= COMPARE_MINIMUM:
        without, with_check = (sum(corrected_on[task] for task in found) / len(found) for found in ([task for task, _ in unchecked], checked_tasks))
        if without > with_check:
            checks_why += f" Those needed {without:.1f} corrections each on average, against {with_check:.1f} when the change was checked."

    # Ended green: the last test, lint, type check or build of a task passed. A failure counts when the command failed or its
    # output said so, since a check piped through tail or grep reports no error of its own.
    red = [(task, check) for task, check in last_checks if not check["passed"]]
    green_why = f"In {len(red)} of the {_plural(len(last_checks), 'task')} with a check, the last check failed and the task ended there."

    def ended_red(task: Item, check: dict[str, Any]) -> Evidence:
        times = corrected_on[task]
        after = f" You then corrected Claude {_plural(times, 'time')} on this task." if times else ""
        said = f": {check['says']}" if check.get("says") else ""
        return Evidence(task, f"The last check failed{said}. The task ended there.{after}")

    # Overlong sessions: chats Claude had to shorten by itself, out of all chats. The review adds how many tasks each one carried
    # and which task it was on at the first shortening, since a /clear between tasks is what keeps a chat small.
    all_sessions = list(dict.fromkeys(chat.session for chat in chats))
    shortened = sorted((session for session in all_sessions if session.auto_compactions), key=lambda session: -session.auto_compactions)
    tasks_in: dict[Session, list[Item]] = defaultdict(list)
    for task, _ in tasks:
        tasks_in[task.session].append(task)
    carrying = [session for session in shortened if len(tasks_in[session]) >= MANY_TASKS]
    times = sum(session.auto_compactions for session in shortened)
    overlong_why = (f"Claude had to shorten {len(shortened)} of your {_plural(len(all_sessions), 'chat')} by itself, {_plural(times, 'time')} in all, "
                    "each time dropping most of what came before.")
    if carrying:
        overlong_why += f" {len(carrying)} of them carried {MANY_TASKS} or more tasks."

    def shortened_chat(session: Session) -> Evidence:
        held = sorted(tasks_in[session], key=lambda task: task.turn.at)
        holding = f" and held {_plural(len(held), 'task')}" if held else ""
        found = [entry for entry in session.compactions if entry.get("before")]
        size = ""
        if found:
            before = sum(entry["before"] for entry in found) / len(found)
            dropped = sum(entry["dropped"] for entry in found) / len(found)
            size = f", {'each time ' if len(found) > 1 else ''}at about {before / 1000:,.0f}k tokens, dropping about {dropped / 1000:,.0f}k of what came before"
        during = ""
        if held and session.compactions:
            first = min(entry["at"] for entry in session.compactions)
            started = [task for task in held if task.turn.at <= first]
            if started:
                number = len(started)
                during = f"; the first time was during task {number}: \"{snippet(started[-1].turn.text, QUOTE_LIMIT)}\""
        return Evidence(next(chat.items[0] for chat in chats if chat.session is session),
                        f"This chat grew to {_plural(len(session.turns), 'message')}{holding}. Claude shortened it {_plural(session.auto_compactions, 'time')}"
                        f"{size}{during}. A /clear when you start a new task keeps each chat small.", cost=session.auto_compactions)

    def left_unchecked(task: Item, files: int) -> Evidence:
        times = corrected_on[task]
        after = f" You then corrected Claude {_plural(times, 'time')} on this task." if times else ""
        return Evidence(task, f"Claude changed {_plural(files, 'code file')} in this task, and no test, lint or build ran after the last change.{after}",
                        cost=files)

    loops_why = f"{len(loops)} of the {_plural(len(tasks), 'task')} you started needed {LOOP_CORRECTIONS} or more corrections."
    if loops:
        loops_why += f" {_minutes_text(after_second)} went on the corrections after the 2nd, which a fresh start could have saved."

    corrections_why = (f"You corrected Claude {_plural(len(owned), 'time')} over the {_plural(len(tasks), 'task')} you started"
                       + (f", in {_plural(len(corrected_tasks), 'task')}. {_minutes_text(rework_minutes)} went on the rework." if owned else "."))

    def task_without_goal(item: Item) -> Evidence:
        times = corrected_on[item]
        after = f" You then corrected Claude {_plural(times, 'time')} on this task." if times else ""
        return Evidence(item, "This request started a task without saying the outcome it was for." + after, times, item.session.id in misunderstood)

    # Context given: of the tasks where Claude searched, read or changed files, those whose request named the file or source.
    file_tasks = [item for item, _ in tasks if item.turn.work.get("files")]
    named = [item for item in file_tasks if item.turn.pointed]
    unnamed = [item for item in file_tasks if not item.turn.pointed]

    def task_without_file(item: Item) -> Evidence:
        searches = item.turn.work.get("searchesFirst", 0)
        after = f" Claude ran {_plural(searches, 'search', 'searches')} before it found where to start." if searches else ""
        return Evidence(item, "This request didn't name a file or source." + after)

    context_why = f"{len(unnamed)} of the {_plural(len(file_tasks), 'task')} that worked on files didn't name the file or source."
    if min(len(named), len(unnamed)) >= COMPARE_MINIMUM:
        without, with_file = (sum(item.turn.work.get("searchesFirst", 0) for item in found) / len(found) for found in (unnamed, named))
        if without > with_file:
            context_why += f" Without one, Claude ran {without:.1f} searches before it started, against {with_file:.1f} when you named it."

    # Definition of done: of the same tasks, those whose request said how to tell the work is finished.
    done_yes = [item for item, _ in tasks if done_of[item]]
    done_no = [item for item, _ in tasks if not done_of[item]]

    def task_without_done(item: Item) -> Evidence:
        times = corrected_on[item]
        after = f" You then corrected Claude {_plural(times, 'time')} on this task." if times else ""
        return Evidence(item, "This request didn't say how to tell the task was done." + after)

    done_why = f"{len(done_no)} of the {_plural(len(tasks), 'task')} you started didn't say how to check the result."
    if min(len(done_yes), len(done_no)) >= COMPARE_MINIMUM:
        without, with_done = (sum(corrected_on[item] for item in found) / len(found) for found in (done_no, done_yes))
        if without > with_done:
            done_why += f" Those tasks needed {without:.1f} corrections each on average, against {with_done:.1f} when you said how to check."

    # Example shown: every format or style ask, and whether it pointed to an example. Its corrections are those until the next
    # task or format ask in the chat.
    styles = sorted(((by_turn[entry["turn"]], entry["example"]) for chat in chats for entry in reviews[chat.key].get("styles", [])),
                    key=lambda style: style[0].number)
    example_yes = [item for item, shown in styles if shown]
    example_no = [item for item, shown in styles if not shown]
    corrected_after = _corrections_per_task(list(dict.fromkeys([*(item for item, _ in tasks), *(item for item, _ in styles)])),
                                            [item for item, _ in corrections])

    def style_without_example(item: Item) -> Evidence:
        times = corrected_after[item]
        after = f" You then corrected Claude {_plural(times, 'time')} on it." if times else ""
        return Evidence(item, "This asked for a format or style without an example to follow." + after)

    example_why = f"{len(example_no)} of the {_plural(len(styles), 'format or style request', 'format or style requests')} didn't point to an example to follow."
    if min(len(example_yes), len(example_no)) >= COMPARE_MINIMUM:
        without, with_example = (sum(corrected_after[item] for item in found) / len(found) for found in (example_no, example_yes))
        if without > with_example:
            example_why += f" Those needed {without:.1f} corrections each on average, against {with_example:.1f} when you gave an example."

    # Bundled asks are a share of the messages that ask for work: those that start a task, and the bundled ones.
    asking = len({*(item for item, _ in tasks), *bundled})
    bundled_why = f"{len(bundled)} of the {_plural(asking, 'message')} that asked for work bundled 3 or more unrelated things."
    if missed:
        bundled_why += f" In {len(missed)} of them, Claude skipped or half-did one of the asks."

    def bundle(item: Item) -> Evidence:
        return Evidence(item, "This message asked for 3 or more unrelated things at once." + (" Claude skipped or half-did one of them." if item in missed else ""))

    asked = len(goal_tasks)
    goal_why = f"{len(goal_no)} of the {_plural(asked, 'task')} you started didn't say the outcome they were for."
    if min(len(goal_yes), len(goal_no)) >= COMPARE_MINIMUM:
        without, with_goal = (sum(corrected_on[item] for item in found) / len(found) for found in (goal_no, goal_yes))
        if round(without - with_goal, 6) >= GOAL_GAP:  # rounded: 0.6 - 0.4 is just under 0.2 in floating point
            goal_why += f" Those tasks needed {without:.1f} corrections each on average, against {with_goal:.1f} when you said the goal."
    return {
        "goalStated": (asked, _percent(len(goal_yes), asked), share(goal_no), goal_why, [task_without_goal(item) for item in goal_no]),
        "contextGiven": (len(file_tasks), _percent(len(named), len(file_tasks)), share(unnamed), context_why, [task_without_file(item) for item in unnamed]),
        "definitionOfDone": (len(tasks), _percent(len(done_yes), len(tasks)), share(done_no), done_why, [task_without_done(item) for item in done_no]),
        "exampleShown": (len(styles), _percent(len(example_yes), len(styles)), share(example_no), example_why,
                         [style_without_example(item) for item in example_no]),
        "bundledAsks": (asking, _percent(len(bundled), asking), share(bundled), bundled_why, [bundle(item) for item in bundled]),
        "correctionsPerSession": (len(tasks), len(owned) * PER_TASKS / len(tasks) if tasks else None, share(corrected_tasks), corrections_why,
                                  [corrected_task(task) for task in corrected_tasks]),
        "longLoops": (len(tasks), _percent(len(loops), len(tasks)), share(loops), loops_why, [looping_task(task) for task in loops]),
        "checkedChanges": (len(coding), _percent(len(checked_tasks), len(coding)), share([task for task, _ in unchecked]), checks_why,
                           [left_unchecked(task, files) for task, files in unchecked]),
        "overlong": (len(all_sessions), _percent(len(shortened), len(all_sessions)), len(shortened) / len(all_sessions) if all_sessions else 0, overlong_why,
                     [shortened_chat(session) for session in shortened]),
        "endedGreen": (len(last_checks), _percent(len(last_checks) - len(red), len(last_checks)), share([task for task, _ in red]), green_why,
                       [ended_red(task, check) for task, check in red]),
        "changeSize": (len(changing), _percent(len(large), len(changing)), share([task for task, _ in large]), size_why,
                       [changed_in_one_go(task, files) for task, files in large]),
        "planFirst": (len(big), _percent(len(big) - len(at_once), len(big)), share([task for task, _ in at_once]), plan_why,
                      [changed_at_once(task, files) for task, files in at_once]),
        "earlyStops": (redirects, _percent(len(stopped), redirects), share(let_finish), stops_why, [finished_round(item) for item in let_finish]),
        "correctionQuality": (len(corrections), _percent(len(corrections) - len(vague), len(corrections)), share(vague), quality_why,
                              [vague_correction(item) for item in vague]),
        "freshRestart": (stuck, _percent(len(fresh), stuck), share(loops), restart_why, [kept_going(task) for task in loops]),
    }


def _correction_owners(starts: list[Item], corrections: list[Item]) -> dict[Item, Item]:
    """The task each correction belongs to: the latest task started before it in the same chat. A correction with no task
    before it is left out."""
    by_session: dict[Session, list[Item]] = defaultdict(list)
    for item in sorted(starts, key=lambda x: x.number):
        by_session[item.session].append(item)
    owners: dict[Item, Item] = {}
    for correction in corrections:
        task = None
        for start in by_session.get(correction.session, []):
            if start.number >= correction.number:
                break
            task = start
        if task is not None:
            owners[correction] = task
    return owners


def _corrections_per_task(starts: list[Item], corrections: list[Item]) -> dict[Item, int]:
    """How many corrections each task got: a correction belongs to the latest task started before it in the same chat."""
    counts: dict[Item, int] = {item: 0 for item in starts}
    for task in _correction_owners(starts, corrections).values():
        counts[task] += 1
    return counts


def _tokens_text(tokens: int) -> str:
    """A token count as a person reads it: "657k", "11.5M", or the number itself under a thousand."""
    if tokens >= 1_000_000:
        return f"{tokens / 1_000_000:.1f}M"
    return f"{round_half_up(tokens / 1000)}k" if tokens >= 1000 else str(tokens)


def _break_text(milliseconds: int) -> str:
    """How long a break was: "18 hours", or "3 days" from two days on."""
    hours = milliseconds / (60 * MINUTE_MS)
    return _plural(round_half_up(hours / 24), "day") if hours >= 48 else _plural(max(round_half_up(hours), 1), "hour")


def _minutes_text(minutes: float) -> str:
    """Rework time as a person says it: "About 7 minutes", or "Under a minute" when it rounds down to none."""
    whole = round_half_up(minutes)
    return f"About {_plural(whole, 'minute')}" if whole else "Under a minute"


def _cold_restarts(sessions: list[Session], total: int) -> tuple[int, float | None, float, str]:
    """Chats picked up after the cache expired, out of all chats, with the tokens Claude had to read again."""
    cold = [session for session in sessions if session.cold_restarts]
    times = sum(len(session.cold_restarts) for session in cold)
    tokens = sum(found.get("tokens", 0) for session in cold for found in session.cold_details)
    why = f"You picked up {len(cold)} of your {_plural(total, 'chat')} after a break of more than an hour, {_plural(times, 'time')} in all. "
    why += f"Each time Claude read the whole chat again: about {_tokens_text(tokens)} tokens." if tokens else "Each time Claude read the whole chat again."
    return total, _percent(len(cold), total), len(cold) / total if total else 0, why


def _cache_breaks(sessions: list[Session], total: int) -> tuple[int, float | None, float, str]:
    """Chats where the model was changed partway, out of all chats, with the tokens Claude had to read again."""
    broken = [session for session in sessions if session.cache_breaks]
    times = sum(len(session.cache_breaks) for session in broken)
    tokens = sum(found.get("tokens", 0) for session in broken for found in session.cache_breaks)
    why = f"You changed the model partway through {len(broken)} of your {_plural(total, 'chat')}, {_plural(times, 'time')} in all. "
    why += f"Each time Claude read the whole chat again: about {_tokens_text(tokens)} tokens." if tokens else "Each time Claude read the whole chat again."
    return total, _percent(len(broken), total), len(broken) / total if total else 0, why


def _cache_break(item: Item, found: dict[str, Any]) -> Evidence:
    tip = "Pick the model when you start; for a quick job on another model, open a new chat."
    changed = f"The model changed from {model_label(found['before'])} to {model_label(found['after'])} here, and Claude read the whole chat again"
    tokens = found.get("tokens", 0)
    return Evidence(item, f"{changed}: about {_tokens_text(tokens)} tokens. {tip}" if tokens else f"{changed}. {tip}", cost=tokens)


def _cold_restart(item: Item, found: dict[str, Any] | None) -> Evidence:
    tip = "For new work, start a new chat with a short summary; or /compact before you leave."
    if not found or not found.get("tokens"):
        return Evidence(item, f"You went on after a break of more than an hour, so Claude had to read the whole chat again. {tip}")
    return Evidence(item, f"You came back after {_break_text(found['gap'])}, and Claude read the whole chat again: about "
                          f"{_tokens_text(found['tokens'])} tokens. {tip}", cost=found["tokens"])


def _memory_coverage(sessions: list[Session], projects: list[dict[str, Any]], by_turn: dict[str, Item]) -> dict[str, Counted]:
    """Chats in a project that has a CLAUDE.md (here or in a folder above), out of all chats in projects."""
    names = {project["folder"]: project["name"] for project in projects}
    uncovered = {project["folder"] for project in projects if not project["covered"]}
    in_projects = [session for session in sessions if session.project in names]
    missing: dict[str, list[Session]] = defaultdict(list)
    for session in in_projects:
        if session.project in uncovered:
            missing[session.project].append(session)
    chats = sum(map(len, missing.values()))
    why = (f"{chats} of your {len(in_projects)} project chats ran in {_plural(len(missing), 'project')} with no CLAUDE.md. "
           "Each chat there starts without the project's folders, commands and rules.")

    def project_found(folder: str, found: list[Session]) -> Evidence:
        latest = max(found, key=lambda session: session.turns[0].at)
        messages = sum(len(session.turns) for session in found)
        return Evidence(by_turn[latest.turns[0].id], f"{names[folder]}: {_plural(len(found), 'chat')} and {_plural(messages, 'message')} in this period, "
                                                     "with no CLAUDE.md. Run /init there, then trim it to what Claude gets wrong.", len(found))

    # A missing file is a chance to save time, not a problem that was seen, so it counts half.
    return {"memoryCoverage": (len(in_projects), _percent(len(in_projects) - chats, len(in_projects)), chats / len(sessions) / 2 if sessions else 0,
                               why, [project_found(folder, found) for folder, found in missing.items()])}


def _instruction_label(path: str, project: str) -> str:
    """A CLAUDE.md as the person knows it: "CLAUDE.md in shop", "api/CLAUDE.md in shop" or "~/.claude/CLAUDE.md"."""
    if project and is_inside(path, project):
        return f"{os.path.relpath(path, project)} in {os.path.basename(project.rstrip(os.sep))}"
    home = os.path.expanduser("~")
    return "~" + path[len(home):] if is_inside(path, home) else path


def _told_again(kind: str, found: dict[str, list[Item]], total: int, projects: list[dict[str, Any]]) -> Counted:
    """Chats with a rule the person typed again (kind "rule"), a mistake of Claude's they corrected again ("mistake"), or steps they asked
    for again ("routine"), in another chat, out of all reviewed chats, with one example for each, on its shortest message."""
    mistake, routine = kind == "mistake", kind == "routine"
    folders = {project["folder"] for project in projects}
    hit = {item.session for items in found.values() for item in items}
    times = sum(map(len, found.values()))
    listed = ", ".join(f'"{label}" ({_plural(len({item.session for item in items}), "chat")})' for label, items in found.items())
    if mistake:
        why = (f"Claude made {_plural(len(found), 'mistake')} again in later chats, and you corrected them {_plural(times, 'time')} in all: {listed}. "
               "Fix each once and you won't correct it again.")
    elif routine:
        why = (f"You asked for {_plural(len(found), 'set')} of steps again in later chats, {_plural(times, 'time')} in all: {listed}. "
               "Make each a skill and run it with one command.")
    else:
        why = f"You typed {_plural(len(found), 'rule')} again in later chats, {_plural(times, 'time')} in all: {listed}. Save each once and you won't type it again."

    def example(label: str, items: list[Item]) -> Evidence:
        chats = {item.session for item in items}
        names = list(dict.fromkeys(item.session.name for item in items))
        shortest = min(items, key=lambda item: len(item.turn.text.strip()))
        where = " and ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)
        line = 'a "don\'t" line' if mistake else "it"
        one_project = len(names) == 1 and all(session.project in folders for session in chats)
        if routine:
            tip = (f"Make it a skill in {names[0]}'s .claude/skills, or in ~/.claude/skills if it fits every project, and run it with /its-name."
                   if one_project else "Make it a skill in ~/.claude/skills, since it fits every project, and run it with /its-name.")
        elif one_project:
            tip = f"Add {line} to {names[0]}'s CLAUDE.md, or to your personal one if it fits every project."
        else:
            tip = f"Add {line} once to your personal ~/.claude/CLAUDE.md, since it fits every project."
        if mistake:
            tip += " If it must never happen, a PreToolUse hook can block it."
        happened = (f'{label}: you {"corrected" if mistake else "asked for"} this in {_plural(len(chats), "chat")} in {where}, {_plural(len(items), "time")}, '
                    f'such as "{snippet(shortest.turn.text.strip(), QUOTE_LIMIT)}". {tip}')
        return Evidence(shortest, happened, len(chats))

    return total, _percent(len(hit), total), len(hit) / total if total else 0, why, [example(label, items) for label, items in found.items()]


def _memory_health(sessions: list[Session], setup: Setup, by_turn: dict[str, Item]) -> dict[str, Counted]:
    """Chats that loaded a CLAUDE.md that is too long or repeats a rule, out of chats that loaded any. What was loaded comes from
    the log; a chat whose log doesn't say uses the files on disk for its project."""
    def loaded(session: Session) -> list[dict[str, Any]]:
        if session.instructions is not None:
            return session.instructions
        return [file for file in setup.memory_files if file.get("folder") in (None, session.project)]

    with_files = {session: files for session in sessions if (files := loaded(session))}
    problem: dict[str, tuple[dict[str, Any], list[Session]]] = {}
    for session, files in with_files.items():
        for file in files:
            if file["lines"] > MAX_LINES or file["repeated"]:
                problem.setdefault(file["path"], (file, []))[1].append(session)
    hit = {session for _, found in problem.values() for session in found}
    tokens = sum(round(file["chars"] / CHARACTERS_PER_TOKEN) * len(found) for file, found in problem.values())
    why = (f"{len(hit)} of your {_plural(len(with_files), 'chat')} loaded a CLAUDE.md that is too long or repeats a rule: "
           f"about {_tokens_text(tokens)} tokens of instructions in all." if hit else
           f"None of your {_plural(len(with_files), 'chat')} that loaded a CLAUDE.md loaded one that is too long or repeats a rule.")

    def file_found(file: dict[str, Any], found: list[Session]) -> Evidence:
        latest = max(found, key=lambda session: session.turns[0].at)
        size = round(file["chars"] / CHARACTERS_PER_TOKEN)
        problems = ([f"has {file['lines']} lines (about {_tokens_text(size)} tokens)"] if file["lines"] > MAX_LINES else []) + \
                   ([f'repeats "{file["repeated"][0]}"'] if file["repeated"] else [])
        tips = (["Keep it under 200 lines; move steps into skills, or into .claude/rules with paths."] if file["lines"] > MAX_LINES else []) + \
               (["Keep each rule once."] if file["repeated"] else [])
        happened = f"{_instruction_label(file['path'], latest.project)} {' and '.join(problems)}, and was loaded in {_plural(len(found), 'chat')}. {' '.join(tips)}"
        return Evidence(by_turn[latest.turns[0].id], happened, size * len(found))

    return {"memoryHealth": (len(with_files), _percent(len(hit), len(with_files)), SETUP_SHARE, why,
                             [file_found(file, found) for file, found in problem.values()])}


def analyse(chats: list[Chat], reviews: dict[str, dict[str, Any]], projects: list[dict[str, Any]], previous: dict[str, Any] | None = None,
            setup: Setup | None = None, misunderstood: Collection[str] = ()) -> Analysis:
    """`previous` holds last month's number and target for each metric, if there was one. `setup` is how Claude Code is set up.
    `misunderstood` holds the IDs of the sessions where /insights noted a misunderstood request. It can change which example is
    shown first, never a number or a level.
    Delivery (DORA) is not part of this analysis: /usage-coach:dora measures it for each git project."""
    previous = previous or {}
    by_turn = {item.turn.id: item for chat in chats for item in chat.items}
    sessions = list(dict.fromkeys(chat.session for chat in chats))
    total = len(sessions)
    setup = setup or Setup()
    counted = _count(sessions, projects, setup)
    demanding = {chat.session for chat in chats if reviews[chat.key]["work"] != "simple"}
    repeated = {kind: _repeated(chats, reviews, kind, by_turn) for kind in REPEATS}
    extra = {**_from_work(chats, sessions, by_turn, demanding, setup), **_from_reviews(chats, reviews, by_turn, misunderstood),
             **_memory_coverage(sessions, projects, by_turn), "repeatedInstructions": _told_again("rule", repeated["rule"], total, projects),
             "repeatedMistakes": _told_again("mistake", repeated["mistake"], total, projects),
             "pastedProcedures": _told_again("routine", repeated["routine"], total, projects),
             **_memory_health(sessions, setup, by_turn)}

    def evidence_for(metric: Metric) -> list[Evidence]:
        if metric.id == "secretFiles":
            return _secret_evidence(sessions, by_turn)
        if metric.id == "skipPermissions":
            return _skip_evidence(sessions, by_turn)
        if metric.id == "riskyRules":
            return [Evidence(by_turn[max(chats, key=lambda session: sum(session.work.get("commandNames", {}).values())).turns[0].id],
                             _rule_text(place, rules, ran), sum(ran.values()))
                    for place, rules, chats, ran in _wide_rules(setup, sessions) if chats]
        if metric.id == "coldRestarts":
            return [_cold_restart(by_turn[turn], next((found for found in session.cold_details if found["turn"] == turn), None))
                    for session in sessions for turn in session.cold_restarts]
        if metric.id == "cacheBreaks":
            return [_cache_break(by_turn[found["turn"]], found) for session in sessions for found in session.cache_breaks]
        return []

    def result(metric: Metric) -> Result:
        value: float | None
        evidence, count = evidence_for(metric), total
        touched = len({found.item.session for found in evidence})
        share = touched / total if total else 0
        if metric.id in extra:
            count, value, share, why, evidence = extra[metric.id]
        else:
            count, value, share, why = counted[metric.id]
        goal = goal_for(metric, value, count, (previous.get(metric.id) or {}).get("nextValue"))
        needs_work = goal["enough"] and not goal["met"]
        return Result(metric, value, goal, level_for(metric, value, count), progress_for(metric, value if goal["enough"] else None, previous.get(metric.id)),
                      why if needs_work else "", (evidence if metric.id == POWER_FEATURES else _one_for_each_chat_first(evidence)) if needs_work else [], share * metric.ease if needs_work else 0)

    # A1 and A4 come last: they take what going without a feature cost from the metrics that measure it.
    results = {metric.id: result(metric) for metric in METRICS if metric.id not in (POWER_FEATURES, HEADLESS_RUNS)}
    power = next(metric for metric in METRICS if metric.id == POWER_FEATURES)
    extra[POWER_FEATURES] = _power_features(sessions, setup, results, by_turn, power.ease)
    headless = next(metric for metric in METRICS if metric.id == HEADLESS_RUNS)
    extra[HEADLESS_RUNS] = _headless_runs(sessions, setup, results, by_turn)
    results[HEADLESS_RUNS] = result(headless)
    results[POWER_FEATURES] = result(power)
    return Analysis([results[metric.id] for metric in METRICS], {
        "sessions": total, "messages": len(by_turn), "projects": len({session.name for session in sessions}),
        "activeMinutes": round_half_up(sum(item.turn.active_ms for item in by_turn.values()) / MINUTE_MS),
    }, list(repeated["rule"]))
