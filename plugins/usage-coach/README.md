# Usage Coach

Private coaching on how you use Claude Code. Usage Coach reads your own Claude Code logs on your computer, reviews your chats the way an experienced colleague would, and opens a report that shows:

- your **8 parameters** at the top, each with its level and how many of its targets are met
- **one card for each parameter**: its score, what to work on first with your own examples and a better way to ask, and all its metrics
- your **top 3 improvements**, linked to their cards
- **where you are now → next month's target → the final target** for each metric
- **detailed coaching**: why it matters for you, what to do step by step, and a ready CLAUDE.md to copy for projects that don't have one
- the **best Claude feature** for each one, how to use it, and a link to the Claude docs
- **what Claude's own tools add** to each card, such as why corrections happened, and a short **Setup and usage** section for things that aren't habits
- a separate **metric and feature guide** (`usage-coach-guide.html`, next to the report): what each metric measures and why it matters, and what its best feature is, with its pros and a before-and-after example. Click ⓘ next to any metric to open it. It holds nothing about you, so you can share it with your team

It works for coding, emails, research and any other work you do in Claude Code. This is an early version. It looks at 33 things, grouped into 8 cards:

| Card | What it looks at |
| --- | --- |
| **Prompting** (6) | Goal stated, context given, definition of done, example shown, bundled asks, long pastes |
| **Steering** (5) | Corrections per task, long loops, early stops, correction quality, fresh restart |
| **Planning and checking** (4) | Plan before big changes, change size, checked changes, ended green |
| **Context** (4) | Overlong sessions, cold restarts, cache breaks, side work delegated |
| **Project memory** (4) | CLAUDE.md coverage, CLAUDE.md health, repeated instructions, repeated mistakes |
| **Automation and model** (4) | Power features used, repeated steps, headless runs, model fit |
| **Results** (2) | Work committed, time to result |
| **Safety** (4) | Skip-permissions mode, risky allow rules, secret files touched, destructive commands |

The bands for each one are in the repository's `docs/parameters-9-main-43-sub.md`.

## Use it

```text
/usage-coach:usage-coach
/usage-coach:usage-coach project <name>
/usage-coach:usage-coach exclude <project>
/usage-coach:usage-coach include <project>
```

The first run explains what it reads and waits for your yes. You need Python 3.9 or later (nothing else to install) and at least 5 sessions in the last 30 days.

## What it reads, runs and saves

| | What |
| --- | --- |
| **Reads** | Your session logs in `~/.claude/projects`, the results `/insights` saves in `~/.claude/usage-data`, your personal `~/.claude/CLAUDE.md`, whether each project you worked in has a CLAUDE.md file, and the allow rules and hooks in your own and those projects' settings. The names of the MCP servers in `~/.claude.json` and each project's `.mcp.json`, never their keys. The names of the skills you added in `~/.claude/skills` and each project's `.claude/skills`, and of the plugins in `~/.claude/plugins/installed_plugins.json`, never what they hold. The length of each CLAUDE.md, and any line it repeats. For up to 3 projects without one: the names of the files in the top folder, the start of the README, and the commands in `package.json` |
| **Checks for safety** | Whether permission checks were off, and the names of secret files Claude opened or changed, such as `.env`. Never what is in them |
| **Runs** | `claude auth status`, to check that you are signed in, and `claude -p "/insights"`, at most once a day. `/usage`, `/skill-doctor`, `/context` and `claude doctor`, which take a few seconds and use none of your plan. They run from the plugin's data folder, outside your projects. It runs your browser to open the report |
| **Sends** | Your messages, the start of the Claude reply before each one, and the project details, allow rules, server names, repeated CLAUDE.md lines and secret file names above go to the Claude model you already use, under your own account. `/insights` does the same. What the tools noted for a card is sent too, to write the advice. Nothing goes anywhere else, and there is no tracking |
| **Saves** | Reports, monthly numbers and its own short notes on each chat, in the plugin's data folder, readable only by you. Temporary copies of messages are deleted when the report is made |
| **Changes** | Nothing by itself. It can suggest a CLAUDE.md, and creates it only if you say yes |

Passwords, keys, tokens and email addresses are hidden before any message is shown to Claude or saved. Hiding works by pattern, so an unusual secret can be missed. The report contains parts of your own prompts, so check it before you share it.

`/insights`, `/usage` and `/skill-doctor` read every project. If you have left out any project, Usage Coach skips all three.

If a run of `/insights` fails, your last `/insights` report is put back, and Usage Coach uses the results already saved, leaving out notes on chats that have changed since. The report says why the run failed.

The usual reason is an expired sign-in for the `claude` command. The desktop app has its own sign-in, so the app can work while the command doesn't. Run `claude auth login` in a terminal, or type `/insights` in Claude Code yourself, then run Usage Coach again.

## How it uses Claude's own tools

The tools explain a card or point to a next step. Usage Coach works out every level first, from its own checks, so a tool can never change one. `/insights` also helps pick which Goal stated examples you see first: among requests that needed as many corrections, those from chats where it noted a misunderstood request. Each note names its tool and the period it covers.

| Card | Tool | What it adds |
| --- | --- | --- |
| Prompting | `/insights` | Chats where Claude misunderstood the request |
| Steering | `/insights` | Chats where Claude took a wrong approach |
| Planning and checking | `/insights` | Chats with buggy code, or more changes than asked for |
| Context | `/usage`, `/context` | What drives your usage, and what a new chat loads. When chats run long, how to look into one with `explain-usage` or `/context` |
| Project memory | `/insights`, `/doctor` | What went wrong where a mistake came back, and when to run `/doctor` on your CLAUDE.md |
| Automation and model | `/skill-doctor`, `/usage` | Skills you never used and the costliest one, and subagent models |
| Results | `/insights` | Whether chats reached their goal |
| Safety | None | Usage Coach's own checks only |

Installation problems from `claude doctor`, and other `/usage` findings, go in **Setup and usage**, with no level or target.

Anthropic doesn't document what these tools print or save, so a Claude Code update can change it. If one can't be read, takes too long or fails, the report is made without it, and **About this report** says why. `/insights` covers only some chats, so its notes say how many.

## How the numbers are made

Code counts what can be counted, such as overlong sessions, projects with a CLAUDE.md, cache use, features and safety. A secret file opened inside a script can be missed, and settings managed by a company are not checked. These show an exact number.

The rest needs understanding. Claude reads each chat from start to end and notes what slowed you down. Nothing is tuned to one person or kind of work, and there is one word list: code leaves requests that are only git steps in English, such as "commit and push", out of Goal stated. In another language they still count. These show a level (Basic, Practicing or Advanced) or the number of chats it was seen in, always with your own examples, because a percentage would look more exact than it is.

Two of these also use the logs: early stops counts when you stopped Claude, and model fit looks at which model answered, and how many messages and changed files a chat had.

The report groups everything into 8 cards: Prompting, Steering, Planning and checking, Context, Project memory, Automation and model, Results and Safety. Each metric is Basic, Practicing or Advanced, and each card's level is the average of its metrics, rounded down. The score on each card is that average, with Basic as 1, Practicing as 2 and Advanced as 3. Metrics without enough data (usually fewer than 5 instances) are left out, and there is no overall level. The report shows the level of every metric next to its number, so you can see what puts a card where it is.

The notes are saved, so running again on the same chats gives the same result.

It is for your own use. It has no overall score and no ranking.

## Development

The plugin uses only the Python standard library. From the repository root:

```bash
python3 -m unittest discover -s tests/usage-coach
claude plugin validate plugins/usage-coach
```
