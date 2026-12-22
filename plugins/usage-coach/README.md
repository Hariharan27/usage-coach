# Usage Coach

Private coaching on how you use Claude Code. Usage Coach reads your own Claude Code logs on your computer, reviews your chats the way an experienced colleague would, and opens a report that shows:

- your **8 parameters** at the top, each with its level and how many of its targets are met
- **one card for each parameter**: its score, what to work on first with your own examples and a better way to ask, and all its metrics
- your **top 3 improvements**, linked to their cards
- **where you are now → next month's target → the final target** for each metric
- **detailed coaching**: why it matters for you, what to do step by step, and a ready CLAUDE.md to copy for projects that don't have one
- the **best Claude feature** for each one, how to use it, and a link to the Claude docs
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

Delivery (DORA) — deployment frequency, lead time for changes, change failure rate and time to restore service — has its own command, `/usage-coach:dora`, because it is measured for each git project by that project's own release rules. See [Delivery (DORA)](#delivery-dora) below.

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
| **Runs** | `claude auth status`, to check that you are signed in, and `claude -p "/insights"`, at most once a day. It runs your browser to open the report |
| **Sends** | Your messages, the start of the Claude reply before each one, and the project details, allow rules, server names, repeated CLAUDE.md lines and secret file names above go to the Claude model you already use, under your own account. `/insights` does the same. Nothing goes anywhere else, and there is no tracking |
| **Saves** | Reports, monthly numbers and its own short notes on each chat, in the plugin's data folder, readable only by you. Temporary copies of messages are deleted when the report is made |
| **Changes** | Nothing by itself. It can suggest a CLAUDE.md, and creates it only if you say yes |

Passwords, keys, tokens and email addresses are hidden before any message is shown to Claude or saved. Hiding works by pattern, so an unusual secret can be missed. The report contains parts of your own prompts, so check it before you share it.

`/insights` reads every project. If you have left out any project, Usage Coach skips `/insights` and uses the logs alone.

If a run of `/insights` fails, your last `/insights` report is put back.

## How the numbers are made

Code counts what can be counted, such as overlong sessions, projects with a CLAUDE.md, cache use, features and safety. A secret file opened inside a script can be missed, and settings managed by a company are not checked. These show an exact number.

The rest needs understanding. Claude reads each chat from start to end and notes what slowed you down. There are no word lists, and nothing is tuned to one person, language or kind of work. These show a level (Basic, Practicing or Advanced) or the number of chats it was seen in, always with your own examples, because a percentage would look more exact than it is.

Two of these also use the logs: early stops counts when you stopped Claude, and model fit looks at which model answered, and how many messages and changed files a chat had.

The report groups everything into 8 cards: Prompting, Steering, Planning and checking, Context, Project memory, Automation and model, Results and Safety. Each metric is Basic, Practicing or Advanced, and each card's level is the average of its metrics, rounded down. The score on each card is that average, with Basic as 1, Practicing as 2 and Advanced as 3. Metrics without enough data (usually fewer than 5 instances) are left out, and there is no overall level. The report shows the level of every metric next to its number, so you can see what puts a card where it is.

The notes are saved, so running again on the same chats gives the same result.

It is for your own use. It has no overall score and no ranking.

## Delivery (DORA)

```text
/usage-coach:dora
/usage-coach:dora project <name>[, <name>]
/usage-coach:dora setup <name>
```

The four DORA metrics for each git project you worked in with Claude Code, over the last 90 days. The first time, Claude asks for each project, one question at a time:

1. **How does the project reach its users?** A Jenkins job, a GitHub Actions workflow or GitHub deployments (each to the environment you name, production suggested), every merge to main, a version tag (such as `v*`), a push to a deploy branch, a GitHub release, or "not deployed" (the project is skipped). A deploy tool is offered first when the project has one, since its deploy history is the best evidence.
2. **Which branch is production?**
3. **How do you spot a failed release?** A revert or hotfix commit within 7 days, a merge of a hotfix branch, your own keywords, or a GitHub issue with an incident label. Whatever the answer, a revert blames the release that shipped the commit it names, and a deploy tool's rollbacks and deploys that broke after they went out count too. Commits starting with `fix:` count only if you add them as a keyword. Change failure rate needs 5 releases, and shows no level when your rule matched nothing at all.

When service was restored isn't asked: it is read from the evidence. **Time to restore** runs from the failed release's deploy to the deploy that brought service back (the rollback, the next good deploy, or the release that shipped the revert or fix), or to the incident issue closing. A fix committed but not yet shipped restores nothing. Failures still broken aren't in the middle time; the report lists them with how long they have been open. It needs 3 restores for a middle time and a level, and your own column with and without Claude goes by who made the fix.

Releases are counted from the best evidence that can be read, and the report names it:

- **Level 1, deploy history:** successful runs of the Jenkins job or the GitHub Actions workflow, or successful GitHub deployments. Each deploy ships every commit since the one before it.
- **Level 2, pipeline trigger and git:** when the deploy history can't be read but the workflow file or Jenkinsfile shows that every push or PR merge deploys, those events in git stand for the deploys.
- **Level 3, git and your answers:** otherwise, with a note when the pipeline is started by hand or on a schedule.

**Lead time** is read for each commit: from when it was written (its author time, which a rebase keeps) to when the release that first shipped it reached the chosen environment, as a median. Merge commits carry no work and are left out. With a deploy history it is also told in two parts, written to merged and merged to deployed. A squash merge starts at its PR's first commit only when the project's answers already read GitHub; otherwise the report notes that squash-merged changes may read shorter.

Only new code counts: a re-run, re-tag or redeploy of a commit already released isn't a release, and failed or aborted runs never are. Commits that land together (a merge, or a PR merged by rebase or squash, which gives its commits one commit time) count once. A Jenkins build marked UNSTABLE because a step after the deploy failed is a release and a failed deployment; other UNSTABLE builds are left out, and the report says how many.

The answers are saved, so later runs only ask whether the setup is still the same. The report, `dora-YYYY-MM-DD.html`, has one section for each project: its level, and each metric with now → next month → target. Projects are never added together, since their rules differ.

Under each project, **your releases with and without Claude** sit next to the team's numbers. A release is yours when it shipped a commit with your git email, and with Claude when Claude made one of those commits in your chats (matched by time, so rebases still count), the commit has Claude's `Co-Authored-By` line, or it touched a file Claude changed in the day before. These columns show numbers only (the level and targets are the team's), need 3 releases each, and get a line saying which did better. Work that hasn't reached the production branch yet doesn't count, and a squash made by hand more than a day after Claude's last change, with no co-author line, counts as without Claude. A month is only compared with an earlier one measured by the same rules.

| | What |
| --- | --- |
| **Reads** | The folders of your Claude Code chats of the last 90 days, to find the git projects. For each chosen project: commit, branch and tag dates with read-only `git` (`log`, `for-each-ref`, `rev-list`, `rev-parse`, `remote get-url`). Commit subjects are checked for a revert, a hotfix or your keywords, and a revert's message for the commit it names, commit authors are compared with your git email, and Claude's co-author line is looked for; none of these is saved. From your chats: when Claude committed and which files it changed, kept only until the report is made |
| **GitHub** | Only for the GitHub answers: releases, deployments and their status, and the open and close dates of issues with your incident label, read with `gh api` (GET only) under your own sign-in. Issue titles are never asked for. If `gh` is missing, not signed in or fails, the project is measured from git instead, and the report says so |
| **Jenkins** | Only for the Jenkins answer: the job's build list (number, time, result, built commit) and, for UNSTABLE builds, its stage names and results, with GET calls to the address you gave. The sign-in comes from `JENKINS_USER` and `JENKINS_TOKEN` (an API token) in the environment Claude Code runs in, and is never saved, logged or shown. It is only sent over https, or over plain http to localhost or a private-network address, and redirects are never followed. Without them, or when Jenkins fails, the project is measured from git, and the report says why. The Jenkinsfile or workflow file is read from the production branch only for its trigger |
| **Saves** | Your answers (`dora.json`), the monthly numbers (`dora-snapshots/`) and the reports, in the plugin's data folder, readable only by you |
| **Changes** | Nothing. It never fetches, pushes or writes to a repository |

Fetch a repository first if you want releases made on another computer to count: the check reads only what is in your copy.

## Development

The plugin uses only the Python standard library. From the repository root:

```bash
python3 -m unittest discover -s tests/usage-coach
claude plugin validate plugins/usage-coach
```
