# Usage Coach

Private coaching on how you use Claude Code. Usage Coach reads your own Claude Code logs on your computer, reviews your chats the way an experienced colleague would, and opens a report that shows:

- your **top improvements**, with your own examples and a better way to ask
- **where you are now → next month's target → the final target** for each metric
- **detailed coaching**: why it matters for you, what to do step by step, and a ready CLAUDE.md to copy for projects that don't have one
- the **best Claude feature** for each one, how to use it, and a link to the Claude docs
- a separate **metric and feature guide** (`usage-coach-guide.html`, next to the report): what each metric measures and why it matters, and what its best feature is, with its pros and a before-and-after example. Click ⓘ next to any metric to open it. It holds nothing about you, so you can share it with your team

It works for coding, emails, research and any other work you do in Claude Code. This is an early version. It looks at 43 things, grouped into 9 cards:

| Card | What it looks at |
| --- | --- |
| **Prompting** (6) | Goal stated, context given, definition of done, example shown, bundled asks, long pastes |
| **Steering** (5) | Corrections per session, long loops, early stops, correction quality, fresh restart |
| **Planning and checking** (6) | Plan before big changes, explore before edit, change size, checked changes, ended green, tool errors |
| **Context** (6) | Overlong sessions, cold restarts, cache breaks, cache efficiency, unused MCP servers, side work delegated |
| **Project memory** (5) | CLAUDE.md coverage, CLAUDE.md health, kept up to date, repeated instructions, repeated mistakes |
| **Automation and model** (5) | Power features used, repeated steps, skills and hooks in use, headless runs, model fit |
| **Results** (2) | Work committed, time to result |
| **Safety** (4) | Skip-permissions mode, risky allow rules, secret files touched, destructive commands |
| **Delivery (DORA)** (4) | Deployment frequency, lead time for changes, change failure rate, time to restore service |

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
| **Reads** | Your session logs in `~/.claude/projects`, the results `/insights` saves in `~/.claude/usage-data`, your personal `~/.claude/CLAUDE.md`, whether each project you worked in has a CLAUDE.md file, and the allow rules and hooks in your own and those projects' settings. The names of the MCP servers in `~/.claude.json` and each project's `.mcp.json`, never their keys. The names of the skills you added in `~/.claude/skills` and each project's `.claude/skills`, and of the plugins in `~/.claude/plugins/installed_plugins.json`, never what they hold. The length of each CLAUDE.md, any line it repeats, and when it last changed. For delivery (DORA), the dates of the commits on the main branch of each git project you worked in over the last 90 days, read with read-only `git log`; commit messages are only checked for "Revert" or "hotfix" and never saved. For up to 3 projects without one: the names of the files in the top folder, the start of the README, and the commands in `package.json` |
| **Checks for safety** | Whether permission checks were off, and the names of secret files Claude opened or changed, such as `.env`. Never what is in them |
| **Runs** | `claude auth status`, to check that you are signed in, and `claude -p "/insights"`, at most once a day. It runs your browser to open the report |
| **Sends** | Your messages, the start of the Claude reply before each one, and the project details, allow rules, server names, repeated CLAUDE.md lines and secret file names above go to the Claude model you already use, under your own account. `/insights` does the same. Nothing goes anywhere else, and there is no tracking |
| **Saves** | Reports, monthly numbers and its own short notes on each chat, in the plugin's data folder, readable only by you. Temporary copies of messages are deleted when the report is made |
| **Changes** | Nothing by itself. It can suggest a CLAUDE.md, and creates it only if you say yes |

Passwords, keys, tokens and email addresses are hidden before any message is shown to Claude or saved. Hiding works by pattern, so an unusual secret can be missed. The report contains parts of your own prompts, so check it before you share it.

`/insights` reads every project. If you have left out any project, Usage Coach skips `/insights` and uses the logs alone.

If a run of `/insights` fails, your last `/insights` report is put back.

## How the numbers are made

Code counts what can be counted, such as overlong sessions, projects with a CLAUDE.md, cache use, features and safety. A secret file opened inside a script can be missed, and settings managed by a company are not checked. MCP connectors from your Claude account are not counted as unused. These show an exact number.

The rest needs understanding. Claude reads each chat from start to end and notes what slowed you down. There are no word lists, and nothing is tuned to one person, language or kind of work. These show a level (Basic, Practicing or Advanced) or the number of chats it was seen in, always with your own examples, because a percentage would look more exact than it is.

Two of these also use the logs: early stops counts when you stopped Claude, and model fit looks at which model answered, and how many messages and changed files a chat had.

The report groups everything into 9 cards: Prompting, Steering, Planning and checking, Context, Project memory, Automation and model, Results, Safety, and Delivery (DORA). Each metric is Basic, Practicing or Advanced, and each card's level is the average of its metrics, rounded down. Metrics without enough data (usually fewer than 5 instances) are left out, and there is no overall level. The report shows the level of every metric next to its number, so you can see what puts a card where it is. Delivery counts every merge or commit on each repository's main branch as a release.

The notes are saved, so running again on the same chats gives the same result.

It is for your own use. It has no overall score and no ranking.

## Development

The plugin uses only the Python standard library. From the repository root:

```bash
python3 -m unittest discover -s tests/usage-coach
claude plugin validate plugins/usage-coach
```
