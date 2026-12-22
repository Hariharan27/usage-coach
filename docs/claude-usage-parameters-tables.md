# Claude Usage Coach: parameter tables

17 Dec 2026. Tables only. Full notes: [claude-usage-parameters.md](claude-usage-parameters.md).

**Source:** Logs = Claude Code session logs · Insights = `/insights` session data · Insights outcome = `/insights` outcome data (not yet confirmed) · Config = CLAUDE.md and settings files.
**How:** E = counted exactly · H = counted by code with a rule · J = judged by Claude reading the whole chat.
**★** = sets the overall level · *proposed* = new bar, to be checked in discovery.

---

## Part A: Claude usage parameters

### 1. Prompting

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| U1 ★ | Clear first prompts | First prompt gives what is wanted, the context, and how to check | Logs · J | Under 35% | 35% to under 70% | 70% or more | Say the goal, point to the file with `@`, and say "done when…" |
| U2 | File references | Task-starting prompts that point to a file with `@` | Logs · E | Under 20% | 20% to under 50% | 50% or more *(proposed)* | Type `@` and pick the file instead of describing it |
| U3 | Long pastes | Messages with a very large paste | Logs · E | Over 5% | 1% to 5% | Under 1% *(proposed)* | "Check @logs/app.log for…" instead of pasting the log |

### 2. Steering

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| U4 ★ | Corrections per task | "No, not that" messages per task | Logs · H | Over 3.0 | 1.5 to 3.0 | Under 1.5 | After 2 corrections, `/rewind` or `/clear` and ask again with a better prompt |
| U5 | Long loops | Tasks with 3 or more corrections | Logs · H | Over 30% | 10% to 30% | Under 10% | Never send a third correction; start fresh |
| U6 | Early stops | Wrong turns stopped with Esc | Logs + Insights · E + H | Under 25% | 25% to under 50% | 50% or more | Press Esc as soon as Claude drifts |

### 3. Planning and checking

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| U7 ★ | Plan before big changes | Changes to 4 or more files started in plan mode | Logs · H | Under 25% | 25% to under 50% | 50% or more | Shift+Tab for plan mode, correct the plan, then edit |
| U8 ★ | Checked changes | Test, lint or build ran after the last edit | Logs · H | Under 30% | 30% to under 60% | 60% or more | "…then run the tests and show me", then add a hook |
| U9 | Tool errors | Tool calls that failed | Insights · E | Over 15% | 5% to 15% | Under 5% *(proposed)* | Put the project's commands in CLAUDE.md so Claude stops guessing |

### 4. Context

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| U10 ★ | Overlong sessions | Sessions that hit automatic compaction | Logs · E | Over 30% | 10% to 30% | Under 10% | `/clear` between tasks; `/compact` at a natural stop |
| U11 | Cold restarts | Sessions picked up again after the cache expired | Logs · E | Over 25% | 5% to 25% | Under 5% *(proposed)* | `/compact` before a long break |
| U12 | Cache efficiency | Input read from the cache | Logs · E | Under 70% | 70% to under 90% | 90% or more *(proposed)* | Choose the model at the start; don't switch mid-task |

### 5. Project memory

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| U13 ★ | CLAUDE.md coverage | Active projects with a CLAUDE.md | Config · E | Under 50% | 50% to under 100% | 100% | `/init` in each project, then trim it |
| U14 | CLAUDE.md health | CLAUDE.md files over 200 lines or with repeated rules | Config · E | Over 50% | Over 0% to 50% | 0% | Keep it under 200 lines; move procedures into skills |
| U15 | Repeated instructions | Chats with a rule you also typed in another chat | Logs · H + J | 3 or more chats | 2 chats | 1 chat or fewer | Press `#` to save the rule to CLAUDE.md |
| U16 | Repeated steps | Chats asking for the same steps again | Logs · H | 3 or more chats | 2 chats | 1 chat or fewer | Turn the steps into a skill, such as `/release-notes` |

### 6. Features and model

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| U17 ★ | Power features used | Features used, out of 10 that leave a trace | Logs + Config · E | 0–3 | 4–7 | 8 or more, including hooks or skills | Try the one feature the report picks from your own work |
| U18 | Subagent use | Sessions with wide searches that handed them to a subagent | Logs + Insights · E + H | Under 10% | 10% to under 40% | 40% or more *(proposed)* | "Use a subagent to find where X is handled" |
| U19 | Model fit | Quick, simple chats run on a top model | Logs · E + J | Over 30% | 10% to 30% | Under 10% | Use the everyday model for routine work |

### 7. Results (from `/insights`)

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| U20 ★ | Task success | Sessions where the goal was fully or mostly achieved | Insights outcome · J | Under 60% | 60% to under 80% | 80% or more *(proposed)* | Fix the friction behind failed sessions first |
| U21 | Friction | Friction moments per session | Insights outcome · J | Over 1.0 | 0.5 to 1.0 | Under 0.5 *(proposed)* | Each kind maps to a parameter: misunderstood → U1, wrong approach → U7, buggy code → U8 |
| U22 | Work committed | Coding sessions that ended in a commit | Insights · E | Under 30% | 30% to under 60% | 60% or more *(proposed)* | Finish each task to a small commit. This is the link to DORA |

### 8. Safety (a gate, with no level of its own)

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| S1 | Skip-permissions mode | Sessions with all checks off | Logs · E | Any | None | None | Use auto mode or allow rules instead |
| S2 | Risky allow rules | Rules such as `Bash(*)` | Config · E | Any | Any | None | Allow only the exact commands used |
| S3 | Secret files touched | `.env` or key files read or changed | Logs · E | Any | Any | None | Add a `Read` deny rule |

---

## Part B: DORA parameters

These can't come from the logs or `/insights`. They need git, pull request, CI/CD and incident data. Shown per team and per person, over 90 days, split into Claude-assisted and other changes.

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How Claude helps |
|---|---|---|---|---|---|---|---|
| D1 | Deployment frequency | Deployments to production per week | CI/CD · E | Less than weekly | Weekly to daily | More than once a day | Smaller changes (U7); release steps as a skill (U16) |
| D2 | Lead time for changes | First commit to production, in 4 stages | Git + PRs + CI/CD · E | Over 1 week | 1 day to 1 week | Under 1 day | Coding: U1, U4. Review: smaller PRs, and Claude summarises the PR for the reviewer |
| D3 | Change failure rate | Deployments followed by a rollback, hotfix or incident | CI/CD + incidents · E | Over 30% | Over 15% to 30% | 15% or less | Checked changes (U8) with a test hook |
| D4 | Time to restore service | Incident opened to resolved | Incident tool · E | Over 1 day | 1 hour to 1 day | Under 1 hour | A team `/incident` skill |
