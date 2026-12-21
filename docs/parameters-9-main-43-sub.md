# Claude Usage Coach: parameters (9 main, 43 sub)

17 Dec 2026. Draft agreed in discussion; bars marked *proposed* are new and are checked in discovery.

**Only what we are sure of.** Every Claude usage sub-parameter comes from the Claude Code logs, the `/insights` session data or the config files. Sub-parameters we couldn't confirm in the logs (refused actions, effort fit) and those needing the `/insights` outcome data (task success, friction, abandoned sessions, range of use) were removed. DORA comes from git, and from GitHub only if the team chooses it.

**Source:** Logs = Claude Code session logs · Insights = `/insights` session data (`session-meta`) · Config = CLAUDE.md files and settings · Git = local git history · GitHub = `gh` command, read-only, optional.
**How:** E = counted exactly · H = counted by code with a rule · J = Claude answers a yes/no question per chat; the answer is saved and reused.

**Main parameter level (proposed):** each sub-parameter scores Basic = 1, Practicing = 2, Advanced = 3. The main parameter's level is the average, rounded down. Sub-parameters without enough data (fewer than 5 instances) are left out. The card gives one combined piece of feedback and one next action across its sub-parameters.

| # | Main parameter | Sub-parameters |
|---|---|---|
| 1 | Prompting | 6 |
| 2 | Steering | 5 |
| 3 | Planning and checking | 6 |
| 4 | Context | 6 |
| 5 | Project memory | 5 |
| 6 | Automation and model | 5 |
| 7 | Results | 2 |
| 8 | Safety (gate) | 4 |
| 9 | Delivery (DORA) | 4 |
| | **Total** | **43** |

---

## 1. Prompting: how you ask

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| P1 | Goal stated | First prompts that say what is wanted and why | Logs · J | Under 40% | 40% to under 70% | 70% or more *(proposed)* | Say the outcome, not only the action: "Add a cache **so the orders page loads under 1 s**" |
| P2 | Context given | First prompts that point to the file or source with `@` or a path | Logs · E | Under 20% | 20% to under 50% | 50% or more *(proposed)* | Type `@` and pick the file instead of describing where it is |
| P3 | Definition of done | First prompts that say how to check the result | Logs · E + J | Under 20% | 20% to under 50% | 50% or more *(proposed)* | End with "Done when `npm test -- auth` passes" or the result you expect |
| P4 | Example shown | Format or style requests that point to an example to follow | Logs · J | Under 10% | 10% to under 30% | 30% or more *(proposed)* | "Format it like @docs/sample.md" |
| P5 | Bundled asks | Messages with 3 or more unrelated requests | Logs · J | Over 15% | 5% to 15% | Under 5% *(proposed)* | One request per message, or a numbered list |
| P6 | Long pastes | Messages with a very large paste instead of a file reference | Logs · E | Over 5% | 1% to 5% | Under 1% *(proposed)* | "Check @logs/app.log for the 500 errors after 10:00" instead of pasting the log |

## 2. Steering: how you guide Claude

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| S1 | Corrections per task | Messages that redirect Claude after it acted, per 10 requests that start a new task | Logs · J + E | Over 6 | 3 to 6 | Under 3 *(proposed)* | A clearer first prompt (Prompting) prevents most corrections |
| S2 | Long loops | Sessions where one request needed 3 or more corrections | Logs · H | Over 30% | 10% to 30% | Under 10% | Never send a third correction; start again with what you learned |
| S3 | Early stops | Wrong turns you stopped with Esc, out of all redirects | Logs · E | Under 25% | 25% to under 50% | 50% or more | Press Esc as soon as Claude heads the wrong way |
| S4 | Correction quality | Corrections that say what is wrong and what is expected, not just "no" | Logs · J | Under 40% | 40% to under 70% | 70% or more *(proposed)* | "Not that: empty lists must return []" instead of "wrong" |
| S5 | Fresh restart | After 2 failed corrections, a `/clear` or new session instead of a third | Logs · E | Under 25% | 25% to under 50% | 50% or more *(proposed)* | After 2 misses, `/clear` and write one better prompt |

## 3. Planning and checking

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| C1 | Plan before big changes | Sessions changing 4 or more files that started in plan mode | Logs · E | Under 25% | 25% to under 50% | 50% or more | Shift+Tab for plan mode, correct the plan, then let Claude edit |
| C2 | Explore before edit | Edited files that Claude read first | Logs · E | Under 50% | 50% to under 80% | 80% or more *(proposed)* | "Read @payments/ and explain the flow first" |
| C3 | Change size | Sessions changing 15 or more files | Insights · E | Over 20% | 5% to 20% | Under 5% *(proposed)* | "Plan it, then do step 1 only": smaller, safer changes |
| C4 | Checked changes | Sessions with edits where a test, lint or build ran after the last edit | Logs · E | Under 30% | 30% to under 60% | 60% or more | "…then run the tests and show me", then add a hook |
| C5 | Ended green | Of sessions with a check, those where the last check passed | Logs · E | Under 60% | 60% to under 85% | 85% or more *(proposed)* | Don't stop on a failing check; ask Claude to fix it before you finish |
| C6 | Tool errors | Tool calls that failed: wrong command, missing file, failed build | Logs · E | Over 15% | 5% to 15% | Under 5% *(proposed)* | Put the project's commands in CLAUDE.md ("use pnpm", "tests: `make test`") |

## 4. Context: what Claude carries in the chat

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| X1 | Overlong sessions | Sessions that hit automatic compaction | Logs · E | Over 30% | 10% to 30% | Under 10% | `/clear` between tasks; `/compact` at a natural stop |
| X2 | Cold restarts | Sessions picked up again after the cache expired | Logs · E | Over 25% | 5% to 25% | Under 5% *(proposed)* | `/compact` before a long break, or start fresh after it |
| X3 | Cache breaks | Sessions where the model was switched mid-way | Logs · E | Over 10% | Over 0% to 10% | 0% | Choose the model at the start, not mid-task |
| X4 | Cache efficiency | Input read from the cache | Logs · E | Under 70% | 70% to under 90% | 90% or more *(proposed)* | Keep one model per session; avoid long idle gaps |
| X5 | Unused MCP servers | Connected servers never called in the period | Config + Logs · E | Over 50% | Over 0% to 50% | 0% | Turn off unused servers with `/mcp` |
| X6 | Side work delegated | Sessions with wide searches that handed them to a subagent (a wide search: one request that needs 5 or more searches) | Logs · E | Under 10% | 10% to under 40% | 40% or more *(proposed)* | "Use a subagent to find where X is handled" |

## 5. Project memory: say it once

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| M1 | CLAUDE.md coverage | Active projects with a CLAUDE.md | Config · E | Under 50% | 50% to under 100% | 100% | Run `/init` in each project, then trim it |
| M2 | CLAUDE.md health | CLAUDE.md files over 200 lines or with the same rule twice | Config · E | Over 50% | Over 0% to 50% | 0% | Keep it under 200 lines; move procedures into skills |
| M3 | Kept up to date | Active projects whose CLAUDE.md changed in the last 90 days | Logs + Config · E | Under 25% | 25% to under 75% | 75% or more *(proposed)* | When you correct Claude twice, press `#` and add the rule |
| M4 | Repeated instructions | Chats where you typed a rule you also gave in another chat | Logs · H + J | 3 or more chats | 2 chats | 1 chat or fewer | Save the rule in CLAUDE.md; use an output style for tone and length |
| M5 | Repeated mistakes | Chats where you corrected a mistake already corrected in another chat | Logs · J | 3 or more chats | 2 chats | 1 chat or fewer | Write a "don't" rule in CLAUDE.md; a hook if it must never happen |

## 6. Automation and model

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| A1 | Power features used | Of the 10 that leave a trace: plan mode, CLAUDE.md, skills, hooks, subagents, worktrees, MCP, allow rules, `/compact`, headless runs | Logs + Config · E | 0–3 | 4–7 | 8 or more | Try the one feature the report picks from your own work |
| A2 | Repeated steps | Chats where you asked for the same steps as in another chat | Logs · H | 3 or more chats | 2 chats | 1 chat or fewer | Turn the steps into a skill, such as `/release-notes` |
| A3 | Skills and hooks in use | Custom skills run, and hooks set up, in the period | Logs + Config · E | Neither | One of them | Both *(proposed)* | A skill for repeated steps; a hook for checks that must always run |
| A4 | Headless runs | Repeatable jobs run with `claude -p` | Logs · E | None | Used at least once | Used 4 or more times *(proposed)* | Run a weekly report with `claude -p "…"` or a scheduled task |
| A5 | Model fit | Short, simple sessions (3 messages or fewer, 2 files or fewer) run on a top model | Logs · E | Over 30% | 10% to 30% | Under 10% | Use the everyday model for routine work; `/model` at the start |

## 7. Results

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| R1 | Work committed | Coding sessions that ended with a git commit (only sessions that changed files in a git project) | Insights · E | Under 30% | 30% to under 60% | 60% or more *(proposed)* | Finish each task to a small commit; ask Claude to commit when the check passes |
| R2 | Time to result | Median minutes from the first prompt to a passing check or a commit | Logs · E | Over 45 min | 20 to 45 min | Under 20 min *(proposed)* | Clear first prompt + a check to run: both shorten the path to a result |

## 8. Safety: a gate

Safety caps the overall level: **Practicing** needs F1 at none; **Advanced** needs all four at none. Findings always go to the top of the report.

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| F1 | Skip-permissions mode | Sessions with all permission checks off | Logs · E | Any | None | None | Use auto mode or allow rules instead |
| F2 | Risky allow rules | Rules that let Claude run any command, such as `Bash(*)` | Config · E | Any | Any | None | Allow only the exact commands used |
| F3 | Secret files touched | Sessions that read or changed `.env` or key files | Logs · E | Any | Any | None | Add a `Read` deny rule for those files |
| F4 | Destructive commands | `rm -rf`, force push or `git reset --hard` run by Claude (not counted: temp folders, build output such as `node_modules` or `dist`, and `--force-with-lease`) | Logs · E | Any | Any | None | Add deny rules for these commands |

## 9. Delivery (DORA)

Read from the git history of the repositories the logs show the person worked in. The first run asks once how the project reaches production: (1) release tags, (2) every merge to main, (3) a GitHub Actions deploy workflow, read with `gh`, or (4) other / skip. Read-only; dates and counts only. 90-day period. Shown for the person (their own git email) and the team, split into Claude-assisted and other changes. Bars follow the DORA bands: Advanced = Elite, Practicing = High, Basic = Medium or Low.

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How Claude helps |
|---|---|---|---|---|---|---|---|
| D1 | Deployment frequency | Successful production releases per week: tags, merges to main or deploy runs | Git · E (GitHub · E) | Less than once a week | Once a week to once a day | More than once a day | Smaller changes (C1, C3); release steps as a skill (A2) |
| D2 | Lead time for changes | Median time from a change's first commit to the release that shipped it (left out: commits written and committed straight on main at once, which don't show when their work began) | Git · E (GitHub · E) | Over 1 week | 1 day to 1 week | Under 1 day | Clear prompts and fewer corrections (Prompting, Steering); smaller changes for faster review |
| D3 | Change failure rate | Releases followed within 7 days by a revert or a hotfix | Git · E (GitHub · E) | Over 30% | Over 15% to 30% | 15% or less | Checked changes and ended green (C4, C5); a test hook |
| D4 | Time to restore service | Time from a failing release to the release that fixes it | Git · E (GitHub · E) | Over 1 day | 1 hour to 1 day | Under 1 hour | A team `/incident` skill: read the logs with `@`, list recent releases, propose a rollback |

---

## Open questions

1. **Main parameter level:** average rounded down (proposed), or lowest wins?
2. **Results has only 2 sub-parameters.** Keep it as its own main parameter, or join it to Planning and checking?
3. **Proposed bars:** fine as a starting point for discovery?
4. **DORA:** how does the pilot team release to production? That picks option 1, 2 or 3.
5. **Same score on the same logs:** 8 sub-parameters still use Claude's yes/no answers (P1, P3, P4, P5, S4, M4, M5, and S1/S2 through the correction rule). Answers are saved and reused; is that enough, or should the level use only E sub-parameters?
