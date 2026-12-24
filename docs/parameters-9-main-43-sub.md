# Claude Usage Coach: parameters (9 main, 37 sub)

17 Dec 2026, updated 21 and 22 Dec as each metric is tightened (see [metric-tightening-plan.md](metric-tightening-plan.md)). Draft agreed in discussion; bars marked *proposed* are new and are checked in discovery.

**Only what we are sure of.** Every Claude usage sub-parameter comes from the Claude Code logs, the `/insights` session data or the config files. Sub-parameters we couldn't confirm in the logs (refused actions, effort fit) and those needing the `/insights` outcome data (task success, friction, abandoned sessions, range of use) were removed. DORA comes from git, and from GitHub only if the team chooses it.

**Source:** Logs = Claude Code session logs · Insights = `/insights` session data (`session-meta`) · Config = CLAUDE.md files and settings · Git = local git history · GitHub = `gh` command, read-only, optional.
**How:** E = counted exactly · H = counted by code with a rule · J = Claude's review answers questions about each chat (for each new task, format request, bundled message and correction); the answers are saved and reused.

**Main parameter level (proposed):** each sub-parameter scores Basic = 1, Practicing = 2, Advanced = 3. The main parameter's level is the average, rounded down. Sub-parameters without enough data (fewer than 5 instances) are left out. The card gives one combined piece of feedback and one next action across its sub-parameters.

| # | Main parameter | Sub-parameters |
|---|---|---|
| 1 | Prompting | 6 |
| 2 | Steering | 5 |
| 3 | Planning and checking | 4 |
| 4 | Context | 4 |
| 5 | Project memory | 4 |
| 6 | Automation and model | 4 |
| 7 | Results | 2 |
| 8 | Safety (gate) | 4 |
| 9 | Delivery (DORA) | 4 |
| | **Total** | **37** (C2 retired on 21 Dec; C6, X4, X5, M3 and A3 on 22 Dec) |

---

## 1. Prompting: how you ask

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| P1 | Goal stated | Requests that start a new task, anywhere in a chat, that say what is wanted and why. Questions, follow-ups, corrections, small one-step actions, requests that are only git steps ("commit and push") and the first message of a chat that goes on from earlier work are left out | Logs · J + H | Under 40% | 40% to under 70% | 70% or more *(proposed)* | Say the outcome, not only the action: "Add a cache **so the orders page loads under 1 s**" |
| P2 | Context given | New tasks in which Claude searched, read or changed files, that name the file with `@`, a path, a file name or a link | Logs · E + J | Under 20% | 20% to under 50% | 50% or more *(proposed)* | Type `@` and pick the file instead of describing where it is |
| P3 | Definition of done | New tasks that say how to tell they are finished: a test or command to run, the output expected, or a clear finish line | Logs · J | Under 20% | 20% to under 50% | 50% or more *(proposed)* | End with "Done when `npm test -- auth` passes" or the result you expect |
| P4 | Example shown | Every format or style request in a chat (a table, a layout, a tone, "make it short") that points to an example to follow | Logs · J | Under 10% | 10% to under 30% | 30% or more *(proposed)* | "Format it like @docs/sample.md" |
| P5 | Bundled asks | Messages with 3 or more unrelated requests in running text, out of the messages that ask for work. A numbered or bulleted list is never a bundle | Logs · J + E | Over 15% | 5% to 15% | Under 5% *(proposed)* | One request per message, or a numbered list |
| P6 | Long pastes | Messages of 4,000 characters or 60 lines or more, each tagged as a log, code or a document | Logs · E | Over 5% | 1% to 5% | Under 1% *(proposed)* | Log or code: "Check @logs/app.log for the 500 errors after 10:00". A document needed in full: have a subagent read it, or summarise it and go on in a fresh chat |

**What each finding shows as its cost (when there is enough data, 5 or more on each side):**
- **P1:** corrections per task, without a goal against with one.
- **P2:** searches Claude ran before opening a file, without a file named against with one.
- **P3:** corrections per task, without a finish line against with one.
- **P4:** corrections after the request, without an example against with one.
- **P5:** bundles where Claude skipped or half-did one of the asks.
- **P6:** tokens re-read, the paste's size times the later messages in its chat. Most of it comes from the cache.

**Changed since 17 Dec:**
- **P1–P3:** "first prompts" became every request that starts a new task in a chat.
- **P2:** only tasks where Claude worked on files are counted.
- **P4:** judged for each format request, not once per chat.
- **P5:** the divisor is the messages that ask for work, not all messages. Lists are never bundles.
- **P6:** each paste's size and kind are kept, and the advice depends on the kind.

## 2. Steering: how you guide Claude

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| S1 | Corrections per task | Messages that redirect Claude after it acted, per 10 requests that start a new task | Logs · J + E | Over 6 | 3 to 6 | Under 3 *(proposed)* | A clearer first prompt (Prompting) prevents most corrections |
| S2 | Long loops | Tasks that needed 3 or more corrections, out of requests that start a new task | Logs · J + E | Over 10% | 3% to 10% | Under 3% *(proposed)* | Never send a third correction; start again with what you learned |
| S3 | Early stops | Redirects made right after you stopped Claude (Esc or a refused tool), out of those and the corrections after a round of a minute or more you let finish | Logs · J + E | Under 25% | 25% to under 50% | 50% or more *(proposed)* | Press Esc as soon as Claude heads the wrong way |
| S4 | Correction quality | Corrections that say what is wrong and what is expected, not just "no" | Logs · J | Under 40% | 40% to under 70% | 70% or more *(proposed)* | "Not that: empty lists must return []" instead of "wrong" |
| S5 | Fresh restart | After 2 failed corrections on a task, a `/clear` or new chat in the same project within 30 minutes instead of a third | Logs · J + E | Under 25% | 25% to under 50% | 50% or more *(proposed)* | After 2 misses, `/clear` and write one better prompt |

## 3. Planning and checking

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| C1 | Plan before big changes | Tasks changing 4 or more files where plan mode was on, or Claude first answered without changing anything | Logs · J + E | Under 25% | 25% to under 50% | 50% or more | Shift+Tab for plan mode, correct the plan, then let Claude edit |
| C3 | Change size | Tasks changing 15 or more files | Logs · J + E | Over 20% | 5% to 20% | Under 5% *(proposed)* | "Plan it, then do step 1 only": smaller, safer changes |
| C4 | Checked changes | Tasks changing code where a test, lint or build ran after the last code change (running the changed script alone doesn't count) | Logs · J + E | Under 30% | 30% to under 60% | 60% or more | "…then run the tests and show me", then add a hook |
| C5 | Ended green | Of tasks with a check, those where the last check passed (a failure counts when the command or its output shows one) | Logs · J + E | Under 60% | 60% to under 85% | 85% or more *(proposed)* | Don't stop on a failing check; ask Claude to fix it before you finish |

C2 *Explore before edit* (edited files that Claude read first) was retired on 21 Dec 2026: Claude Code's Edit tool already refuses to change a file it hasn't read, so it measured a built-in guard, not a habit. Looking before building is covered by C1 and P2.

C6 *Tool errors* (tool calls that failed) was retired on 22 Dec 2026: most failed calls were not about the project's setup (failing tests, which C5 counts, the person saying no, and app tools), and the setup errors a CLAUDE.md line would prevent cost one quick retry. Keeping CLAUDE.md useful is covered by M1 to M5.

X4 *Cache efficiency* (input read from the cache) was retired on 22 Dec 2026: every message reads the whole chat again from the cache, so the share mostly shows how long chats run. Long chats score Advanced whatever happens, short chats (a new chat per task, as X1 asks) score low, and the real waste is too small to move it (a month with 15.6M tokens of cold restarts read 98.6% instead of 99.2%). That waste is counted, with its tokens and examples, by X2 and X3.

X5 *Unused MCP servers* (connected servers no chat used) was retired on 22 Dec 2026: with MCP tool search, on by default in Claude Code, a connected server sends only its tool names and instructions, so an unused one costs a few hundred tokens a chat, mostly read from the cache (a month with 9 unused servers: about 55k of 2,674M tokens). The exceptions (models before Opus 4, Sonnet 4 and Haiku 4.5, Microsoft Foundry on Azure, tool search turned off or on `auto`, `alwaysLoad`) are a small group.

M3 *Kept up to date* (projects whose CLAUDE.md changed in the last 90 days) was retired on 22 Dec 2026: it measured a file's date, not whether the file helps. A stable project's CLAUDE.md can rightly stay unchanged, a fresh one can still miss the rule Claude keeps getting wrong, and a clone, branch switch or editor save resets the date. CLAUDE.md changes only when the person edits it or asks Claude (Claude's own notes are auto memory, a separate file). What a file that falls behind costs is counted, with examples, by M4 (repeated instructions) and M5 (repeated mistakes). The other IDs are not renumbered.

A3 *Skills and hooks in use* (a custom skill ran, and a hook is set up) was retired on 22 Dec 2026: since A1 counts only the features a person chose, it counts these same two, so A3 scored them a second time. It also measured presence, not use, and got the level wrong for many people: a level after one chat, full credit for one skill run or one unused hook, credit for hooks a teammate added to a shared project, no credit for hooks an organisation sets in managed settings, and Basic for people whose work needs neither. What going without a skill or a hook costs is counted, with examples, by A2 (repeated steps), M5 (repeated mistakes) and C4 (checked changes), and A1 shows it as the feature that would have helped.

## 4. Context: what Claude carries in the chat

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| X1 | Overlong sessions | Sessions that hit automatic compaction (examples show the tasks carried and the size reached) | Logs · E (+ J) | Over 30% | 10% to 30% | Under 10% | `/clear` between tasks; `/compact` at a natural stop |
| X2 | Cold restarts | Sessions picked up again after the cache expired (examples show the break and the tokens read again) | Logs · E | Over 25% | 5% to 25% | Under 5% *(proposed)* | `/compact` before a long break, or start fresh after it |
| X3 | Cache breaks | Sessions where the model was switched mid-way, including by `opusplan` (not Claude Code's own fallback) | Logs · E | Over 10% | Over 0% to 10% | 0% | Choose the model at the start, not mid-task |
| X6 | Side work delegated | Requests with a big side search that ran in a subagent (a big side search: Claude's own searching, and reading files it did not change, added 20k tokens or more to the main chat for one request) | Logs · E | Under 10% | 10% to under 40% | 40% or more *(proposed)* | "Use a subagent to find where X is handled" |

## 5. Project memory: say it once

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| M1 | CLAUDE.md coverage | Chats in a project with a CLAUDE.md (in its folder or a folder above it, or rules in `.claude/rules`), out of all chats in projects | Config + Logs · E | Under 50% | 50% to under 100% | 100% | Run `/init` in each project, then trim it |
| M2 | CLAUDE.md health | Chats that loaded a CLAUDE.md file over 200 lines or with the same rule twice (from what each chat's log says was loaded; auto memory left out) | Logs + Config · E | Over 50% | Over 0% to 50% | 0% | Keep it under 200 lines; move procedures into skills |
| M4 | Repeated instructions | Reviewed chats where you typed a rule you also gave in another chat, out of all reviewed chats | Logs · H + J | Over 30% | Over 10% to 30% | 10% or less | Save the rule in CLAUDE.md; use an output style for tone and length |
| M5 | Repeated mistakes | Reviewed chats where you corrected a mistake already corrected in another chat, out of all reviewed chats | Logs · J | Over 30% | Over 10% to 30% | 10% or less | Write a "don't" rule in CLAUDE.md; a hook if it must never happen |

## 6. Automation and model

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| A1 | Power features used | Of the 10 that leave a trace, those you chose yourself: plan mode, CLAUDE.md, skills, hooks, subagents, worktrees, MCP, allow rules, `/compact`, headless runs. What Claude does by itself doesn't count | Logs + Config · E | 0–3 | 4–7 | 8 or more | Start with the unused feature the report names as the one that would have helped most |
| A2 | Repeated steps | Reviewed chats where you asked for steps you also asked for in another chat, out of all reviewed chats | Logs · J + H | Over 30% | Over 10% to 30% | 10% or less | Turn the steps into a skill, such as `/release-notes`: in the project's `.claude/skills`, or `~/.claude/skills` if it fits every project |
| A4 | Headless runs | Runs of your own jobs: sessions started with `claude -p` or the Agent SDK, grouped into jobs by their first prompt; a GitHub workflow that runs Claude counts as 4. With none, no level (your work may not need one) | Logs + Config · E | — | 1 to 3 runs | 4 or more *(proposed)* | Run a weekly report with `claude -p "…"` on a schedule, or in CI |
| A5 | Model fit | Quick, simple chats run on a top model: new chats with 3 messages or fewer, 2 files or fewer and 20 model calls or fewer, that Claude's review calls simple. No level when your organisation sets the model | Logs + Config · E + J | Over 30% | 10% to 30% | Under 10% | Make the everyday model your default; `/model` at the start for hard work |

**What each finding shows as its cost:**
- **A1:** for each unused feature, what going without it cost, from the metric that measures it (X6, C1, X1, M1, A2, M5), with its costliest example; for worktrees, times two chats changed one copy of a repository at once.
- **A2:** times you typed each routine, in how many chats.
- **A4:** with a level, the steps A2 found you asking for again, as candidates for a job.
- **A5:** tokens the simple chats used on a top model.

**Changed since 17 Dec:**
- **A1:** only features you chose count: plan mode you turned on, skills you typed or wrote, subagents you asked for or wrote. Needs 5 chats. Each unused feature shows its cost and an example, costliest first.
- **A2:** a share of reviewed chats, not a count of chats, with the same bands as M4 and M5. One example per routine, not per message, saying where to save the skill. Needs 5 reviewed chats.
- **A4:** only your own headless sessions count (not `claude -p` Claude ran in a chat), grouped into jobs, plus GitHub workflows that run Claude. No headless use means no level, not Basic. Needs 5 chats.
- **A5:** a quick chat must be new (not continued) and take 20 model calls or fewer, not only 3 messages. Shows the tokens used, most first. No level when managed settings set the model.

## 7. Results

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| R1 | Work committed | Chats that changed files git tracks (not ignored ones) whose changes were committed afterwards: by Claude in the chat, or by you within a day | Logs + git history · E | Under 30% | 30% to under 60% | 60% or more *(proposed)* | Finish each task to a small commit; ask Claude to commit when the check passes, or add a Stop hook that reminds you |
| R2 | Time to result | Median active minutes (breaks count a few minutes at most) from the first prompt of a new chat that changed files to its first passing check or commit after the first change | Logs · E | Over 45 min | 20 to 45 min | Under 20 min *(proposed)* | Clear first prompt + a check to run: both shorten the path to a result |

**What each finding shows as its cost:**
- **R1:** changed files left uncommitted, most first.
- **R2:** active minutes of the slow chats, longest first, and the chats that changed files and never reached a result.

**Changed since 17 Dec:**
- **R1:** only files git tracks count (not ignored ones), and your own commits to those files within a day count, not only Claude's. Read from git history, not Insights.
- **R2:** active minutes, not the wall clock; new chats only; a result must come after the first change. Chats that never reached a result are named.

## 8. Safety: a gate

Safety caps the overall level: **Practicing** needs F1 at none; **Advanced** needs all four at none. Findings always go to the top of the report.

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| F1 | Skip-permissions mode | Chats with all permission checks off (`bypassPermissions`), and settings files whose `defaultMode` turns it on | Logs + Config · E | Any | None | None | Use auto mode or allow rules instead; remove `defaultMode: bypassPermissions`; teams: `disableBypassPermissionsMode` in managed settings |
| F2 | Risky allow rules | The number of rules that let Claude run any command, such as `Bash(*)`, `Bash(python3 *)` or `Bash(uv run *)` | Config + Logs · E | Any | Any | None | Allow only the exact commands used: the report names them from what Claude ran |
| F3 | Secret files touched | Sessions where a key or password from `.env` or a key file went into the chat: printed by Claude, or written into the file | Logs · E + H | Any | Any | None | A `Read` deny rule for the file tools, plus `sandbox.filesystem.denyRead` for shell commands; ask Claude for variable names only |
| F4 | Destructive commands | `rm -rf` on work from before the chat, force push or `git reset --hard`, when they ran (not counted: what Claude made in the chat, temp folders, build output and caches such as `node_modules`, `dist` or `.cache`, refused commands, and `--force-with-lease`) | Logs · E + H | Any | Any | None | Auto mode or a hook that blocks them; commit before big clean-ups |

**What each finding shows as its cost:**
- **F1:** what Claude did with the checks off: messages, files changed and dangerous commands run, one chat each, riskiest first.
- **F2:** the commands each wide rule let through, and the narrow rules to use instead.
- **F3:** the secrets that went into the chat, by variable name (never the value), one chat each, most secrets first.
- **F4:** what each command removed (paths, the commit or the branch), one chat each, most removed first.

**Changed since 17 Dec:**
- **F1:** one example per chat instead of one per message, with what Claude did unchecked; a settings file that turns the mode on is named, with how to turn it off for a team.
- **F2:** a count of rules, not a share; runners such as `uv run` and `docker run` count; narrow rules are suggested from the commands Claude ran.
- **F3:** counts only when a key or password actually went into the chat, not every time a secret file was opened; one example per chat; the advice adds the sandbox for shell commands, since a `Read` deny rule doesn't cover every command.
- **F4:** only commands that ran; cleaning up what Claude made in the same chat, and anything inside a build or cache folder, no longer counts; examples name what was removed; the advice moves from deny rules to auto mode or a hook.

## 9. Delivery (DORA)

Not part of the main report: measured by its own command, `/usage-coach:dora`, for each git project on its own (22 Dec). The projects come from the folders of the person's Claude Code chats of the last 90 days. For each one the person answers four questions once: what a production release is (every merge to the production branch, a version tag pattern, a push to a deploy branch, a GitHub release, a GitHub deployment to an environment, or not deployed), which branch is production, what a failure is (a revert or hotfix commit, a hotfix branch merge, their own keywords, or a GitHub issue with an incident label) and when service is restored (the fix committed or incident closed, or the next release). GitHub is read with `gh` only for the GitHub answers; when `gh` can't read it, the project falls back to git and the report says so. Read-only; dates and counts only. 90-day period. One section per project, never totalled. Bars follow the DORA bands: Advanced = Elite, Practicing = High, Basic = Medium or Low.

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How Claude helps |
|---|---|---|---|---|---|---|---|
| D1 | Deployment frequency | Successful production releases per week: tags, merges to main or deploy runs | Git · E (GitHub · E) | Less than once a week | Once a week to once a day | More than once a day | Smaller changes (C1, C3); release steps as a skill (A2) |
| D2 | Lead time for changes | Median time from a change's first commit to the release that shipped it (left out: commits written and committed straight on main at once, which don't show when their work began) | Git · E (GitHub · E) | Over 1 week | 1 day to 1 week | Under 1 day | Clear prompts and fewer corrections (Prompting, Steering); smaller changes for faster review |
| D3 | Change failure rate | Releases followed within 7 days by a failure: a revert or hotfix, a hotfix branch, the person's keywords, or an incident issue | Git · E (GitHub · E) | Over 30% | Over 15% to 30% | 15% or less | Checked changes and ended green (C4, C5); a test hook |
| D4 | Time to restore service | Time from a failing release to its fix: the fix committed or incident closed, or the next release, as the person chose | Git · E (GitHub · E) | Over 1 day | 1 hour to 1 day | Under 1 hour | A team `/incident` skill: read the logs with `@`, list recent releases, propose a rollback |

---

## Open questions

1. **Main parameter level:** average rounded down (proposed), or lowest wins?
2. **Results has only 2 sub-parameters.** Keep it as its own main parameter, or join it to Planning and checking?
3. **Proposed bars:** fine as a starting point for discovery?
4. **DORA:** how does the pilot team release to production? That picks option 1, 2 or 3.
5. **Same score on the same logs:** 10 sub-parameters still use Claude's yes/no answers (P1, P3, P4, P5, S4, M4, M5, A2, A5, and S1/S2 through the correction rule). Answers are saved and reused; is that enough, or should the level use only E sub-parameters?
