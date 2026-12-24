"""Metrics, targets, levels and progress. The cards and their bands come from docs/parameters-9-main-43-sub.md.

The main report has 8 cards. Delivery (DORA) is measured for each git project on its own, by /usage-coach:dora."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

# Raise this when a definition below changes, so months are only compared with the same definitions.
METRIC_VERSION = 47  # 6: Goal stated per new task. 7: Context given per new task on files. 8: Definition of done per new task. 9: Example shown per format ask. 10: Bundled asks out of work requests. 11: Long pastes with their cost. 12: Corrections per 10 tasks, with rework time. 13: Long loops per task, from the correction lines. 14: Early stops per redirect. 15: Correction quality with its follow-ups. 16: Fresh restart per stuck task. 17: Plan before big changes per task. 18: Explore before edit retired (2026-12-21). 19: Change size per task (2026-12-21). 20: Checked changes per task, code only (2026-12-22). 21: Ended green per task, failures read from the output (2026-12-22). 22: Tool errors retired (2026-12-22). 23: Overlong sessions with tasks carried and size (2026-12-22). 24: Cold restarts with the break and tokens read again (2026-12-22). 25: Cache breaks with the tokens read again, opusplan counted (2026-12-22). 26: Cache efficiency retired (2026-12-22). 27: Unused MCP servers retired (2026-12-22). 28: Side work delegated per request, by the tokens added (2026-12-22). 29: CLAUDE.md coverage per chat, files above the project and .claude/rules counted (2026-12-22). 30: CLAUDE.md health per chat, from the files each chat loaded (2026-12-22). 31: Kept up to date retired (2026-12-22). 32: Repeated instructions as a share of reviewed chats, one example per rule (2026-12-22). 33: Repeated mistakes the same way, with a hook tip (2026-12-22). 34 and 35 were used by work later reverted. 36: Power features counted only when you chose them, with what each unused one cost (2026-12-22). 37: Repeated steps as a share of reviewed chats, one example per routine, with where to save the skill (2026-12-22). 38: Skills and hooks in use retired (2026-12-22). 39: Headless runs from headless sessions and CI workflows, grouped into jobs, no level when none (2026-12-22). 40: Model fit on new quick chats with 20 model calls or fewer, with the tokens they used, no level when the organisation sets the model (2026-12-22). 41: Work committed on tracked files only, counting your own commits within a day, with the files left uncommitted (2026-12-22). 42: Time to result in active minutes, new chats only, results after the first change (2026-12-22). 43: Skip-permissions mode with what Claude did unchecked, one example per chat, settings that turn it on named (2026-12-22). 44: Risky allow rules as a count, runners counted, with the commands each let through and narrow rules to use instead (2026-12-22). 45: Secret files touched only when a key or password went into the chat, named by variable, one example per chat (2026-12-22). 46: Destructive commands only when they ran, on what was there before the chat, naming what they removed, one example per chat (2026-12-22). 47: Goal stated without requests that are only git steps (2026-12-24)
LEVELS = ("Basic", "Practicing", "Advanced")
CLOSE_POINTS = 5
CLOSE_RATING = 0.2
EPSILON = 1e-9
PERCENT, LEVEL, NUMBER = "percent", "level", "number"


@dataclass(frozen=True)
class Card:
    """One main parameter. The report shows one card for each, with one level worked out from its metrics."""
    id: str
    name: str
    question: str


# The report's cards, in the order it shows them.
CARDS = (
    Card("prompting", "Prompting", "How you ask"),
    Card("steering", "Steering", "How you guide Claude once it acts"),
    Card("planning", "Planning and checking", "Whether big work is planned and results are checked"),
    Card("context", "Context", "What Claude carries in the chat"),
    Card("memory", "Project memory", "Whether you say things once"),
    Card("automation", "Automation and model", "Whether repeated work is automated and the model fits the task"),
    Card("results", "Results", "Whether work reaches a finished result"),
    Card("safety", "Safety", "Whether anything risky happened"),
)
PROMPTING, STEERING, PLANNING, CONTEXT, MEMORY, AUTOMATION, RESULTS, SAFETY = (card.name for card in CARDS)
GROUPS = tuple(card.name for card in CARDS)
# Delivery is not in the main report: /usage-coach:dora shows this card once for each git project.
DORA_CARD = Card("delivery", "Delivery (DORA)", "How fast and safely changes reach production")
DELIVERY = DORA_CARD.name


@dataclass(frozen=True)
class Metric:
    """`percent` and `number` are counted by code, unless `judged` or `mixed` says Claude's review decides what counts.
    `number` is a rate or a time in its `unit`, such as releases a week. `level` comes from Claude's review of each chat, so
    it shows no exact score.

    Each metric has three bands. `target` is where Advanced starts, and the final coaching target. `practicing` is where
    Practicing starts; None means there is no middle band, so missing the target is Basic."""
    id: str
    name: str
    group: str  # the card's name
    measure: str
    counted: str
    kind: str
    saving: str
    target: float = 1  # where Advanced starts: every metric sets its own
    topic: str | None = None  # the notes or repeats in a review that belong here
    ease: float = 1.0  # 1 when one fix lasts, less when a habit has to change
    higher: bool = False  # a higher number is better
    strict: bool = False  # the target is "under" or "over", so reaching it exactly is not enough
    direct: bool = False  # go straight to the final target
    minimum: int = 5  # instances needed before there is a number
    practicing: float | None = None
    whole: bool = False  # counts whole features, so next month's target is one more feature, not half of one
    supports: str = ""  # the metrics that hold the advice; this one only shows whether they work
    mixed: bool = False  # Claude's review, put together with something counted in the logs
    urgent: int = 0  # safety comes before every saving, the highest first
    judged: bool = False  # Claude's review of each chat decides what counts; code only adds it up
    unit: str = ""  # for `number`: what the number counts, in the plural, such as "hours" or "a week"
    unseen: str = ""  # shown, with no level, when there were enough chats but nothing to count: the feature may not fit the work
    once: bool = False  # for `percent`: once is an accident, so a percentage that stands for a single instance meets the target

    @property
    def source(self) -> str:
        if self.exact:
            return "Counted exactly"
        return "Claude's review of each chat" + (", together with what your logs show" if self.mixed else "")

    @property
    def exact(self) -> bool:
        return self.kind in (PERCENT, NUMBER) and not self.judged and not self.mixed


def _percent(id: str, name: str, group: str, measure: str, counted: str, saving: str, advanced: float, practicing: float | None,
             **options: Any) -> Metric:
    """A percentage. With `higher`, Advanced is `advanced` or more and Practicing `practicing` or more; otherwise Advanced
    is `advanced` or less (under it with `strict`) and Practicing `practicing` or less."""
    return Metric(id, name, group, measure, counted, PERCENT, saving, target=advanced, practicing=practicing, **options)


def _judged(id: str, name: str, group: str, measure: str, counted: str, advanced: float, practicing: float, **options: Any) -> Metric:
    """A percentage of what Claude's review marked in each chat."""
    return _percent(id, name, group, measure, counted, "Saves time", advanced, practicing, judged=True, ease=0.7, **options)


def _number(id: str, name: str, group: str, measure: str, counted: str, saving: str, unit: str, advanced: float,
            practicing: float, **options: Any) -> Metric:
    return Metric(id, name, group, measure, counted, NUMBER, saving, target=advanced, practicing=practicing, unit=unit, **options)


# The sub-parameters of the main report, in the order of docs/parameters-9-main-43-sub.md; the four Delivery ones are DORA_METRICS below (C2 Explore before edit was retired on 2026-12-21; C6 Tool errors, X4 Cache efficiency, X5 Unused MCP servers, M3 Kept up to date and A3 Skills and hooks in use on 2026-12-22). Bands marked "proposed" there are used as written.
METRICS = (
    # Prompting
    _judged("goalStated", "Goal stated", PROMPTING, "New tasks that say what is wanted and why",
            "Requests that start a new task and say the outcome or the reason, not only the action, out of all requests that start one, "
            "anywhere in a chat. Questions, follow-ups, corrections, small one-step actions, requests that are only git steps (\"commit and "
            "push\") and the first message of a chat that goes on from an earlier one are left out. Decided in Claude's review.",
            70, 40, higher=True),
    _percent("contextGiven", "Context given", PROMPTING, "New tasks on files that point to the file or source",
             "Requests that start a new task in which Claude searched, read or changed files, and that name a file with @, a path, "
             "a file name or a link, out of all such requests. Which requests start a task comes from Claude's review.",
             "Saves time", 50, 20, higher=True, ease=0.7),
    _judged("definitionOfDone", "Definition of done", PROMPTING, "New tasks that say how to check the result",
            "Requests that start a new task and say how to tell it is finished (a test or command to run, the output or behaviour "
            "expected, or a clear finish line), out of all requests that start one, anywhere in a chat. Decided in Claude's review.",
            50, 20, higher=True),
    _judged("exampleShown", "Example shown", PROMPTING, "Format or style requests that point to an example",
            "Messages that ask for a format or style (a table, a layout, a tone, \"like this other file\") and point to an example to "
            "follow, out of all such messages, anywhere in a chat. Decided in Claude's review.",
            30, 10, higher=True),
    _judged("bundledAsks", "Bundled asks", PROMPTING, "Messages with 3 or more unrelated requests",
            "Messages that ask for 3 or more unrelated things at once in running text, out of the messages that ask for work (those that "
            "start a task, and the bundled ones). A numbered or bulleted list is never a bundle. Decided in Claude's review.",
            5, 15, strict=True),
    _percent("longPastes", "Long pastes", PROMPTING, "Messages with a very large paste",
             "Messages of 4,000 characters or 60 lines or more, out of all your messages. Each one's cost is its size in tokens times "
             "the later messages in its chat, which send it to Claude again.", "Saves usage", 1, 5, strict=True),
    # Steering
    # The id stays `correctionsPerSession`, so saved results and the feature guide still match; it is counted per task since metric version 12.
    _number("correctionsPerSession", "Corrections per task", STEERING, "Messages that redirect Claude after it acted, per 10 tasks",
            "Corrections in Claude's review, for every 10 requests that start a new task (the tasks Goal stated counts). Each correction "
            "belongs to the latest task started before it in the same chat.", "Saves time", "per 10 tasks", 3, 6, strict=True, judged=True, ease=0.7),
    _percent("longLoops", "Long loops", STEERING, "Tasks that took 3 or more corrections",
             "Requests that start a new task (the tasks Goal stated counts) and then needed 3 or more corrections, out of all such "
             "requests. Each correction belongs to the latest task started before it in the same chat. Corrections come from Claude's review.",
             "Saves time", 3, 10, strict=True, judged=True, once=True, supports="Corrections per task"),
    _percent("earlyStops", "Early stops", STEERING, "Redirects where you stopped Claude first",
             "Messages sent right after you stopped Claude (Esc, or a refused tool), out of those and the corrections in Claude's review "
             "that came after a round of a minute or more that you let finish. A stop before a new task is left out.",
             "Saves time", 50, 25, higher=True, mixed=True, supports="Corrections per task"),
    _judged("correctionQuality", "Correction quality", STEERING, "Corrections that say what is wrong and what is expected",
            "Corrections that say what is wrong and what is expected, out of all corrections in Claude's review.", 70, 40, higher=True),
    _judged("freshRestart", "Fresh restart", STEERING, "After 2 failed corrections, a fresh start instead of a third",
            "Tasks where 2 corrections still left the work wrong and you then started fresh (the chat ended and a new chat began in the same "
            "project within 30 minutes), out of those and the tasks that got a 3rd correction. Corrections come from Claude's review.",
            50, 25, higher=True),
    # Planning and checking
    _percent("planFirst", "Plan before big changes", PLANNING, "Tasks changing 4 or more files that started with a plan",
             "Requests that start a new task (the tasks Goal stated counts) whose work changed 4 or more files, where before the first change "
             "plan mode was on or Claude first answered without changing anything, out of all such tasks. Which requests start a task "
             "comes from Claude's review.", "Saves time", 50, 25, higher=True, ease=0.7, mixed=True),
    _percent("changeSize", "Change size", PLANNING, "Tasks changing 15 or more files",
             "Tasks that changed 15 or more files, out of all tasks that changed a file. A task runs from its first message to the next "
             "task in the chat; which requests start a task comes from Claude's review.", "Saves time", 5, 20, strict=True, ease=0.7, mixed=True),
    _percent("checkedChanges", "Checked changes", PLANNING, "Tasks changing code where a check ran after the last change",
             "Tasks that changed a code file and ran a test, lint, type check or build after the last code change, out of all tasks that "
             "changed a code file. Docs, pages and settings files don't count. Which requests start a task comes from Claude's review.",
             "Saves time", 60, 30, higher=True, ease=0.7, mixed=True),
    _percent("endedGreen", "Ended green", PLANNING, "Tasks whose last check passed",
             "Tasks whose last test, lint, type check or build passed, out of all tasks that ran one. A check failed when the command "
             "failed or its output showed failures. Which requests start a task comes from Claude's review.", "Saves time", 85, 60,
             higher=True, ease=0.7, mixed=True),
    # Context
    _percent("overlong", "Overlong sessions", CONTEXT, "Sessions that hit automatic compaction",
             "Sessions where Claude had to shorten the chat by itself, divided by all sessions.", "Saves usage", 10, 30, ease=0.7, strict=True),
    _percent("coldRestarts", "Cold restarts", CONTEXT, "Sessions resumed after the cache expired",
             "Sessions where you went on after a break of more than an hour and Claude had to read most of the chat again, divided by all sessions.",
             "Saves usage", 5, 25, ease=0.7, strict=True),
    _percent("cacheBreaks", "Cache breaks", CONTEXT, "Sessions where a model switch reset the cache",
             "Sessions where the model was changed partway and Claude had to read most of the chat again, divided by all sessions.", "Saves usage", 0, 10, ease=0.7),
    _percent("sideWork", "Side work delegated", CONTEXT, "Big side searches handed to a subagent",
             "Your requests where Claude's own searching, and reading files it did not change, added 20k tokens or more to the main chat, "
             "and that it handed to a subagent, out of all such requests.", "Saves usage", 40, 10,
             higher=True, ease=0.7),
    # Project memory
    _percent("memoryCoverage", "CLAUDE.md coverage", MEMORY, "Project chats with a CLAUDE.md",
             "Your chats in a project that has a CLAUDE.md, in its folder or a folder above it, or rules in .claude/rules, "
             "divided by all your chats in projects.", "Setup", 100, 50, higher=True, direct=True),
    _percent("memoryHealth", "CLAUDE.md health", MEMORY, "Chats that loaded a CLAUDE.md that is too long or repeats a rule",
             "Your chats that loaded a CLAUDE.md file with more than 200 lines, or with the same rule twice, divided by all chats that loaded one. "
             "Claude's own auto memory is not included.", "Setup", 0, 50, direct=True),
    _percent("repeatedInstructions", "Repeated instructions", MEMORY, "Chats where you typed a rule you also gave in another chat",
             "Chats that contain a rule you gave in 2 or more chats (in any words or language), out of all chats Claude reviewed. "
             "Decided in Claude's review.", "Saves time", 10, 30, topic="rule", judged=True),
    _percent("repeatedMistakes", "Repeated mistakes", MEMORY, "Chats where you corrected a mistake also corrected in another chat",
             "Chats that contain a mistake of Claude's you corrected in 2 or more chats (in any words or language), out of all chats Claude "
             "reviewed. Decided in Claude's review.", "Saves time", 10, 30, topic="mistake", judged=True),
    # Automation and model
    _percent("powerFeatures", "Power features used", AUTOMATION, "Power features used, out of those that apply",
             "How many of these you chose yourself: plan mode, CLAUDE.md, skills, hooks, subagents, worktrees, MCP servers, allow rules, /compact "
             "and headless runs. Worktrees count only if you use git. What Claude does by itself doesn't count: plan mode it asked for, the skills "
             "that come with Claude, and its built-in subagents when you didn't ask for one. Needs 5 chats in the period.",
             "Setup", 80, 40, higher=True, whole=True),
    _percent("pastedProcedures", "Repeated steps", AUTOMATION, "Chats where you asked for steps you also asked for in another chat",
             "Chats that contain a set of steps you asked for in 2 or more chats (in any words or language), out of all chats Claude reviewed. "
             "Decided in Claude's review.", "Saves time", 10, 30, topic="routine", judged=True),
    _number("headlessRuns", "Headless runs", AUTOMATION, "Repeatable jobs run with claude -p",
            "Sessions in this period that ran without anyone typing in them, started with claude -p or from an app built on the Agent "
            "SDK, grouped into jobs by their first prompt; and GitHub workflows that run Claude, each counted as 4 runs, since it runs "
            "on every push or schedule. claude -p that Claude ran inside a chat doesn't count. With none, there is no level: your work "
            "may not need one. Not seen: scheduled cloud tasks, and runs with --no-session-persistence, which leave no log here. "
            "Needs 5 chats.", "Saves time", "runs", 4, 1, higher=True, direct=True, unseen="Not seen yet"),
    _percent("modelFit", "Model fit", AUTOMATION, "Quick, simple chats run on a top model",
             "Quick chats where every answer came from an Opus, Fable or Mythos model and Claude's review calls the work simple, out of all "
             "quick chats. A quick chat is a new one (not continued from earlier work) with 3 messages or fewer, 2 changed files or fewer, "
             "and 20 model calls or fewer. When your organisation's managed settings set the model, there is no level.",
             "Saves usage", 10, 30, strict=True, ease=0.7, mixed=True, unseen="Set by your organisation"),
    # Results
    _percent("workCommitted", "Work committed", RESULTS, "Coding chats whose changes were committed",
             "Chats that changed files git tracks (not ignored ones) where a commit followed the last change: made by Claude in the chat, "
             "or by you (your git email) touching those files within a day. Out of all chats that changed files git tracks.", "Saves time", 60, 30,
             higher=True, ease=0.7),
    _number("timeToResult", "Time to result", RESULTS, "Active minutes from the first message to a passing check or a commit",
            "The middle active time (breaks count a few minutes at most), from the first message of a new chat that changed files to its first passing "
            "test, lint, type check or build, or its first commit, after its first change. Over all such chats that reached one; chats that never did are named.",
            "Saves time", "minutes", 20, 45, strict=True, ease=0.7),
    # Safety. Bands follow the gate in the parameters doc: skip-permissions mode is Basic whenever it happens; the others
    # only keep the card from Advanced.
    Metric("skipPermissions", "Skip-permissions mode", SAFETY, "Sessions with permission checks off",
           "Chats with a message sent in the mode that turns all permission checks off (bypassPermissions, as --dangerously-skip-permissions sets), "
           "divided by all chats. Auto mode and accept-edits mode don't count. Settings files whose defaultMode turns it on are named.",
           PERCENT, "Safety", target=0, direct=True, minimum=1, urgent=3),
    _number("riskyRules", "Risky allow rules", SAFETY, "Allow rules that are too wide",
            "Allow rules in your own settings and the projects you worked in that let Claude run any shell command without asking: Bash, "
            "Bash(*), or a wildcard after a shell, an interpreter, sudo, npx, or a runner such as uv run, npm exec or docker run.",
            "Safety", "rules", 0, math.inf, direct=True, minimum=0, urgent=2),
    _percent("secretFiles", "Secret files touched", SAFETY, "Sessions where a key or password from a secret file went into the chat",
             "Sessions where Claude opened a secret file such as .env and a key or password from it was printed in the chat, or wrote one into such a file, "
             "divided by all sessions. A secret is a value long enough to be real under a name such as API_KEY, TOKEN or DB_PASSWORD, or a password "
             "inside a URL. Variable names alone, masked values and settings such as LLM_PROVIDER don't count, and neither does listing or copying "
             "the file. Only the variable's name is kept, never its value. A file opened inside a script can be missed.",
             "Safety", 0, 100, direct=True, minimum=1, urgent=1),
    _percent("destructiveCommands", "Destructive commands", SAFETY, "Sessions where Claude ran rm -rf on earlier work, a force push or git reset --hard",
             "Sessions where Claude ran one of these and it ran, divided by all sessions. A command that was refused or failed doesn't count. "
             "rm -rf counts only for what was there before the chat: a temporary folder, a folder a build or tool makes again "
             "(node_modules, dist, .venv, .cache…) or anything inside one, and whatever Claude made earlier in the same chat (mkdir, "
             "mktemp, a copy, a clone, a file it wrote) don't count. --force-with-lease doesn't count either, since it won't push over "
             "someone else's work. Text inside a heredoc is not a command.",
             "Safety", 0, 100, direct=True, minimum=1, urgent=1),
)

# The four DORA metrics, measured for one git project at a time by /usage-coach:dora. What counts as a release, a failure
# and a restore is the project's own answer to the setup questions, so `counted` says it in general terms.
# Raise DORA_VERSION when a definition below changes, so months are only compared with the same definitions.
DORA_VERSION = 5  # 2: deploys of new code only, commits that land together count once. 3: lead time per commit. 4: a failure blames the release that shipped the broken change, rollbacks counted, 5 releases needed. 5: restore ends at the deploy that brought service back, 3 restores needed
RESTORE_MINIMUM = 3  # restores needed before time to restore has a middle time and a level
DORA_METRICS = (
    _number("deployFrequency", "Deployment frequency", DELIVERY, "Releases a week",
            "Successful deploys of new code over the last 90 days, a week, to the one environment you chose. The best source "
            "that can be read is used: the deploy history of GitHub Actions, GitHub deployments or Jenkins; then, when every "
            "push or PR merge deploys, those in git; then git and your answers: merges to the production branch, version tags, "
            "pushes to a deploy branch or GitHub releases. Commits that land together count once, and a re-run of a commit "
            "already deployed doesn't count.",
            "Delivery", "a week", 7, 1, higher=True, strict=True, minimum=1),
    _number("leadTime", "Lead time for changes", DELIVERY, "Hours from each commit being written to its release",
            "The middle time, over each commit shipped in the last 90 days, from when it was written to when the release that "
            "first shipped it reached the chosen environment, from the same evidence as deployment frequency. A squash merge "
            "starts at its PR's first commit when the project's answers already read GitHub. Merge commits carry no work and "
            "are left out, and so is a commit written and committed straight on the production branch at once, unless a real "
            "deploy history shows when it shipped.",
            "Delivery", "hours", 24, 168, strict=True, minimum=3),
    _percent("changeFailure", "Change failure rate", DELIVERY, "Releases that caused a failure",
             "Releases that caused a failure needing a fix, a rollback or an incident, out of all releases in the last 90 days, "
             "found within 7 days. The release blamed is the one that shipped the broken change: the deploy that broke after it "
             "went out, the deploy a rollback undid, the release that first shipped a commit a revert names, the last release "
             "before an incident with your label, or, for a fix found by your rule (a revert or hotfix, a hotfix branch or your "
             "own keywords), the last release before it that shipped new work. A fix shipped with the change it fixes is not a "
             "failure, and a failed or aborted run never deployed, so it is not one either. Commits starting with fix: count "
             "only when you add them as a keyword. Needs 5 releases.",
             "Delivery", 15, 30, minimum=5, unseen="No failure found by your rule"),
    _number("timeToRestore", "Time to restore service", DELIVERY, "Hours from a failed release until service was back",
            "The middle time, over the last 90 days, from a failed release's deploy until service was back: the rollback deploy, "
            "the next good deploy, the release that shipped the revert or fix, or the incident issue closing. A fix committed but "
            "not yet shipped restores nothing. Failures still not restored are not in the middle time; the report tells them "
            "apart. Needs 3 restores.",
            "Delivery", "hours", 1, 24, strict=True, minimum=RESTORE_MINIMUM),
)
# Note topics in Claude's review. A metric's own topic links its notes as examples; the rest stay useful context.
TOPICS = ("prompt", "paste", "steering", "loop", "plan", "check")


def round_half_up(value: float) -> int:
    """Python's round() sends halves to the even number, which looks wrong in a report."""
    return math.floor(value + 0.5)


def number_text(value: float, unit: str) -> str:
    """One decimal under 10 and whole numbers above, as a person would say it: "2.5 a week", "1 hour", "36 hours"."""
    shown = math.floor(value * 10 + 0.5) / 10 if value < 10 else round_half_up(value)
    text = f"{shown:g}" if shown < 10 else f"{shown:,.0f}"
    if shown == 1 and unit.endswith("s"):
        unit = unit[:-1]
    return f"{text} {unit}"


def _whole(metric: Metric, value: float) -> int:
    """An average exactly between two levels counts as the lower one: Advanced means more than half of the way there."""
    if metric.kind == LEVEL:
        return math.ceil(value - 0.5 - EPSILON)
    # Something that was seen never rounds down to "0%".
    if 0 < value < 1:
        return 1
    whole = round_half_up(value)
    # Just below a target never looks like the target, and nor does just above an "under" target: 2.6% under a target of
    # "under 3%" shows 2%.
    if metric.higher and value < metric.target - EPSILON and whole >= metric.target:
        return whole - 1
    if metric.strict and not metric.higher and value < metric.target - EPSILON and whole >= metric.target:
        return whole - 1
    return whole


def _show(metric: Metric, value: float) -> str:
    if metric.kind == NUMBER:
        return number_text(value, metric.unit)
    whole = _whole(metric, value)
    if metric.kind == LEVEL:
        return LEVELS[whole]
    if metric.kind == PERCENT and 0 < value < 1:
        # Under 1% keeps one decimal, so it never reads "1%" next to a target of "Under 1%".
        return f"{max(math.floor(value * 10 + 0.5) / 10, 0.1):g}%"
    return f"{whole}%"


def _or_better(metric: Metric, value: float) -> str:
    if metric.kind == LEVEL:
        return _show(metric, value)
    return f"{_show(metric, value)} or {'more' if metric.higher else 'less'}"


def reached(metric: Metric, value: float, goal: float | None = None) -> bool:
    """Whether a value meets a goal. Only the final target can be strict."""
    goal = metric.target if goal is None else goal
    if metric.kind == LEVEL:
        return _whole(metric, value) >= goal
    if metric.strict and goal == metric.target:
        return value > goal if metric.higher else value < goal
    return value >= goal - EPSILON if metric.higher else value <= goal + EPSILON


def _only_once(metric: Metric, value: float, total: int) -> bool:
    """Once is an accident, twice is a habit: a percentage that stands for a single instance meets the target, so a small
    month is never flagged for one."""
    return metric.once and round_half_up(value * total / 100) <= 1


def final_label(metric: Metric) -> str:
    if metric.strict:
        return f"{'Over' if metric.higher else 'Under'} {_show(metric, metric.target)}"
    if metric.target == (100 if metric.higher else 0):
        return _show(metric, metric.target)
    return _or_better(metric, metric.target)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def goal_for(metric: Metric, value: float | None, total: int, previous: Any = None) -> dict[str, Any]:
    """Where the person is now, next month's target and the final target.

    `total` is how many instances stand behind the value. `previous` is the target set last month.
    """
    target = final_label(metric)
    if value is None or total < metric.minimum:
        now = metric.unseen if value is None and metric.unseen and total >= metric.minimum else "Not enough data yet"
        return {"enough": False, "now": now, "next": None, "nextValue": None, "target": target, "met": False}
    highest = {PERCENT: 100, LEVEL: 2, NUMBER: math.inf}[metric.kind]
    if not _is_number(value) or not 0 <= value <= highest:
        raise ValueError(f"Invalid value for {metric.id}")
    now = _show(metric, value)

    def result(next_value: float, label: str | None = None, met: bool = False) -> dict[str, Any]:
        label = label or (target if next_value == metric.target else _or_better(metric, next_value))
        return {"enough": True, "now": now, "next": label, "nextValue": next_value, "target": target, "met": met}

    if reached(metric, value) or _only_once(metric, value, total):
        return result(metric.target, "Keep it", True)
    if metric.kind == LEVEL:
        return result(_whole(metric, value) + 1)
    # A missed target stays the same for another month. It never gets easier.
    if _is_number(previous) and not reached(metric, value, previous):
        return result(previous)
    if metric.whole:
        needed = math.ceil(metric.target * total / 100 - EPSILON)
        step = math.ceil((round_half_up(value * total / 100) + needed) / 2)
        return result(metric.target if step >= needed else step * 100 / total)
    start = round_half_up(value)
    if metric.direct or abs(start - metric.target) <= 10:
        return result(metric.target)
    middle = (start + metric.target) / 2
    return result(math.ceil(middle) if metric.higher else math.floor(middle))


def level_for(metric: Metric, value: float | None, total: int) -> dict[str, Any] | None:
    """Basic, Practicing or Advanced for one metric, with a score of 1, 2 or 3 that its card averages.

    None when there is too little evidence: the card then leaves this metric out."""
    if value is None or total < metric.minimum:
        return None
    if reached(metric, value) or _only_once(metric, value, total):
        name = "Advanced"
    elif metric.practicing is not None and reached(metric, value, metric.practicing):
        name = "Practicing"
    else:
        name = "Basic"
    return {"name": name, "score": LEVELS.index(name) + 1, "closeTo": _close_to(metric, value, name)}


def _close_to(metric: Metric, value: float, name: str) -> str | None:
    """The next level up or down, when the value sits near a band's edge. A rating changes level halfway between two
    levels, and a percentage on its edge. Numbers, safety findings and metrics with no middle band are never "close":
    they are either there or not."""
    if metric.urgent or metric.kind == NUMBER or metric.practicing is None:
        return None
    best = 100 if metric.higher else 0
    if metric.kind != LEVEL and value == best:
        return None
    if metric.kind == LEVEL:
        edges, close = (1.5, 0.5), CLOSE_RATING
    else:
        edges, close = (metric.target, metric.practicing), CLOSE_POINTS
    if abs(value - edges[0]) <= close + EPSILON:
        return "Practicing" if name == "Advanced" else "Advanced"
    if edges[1] is not None and abs(value - edges[1]) <= close + EPSILON:
        return "Practicing" if name == "Basic" else "Basic"
    return None


def card_level(card: Card, levels: list[dict[str, Any] | None]) -> dict[str, Any]:
    """One card's level: the average score of its metrics, rounded down. Metrics without enough data are left out.

    `levels` holds one entry for each of the card's metrics. A card with no metrics yet is not measured; one whose
    metrics all lack data has not enough data. Cards are never combined into an overall level."""
    scores = [level["score"] for level in levels if level]
    name = LEVELS[math.floor(sum(scores) / len(scores) + EPSILON) - 1] if scores else None
    status = "level" if scores else "notEnough" if levels else "notMeasured"
    return {"id": card.id, "name": card.name, "question": card.question, "level": name, "status": status, "counted": len(scores), "of": len(levels)}


def progress_for(metric: Metric, value: float | None, previous: Any) -> dict[str, str] | None:
    """How this month compares with last month's number and target."""
    if value is None or not isinstance(previous, dict) or not _is_number(previous.get("value")) or not _is_number(previous.get("nextValue")):
        return None
    before, goal = previous["value"], previous["nextValue"]
    gain = (1 if metric.higher else -1) * (_whole(metric, value) - _whole(metric, before))
    margin = CLOSE_POINTS if metric.kind == PERCENT else 0
    status = "Target met" if reached(metric, value, goal) else "Improved" if gain > margin else "Slipped" if gain < -margin else "No change yet"
    label = final_label(metric) if goal == metric.target else _or_better(metric, goal)
    return {"name": metric.name, "change": f"{_show(metric, before)} to {_show(metric, value)}", "target": label, "status": status}
