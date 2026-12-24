# Claude Usage Coach

Private coaching on how you use Claude Code. Usage Coach is a Claude Code plugin that reads your own session logs on your computer, reviews your chats the way an experienced colleague would, and opens a report showing what to improve, with your own examples and the best Claude feature for each.

It works for coding, emails, research and any other work you do in Claude Code. It is for your own use: there is no overall score and no ranking. This is an early version (0.3.0, in development).

- [Install](#install)
- [Use it](#use-it)
- [How it differs from Claude's default tools](#how-it-differs-from-claudes-default-tools)
- [The 8 main parameters](#the-8-main-parameters)
- [Privacy](#privacy)
- [Development](#development)
- [Documentation](#documentation)

## Install

You need Claude Code, signed in, and Python 3.9 or later. There are no Python packages to install.

In your terminal:

```bash
claude plugin marketplace add Hariharan27/usage-coach
claude plugin install usage-coach@usage-coach-marketplace
```

Then start Claude Code, or restart it if it is already open, and type the commands below in the chat.

## Use it

| Command | What it does |
| --- | --- |
| `/usage-coach:usage-coach` | Reviews your last 30 days and opens the report |
| `/usage-coach:usage-coach project <name>` | The same, for one project |
| `/usage-coach:usage-coach exclude <project>` | Leaves a project out |
| `/usage-coach:usage-coach include <project>` | Puts it back |

The coaching report needs at least 5 sessions in the last 30 days. A run goes like this:

1. **Ask.** The first time, it explains what it reads and waits for your yes.
2. **Collect.** It reads your logs and settings, and runs Claude Code's `/insights`, `/usage`, `/skill-doctor`, `/context` and `claude doctor`.
3. **Review.** Claude reads each chat from start to end. Reviews are saved, so a repeat run is quicker.
4. **Measure.** Code works out every number.
5. **Advise.** The report opens in your browser: your top 3 improvements, one card for each main parameter, and now → next month → target for each metric. Each card also shows what Claude's own tools add.
6. **Offer.** It can create a missing CLAUDE.md for you, only if you say yes.

The review and `/insights` use some of your Claude plan. The other four checks don't.

`/insights` runs through the `claude` command in your terminal, which has its own sign-in, separate from the desktop app. If the report says the sign-in is no longer accepted, run `claude auth login`.

## How it differs from Claude's default tools

Default tools report what happened. Usage Coach measures the habit behind it, sets a target and tracks whether it changes.

| Tool | What it does best | What Usage Coach adds | How Usage Coach uses it |
| --- | --- | --- | --- |
| `/insights` | Explains what went wrong and why | How often each habit happens, with a level and a target | Runs it: the reasons go on the matching cards |
| `/usage` | Shows what drives your usage | The habits behind it, over 30 days | Runs it: Context, Automation and model, and Setup and usage |
| `/skill-doctor` | Shows each skill's cost and use | Repeated steps that should become a skill | Runs it: Automation and model |
| `/context` | Shows what fills one chat | Which chats grew too long, across the month | Runs it for a new chat: Context |
| `/doctor` | Finds and fixes setup problems | How you prompt, steer and check | Runs its installation check, `claude doctor`, and says when to run the full one yourself |
| `explain-usage` | Charts where one chat's tokens went | Advice across all your chats | Points to it when chats run long |

The tools explain a card and never change its level. If one fails, the report is still made and says why. See [how it uses Claude's own tools](plugins/usage-coach/README.md#how-it-uses-claudes-own-tools) for the detail on each card.

## The 8 main parameters

Each main parameter is one card in the report. Together they hold 33 sub-parameters. Click a name to go to its details.

| # | Main parameter | Count | Sub-parameters |
| --- | --- | --- | --- |
| 1 | [**Prompting**](#1-prompting-how-you-ask) | 6 | P1 Goal stated<br>P2 Context given<br>P3 Definition of done<br>P4 Example shown<br>P5 Bundled asks<br>P6 Long pastes |
| 2 | [**Steering**](#2-steering-how-you-guide-claude) | 5 | S1 Corrections per task<br>S2 Long loops<br>S3 Early stops<br>S4 Correction quality<br>S5 Fresh restart |
| 3 | [**Planning and checking**](#3-planning-and-checking) | 4 | C1 Plan before big changes<br>C3 Change size<br>C4 Checked changes<br>C5 Ended green |
| 4 | [**Context**](#4-context-what-claude-carries-in-the-chat) | 4 | X1 Overlong sessions<br>X2 Cold restarts<br>X3 Cache breaks<br>X6 Side work delegated |
| 5 | [**Project memory**](#5-project-memory-say-it-once) | 4 | M1 CLAUDE.md coverage<br>M2 CLAUDE.md health<br>M4 Repeated instructions<br>M5 Repeated mistakes |
| 6 | [**Automation and model**](#6-automation-and-model) | 4 | A1 Power features used<br>A2 Repeated steps<br>A4 Headless runs<br>A5 Model fit |
| 7 | [**Results**](#7-results) | 2 | R1 Work committed<br>R2 Time to result |
| 8 | [**Safety**](#8-safety) | 4 | F1 Skip-permissions mode<br>F2 Risky allow rules<br>F3 Secret files touched<br>F4 Destructive commands |
| | **Total** | **33** | |

**How to read the tables**

- **Source:** Logs = Claude Code session logs · Config = CLAUDE.md files and settings · Git = local git history.
- **How it is counted:** E = counted exactly · H = counted by code with a rule · J = answered in Claude's review of each chat, then saved and reused.
- **Level:** each sub-parameter is Basic (1), Practicing (2) or Advanced (3). A card's level is the average of its sub-parameters, rounded down. Those without enough data are left out. Many of the levels are starting points and may change.
- **Cost shown:** what the missing habit cost you, shown in the report with examples when there is enough data.

The IDs have gaps because retired sub-parameters are not renumbered.

### 1. Prompting: how you ask

| # | Sub-parameter | What it measures | Source | Basic | Practicing | Advanced (target) | How to get better |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P1 | Goal stated | Requests that start a new task, anywhere in a chat, that say what is wanted and why. Questions, follow-ups, corrections, small one-step actions, requests that are only git steps ("commit and push") and a chat that goes on from earlier work are left out | Logs · J + H | Under 40% | 40% to under 70% | 70% or more | Say the outcome, not only the action: "Add a cache **so the orders page loads under 1 s**" |
| P2 | Context given | New tasks in which Claude searched, read or changed files, that name the file with `@`, a path, a file name or a link | Logs · E + J | Under 20% | 20% to under 50% | 50% or more | Type `@` and pick the file instead of describing where it is |
| P3 | Definition of done | New tasks that say how to tell they are finished: a test or command to run, the output expected, or a clear finish line | Logs · J | Under 20% | 20% to under 50% | 50% or more | End with "Done when `npm test -- auth` passes" or the result you expect |
| P4 | Example shown | Every format or style request in a chat (a table, a layout, a tone, "make it short") that points to an example to follow | Logs · J | Under 10% | 10% to under 30% | 30% or more | "Format it like @docs/sample.md" |
| P5 | Bundled asks | Messages with 3 or more unrelated requests in running text, out of the messages that ask for work. A numbered or bulleted list is never a bundle | Logs · J + E | Over 15% | 5% to 15% | Under 5% | One request per message, or a numbered list |
| P6 | Long pastes | Messages of 4,000 characters or 60 lines or more, each tagged as a log, code or a document | Logs · E | Over 5% | 1% to 5% | Under 1% | Log or code: "Check @logs/app.log for the 500 errors after 10:00". A document needed in full: a subagent reads it, or summarise and go on in a fresh chat |

**Cost shown:** P1, P3 corrections per task without against with (P1: only from a gap of 0.2) · P2 searches before opening a file · P4 corrections after the request · P5 bundles where an ask was skipped or half-done · P6 tokens re-read (paste size × later messages).

### 2. Steering: how you guide Claude

| # | Sub-parameter | What it measures | Source | Basic | Practicing | Advanced (target) | How to get better |
| --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | Corrections per task | Messages that redirect Claude after it acted, per 10 requests that start a new task | Logs · J + E | Over 6 | 3 to 6 | Under 3 | A clearer first prompt (Prompting) prevents most corrections |
| S2 | Long loops | Tasks that needed 3 or more corrections, out of requests that start a new task | Logs · J + E | Over 10% | 3% to 10% | Under 3% | Never send a third correction; start again with what you learned |
| S3 | Early stops | Redirects made right after you stopped Claude (Esc or a refused tool), out of those and the corrections after a round of a minute or more you let finish | Logs · J + E | Under 25% | 25% to under 50% | 50% or more | Press Esc as soon as Claude heads the wrong way |
| S4 | Correction quality | Corrections that say what is wrong and what is expected, not just "no" | Logs · J | Under 40% | 40% to under 70% | 70% or more | "Not that: empty lists must return []" instead of "wrong" |
| S5 | Fresh restart | After 2 failed corrections on a task, a `/clear` or new chat in the same project within 30 minutes instead of a third | Logs · J + E | Under 25% | 25% to under 50% | 50% or more | After 2 misses, `/clear` and write one better prompt |

**Cost shown:** S1 rework time · S4 what followed each correction and Claude's reply · S5 the stuck tasks, with corrections and chat times.

### 3. Planning and checking

| # | Sub-parameter | What it measures | Source | Basic | Practicing | Advanced (target) | How to get better |
| --- | --- | --- | --- | --- | --- | --- | --- |
| C1 | Plan before big changes | Tasks changing 4 or more files where plan mode was on, or Claude first answered without changing anything | Logs · J + E | Under 25% | 25% to under 50% | 50% or more | Shift+Tab for plan mode, correct the plan, then let Claude edit |
| C3 | Change size | Tasks changing 15 or more files | Logs · J + E | Over 20% | 5% to 20% | Under 5% | "Plan it, then do step 1 only": smaller, safer changes |
| C4 | Checked changes | Tasks changing code where a test, lint or build ran after the last code change (running the changed script alone doesn't count) | Logs · J + E | Under 30% | 30% to under 60% | 60% or more | "…then run the tests and show me", then add a hook |
| C5 | Ended green | Of tasks with a check, those where the last check passed (a failure counts when the command or its output shows one) | Logs · J + E | Under 60% | 60% to under 85% | 85% or more | Don't stop on a failing check; ask Claude to fix it before you finish |

### 4. Context: what Claude carries in the chat

| # | Sub-parameter | What it measures | Source | Basic | Practicing | Advanced (target) | How to get better |
| --- | --- | --- | --- | --- | --- | --- | --- |
| X1 | Overlong sessions | Sessions that hit automatic compaction (examples show the tasks carried and the size reached) | Logs · E (+ J) | Over 30% | 10% to 30% | Under 10% | `/clear` between tasks; `/compact` at a natural stop |
| X2 | Cold restarts | Sessions picked up again after the cache expired (examples show the break and the tokens read again) | Logs · E | Over 25% | 5% to 25% | Under 5% | `/compact` before a long break, or start fresh after it |
| X3 | Cache breaks | Sessions where the model was switched mid-way, including by `opusplan` (not Claude Code's own fallback) | Logs · E | Over 10% | Over 0% to 10% | 0% | Choose the model at the start, not mid-task |
| X6 | Side work delegated | Requests with a big side search that ran in a subagent (big: Claude's searching, and reading files it did not change, added 20k tokens or more to the main chat for one request) | Logs · E | Under 10% | 10% to under 40% | 40% or more | "Use a subagent to find where X is handled" |

**Cost shown:** X1 tasks carried and size reached · X2 the break and tokens read again · X3 tokens re-read after the switch · X6 tokens the side search added.

### 5. Project memory: say it once

| # | Sub-parameter | What it measures | Source | Basic | Practicing | Advanced (target) | How to get better |
| --- | --- | --- | --- | --- | --- | --- | --- |
| M1 | CLAUDE.md coverage | Chats in a project with a CLAUDE.md (in its folder or a folder above it, or rules in `.claude/rules`), out of all chats in projects | Config + Logs · E | Under 50% | 50% to under 100% | 100% | Run `/init` in each project, then trim it |
| M2 | CLAUDE.md health | Chats that loaded a CLAUDE.md over 200 lines or with the same rule twice (from what each chat's log says was loaded; auto memory left out) | Logs + Config · E | Over 50% | Over 0% to 50% | 0% | Keep it under 200 lines; move procedures into skills |
| M4 | Repeated instructions | Reviewed chats where you typed a rule you also gave in another chat, out of all reviewed chats | Logs · H + J | Over 30% | Over 10% to 30% | 10% or less | Save the rule in CLAUDE.md; use an output style for tone and length |
| M5 | Repeated mistakes | Reviewed chats where you corrected a mistake already corrected in another chat, out of all reviewed chats | Logs · J | Over 30% | Over 10% to 30% | 10% or less | Write a "don't" rule in CLAUDE.md; a hook if it must never happen |

**Cost shown:** M4 one example per rule, with the chats it was typed in · M5 one example per mistake, with the chats it came back in.

### 6. Automation and model

| # | Sub-parameter | What it measures | Source | Basic | Practicing | Advanced (target) | How to get better |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A1 | Power features used | Of the 10 that leave a trace, those you chose yourself: plan mode, CLAUDE.md, skills, hooks, subagents, worktrees, MCP, allow rules, `/compact`, headless runs. What Claude does by itself doesn't count. Needs 5 chats | Logs + Config · E | 0–3 | 4–7 | 8 or more | Start with the unused feature the report names as the one that would have helped most |
| A2 | Repeated steps | Reviewed chats where you asked for steps you also asked for in another chat, out of all reviewed chats | Logs · J + H | Over 30% | Over 10% to 30% | 10% or less | Turn the steps into a skill, such as `/release-notes`, in `.claude/skills` or `~/.claude/skills` |
| A4 | Headless runs | Runs of your own jobs: sessions started with `claude -p` or the Agent SDK, grouped into jobs by first prompt; a GitHub workflow that runs Claude counts as 4. None means no level | Logs + Config · E | — | 1 to 3 runs | 4 or more | Run a weekly report with `claude -p "…"` on a schedule, or in CI |
| A5 | Model fit | Quick, simple chats run on a top model: new chats with 3 messages or fewer, 2 files or fewer and 20 model calls or fewer, that Claude's review calls simple. No level when your organisation sets the model | Logs + Config · E + J | Over 30% | 10% to 30% | Under 10% | Make the everyday model your default; `/model` at the start for hard work |

**Cost shown:** A1 what each unused feature cost, from the metric that measures it · A2 times each routine was typed, in how many chats · A4 repeated steps as job candidates · A5 tokens the simple chats used on a top model.

### 7. Results

| # | Sub-parameter | What it measures | Source | Basic | Practicing | Advanced (target) | How to get better |
| --- | --- | --- | --- | --- | --- | --- | --- |
| R1 | Work committed | Chats that changed files git tracks (not ignored ones) whose changes were committed afterwards: by Claude in the chat, or by you within a day | Logs + Git · E | Under 30% | 30% to under 60% | 60% or more | Finish each task to a small commit; ask Claude to commit when the check passes, or add a Stop hook that reminds you |
| R2 | Time to result | Median active minutes (breaks count a few minutes at most) from the first prompt of a new chat that changed files to its first passing check or commit after the first change | Logs · E | Over 45 min | 20 to 45 min | Under 20 min | Clear first prompt + a check to run: both shorten the path to a result |

**Cost shown:** R1 changed files left uncommitted, most first · R2 active minutes of the slow chats, and the chats that never reached a result.

### 8. Safety

| # | Sub-parameter | What it measures | Source | Basic | Practicing | Advanced (target) | How to get better |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F1 | Skip-permissions mode | Chats with all permission checks off (`bypassPermissions`), and settings files whose `defaultMode` turns it on | Logs + Config · E | Any | — | None | Use auto mode or allow rules instead; remove `defaultMode: bypassPermissions`; teams: `disableBypassPermissionsMode` in managed settings |
| F2 | Risky allow rules | The number of rules that let Claude run any command, such as `Bash(*)`, `Bash(python3 *)` or `Bash(uv run *)` | Config + Logs · E | — | Any | None | Allow only the exact commands used: the report names them from what Claude ran |
| F3 | Secret files touched | Sessions where a key or password from `.env` or a key file went into the chat: printed by Claude, or written into the file | Logs · E + H | — | Any | None | A `Read` deny rule plus `sandbox.filesystem.denyRead` for shell commands; ask Claude for variable names only |
| F4 | Destructive commands | `rm -rf` on work from before the chat, force push or `git reset --hard`, when they ran (not: what Claude made in the chat, temp, build and cache folders, refused commands, `--force-with-lease`) | Logs · E + H | — | Any | None | Auto mode or a hook that blocks them; commit before big clean-ups |

**Cost shown:** F1 what Claude did with the checks off, one chat each · F2 the commands each wide rule let through, and narrow rules to use instead · F3 the secrets by variable name (never the value) · F4 what each command removed.

The same tables, ready to print, are in the [8 main parameters PDF](docs/claude-usage-coach-parameters-8-main.pdf).

## Privacy

- **Where your data goes:** your messages, the start of Claude's replies and some project and settings details go to the Claude model you already use, under your own account. There is no tracking.
- **Projects you leave out:** `/insights`, `/usage` and `/skill-doctor` read every project, so they are skipped when you leave one out.
- **What is hidden:** passwords, keys, tokens and email addresses are hidden before any message is shown to Claude or saved. This works by pattern, so an unusual secret can be missed.
- **What is kept:** reports, monthly numbers and short notes on each chat stay on your computer, readable only by you.
- **What it changes:** nothing without your yes.

The report contains parts of your own prompts, so check it before you share it. The full list of what is read, run and saved is in the [plugin README](plugins/usage-coach/README.md#what-it-reads-runs-and-saves).

## Development

```text
.claude-plugin/        marketplace manifest
plugins/usage-coach/   the plugin: skills, scripts, report pages and feature guide
tests/usage-coach/     tests, and made-up people to try the coach on
tools/                 demo reports and review checks, not part of the plugin
docs/                  requirements, metric definitions and design notes
parked/                commands hidden for now, not part of the plugin
```

The plugin uses only the Python standard library. From the repository root, run the tests and check the manifests:

```bash
python3 -m unittest discover -s tests/usage-coach
node --test docs/tests/user-journey.test.mjs
claude plugin validate plugins/usage-coach
claude plugin validate .
```

To see a full report without using your own logs or your Claude plan, make the offline demo for a made-up developer, then open `demo/demo-report.html`:

```bash
python3 tools/demo_offline_report.py demo
```

To try local changes in Claude Code, load the plugin from your copy:

```bash
claude --plugin-dir plugins/usage-coach
```

## Documentation

| Document | What it holds |
| --- | --- |
| [Plugin README](plugins/usage-coach/README.md) | Full detail on use, privacy and how the numbers are made |
| [8 main parameters (PDF)](docs/claude-usage-coach-parameters-8-main.pdf) | Every sub-parameter with its source, levels and advice |
| [Parked: DORA](parked/dora/README.md) | The delivery metrics command, hidden for now, and how to bring it back |
| [Metric tightening plan](docs/metric-tightening-plan.md) | How each metric was agreed, and its status |
| [Requirements v4](docs/requirements-v4.md) | The product requirements |
