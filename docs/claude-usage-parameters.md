# Claude Usage Coach: parameters we can read from the logs and `/insights`

Working note, 17 Dec 2026. Draft to discuss; not yet in the requirements.

Every parameter below can be worked out from data already on the person's computer. Each has a bar for **Basic**, **Practicing** and **Advanced**, and a suggestion that tells the person how to move up.

It updates Part A.1 of [claude-and-dora-levels-v3.md](claude-and-dora-levels-v3.md). The gate rules there (A.2–A.3) still apply, using the ★ parameters.

## Sources

| Code | Source | Where | What it gives |
|---|---|---|---|
| **Logs** | Claude Code session logs | `~/.claude/projects/<project>/<session>.jsonl` | Every prompt, reply and tool call; model; tokens including cache; timestamps; Esc interrupts; compaction; plan mode; permission mode; subagents; git branch |
| **Insights** | `/insights` session data | `~/.claude/usage-data/session-meta/` | Per session: messages, minutes, tool counts, tool errors and their kinds, interrupts, commits, pushes, lines added and removed, files changed, subagent, MCP and web use. **91 sessions found on this Mac on 17 Dec 2026** |
| **Insights outcome** | `/insights` outcome data | `~/.claude/usage-data/facets/` | Per session: goal, kind of work, outcome and friction. **Not on this Mac on 17 Dec 2026; to be confirmed in discovery** |
| **Config** | Project and user files | CLAUDE.md files, `settings.json`, `.mcp.json` | Project memory, allow rules, hooks, skills, MCP servers |

**How it is worked out:** **E** = counted exactly, **H** = counted by code with a rule, **J** = judged by Claude reading the whole chat.

**★** = one of the 8 parameters that set the overall level (gates, decided 17 Dec 2026). The others are shown with their own level, with the same suggestion, but don't change the overall level.

All bars marked *proposed* are new; the rest come from requirements v4 §3.3 and §4.2. Discovery checks every bar against real people.

---

## Part A: Claude usage parameters

### 1. Prompting: how you ask

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| U1 ★ | Clear first prompts | First prompt gives what is wanted, the context, and how to check | Logs · J | Under 35% | 35% to under 70% | 70% or more | Say the goal, point to the file with `@`, and say "done when…". *"Fix the 401 after refresh in @auth/session.ts. Done when `npm test -- auth` passes."* |
| U2 | File references | Task-starting prompts that point to a file with `@` or a path | Logs · E | Under 20% | 20% to under 50% | 50% or more *(proposed)* | Type `@` and pick the file, instead of describing where the code is |
| U3 | Long pastes | Messages with a very large paste (logs, files) instead of a file reference | Logs · E | Over 5% | 1% to 5% | Under 1% *(proposed)* | "Check @logs/app.log for the 500 errors after 10:00" instead of pasting the log |

### 2. Steering: how you guide Claude

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| U4 ★ | Corrections per task | "No, not that" messages per task | Logs · H | Over 3.0 | 1.5 to 3.0 | Under 1.5 | After 2 corrections, stop. Use `/rewind` or `/clear` and ask again with a better first prompt |
| U5 | Long loops | Tasks that needed 3 or more corrections | Logs · H | Over 30% | 10% to 30% | Under 10% | Same as U4: never send a third correction; start fresh with what you learned |
| U6 | Early stops | Wrong turns you stopped with Esc, out of all wrong turns | Logs + Insights · E + H | Under 25% | 25% to under 50% | 50% or more | Press Esc as soon as Claude heads the wrong way, then redirect |

### 3. Planning and checking

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| U7 ★ | Plan before big changes | Changes to 4+ files that started in plan mode | Logs · H | Under 25% | 25% to under 50% | 50% or more | Press Shift+Tab for plan mode, read and correct the plan, then let Claude edit |
| U8 ★ | Checked changes | Edit tasks where a test, lint or build ran after the last edit | Logs · H | Under 30% | 30% to under 60% | 60% or more | End the prompt with "…then run the tests and show me". Then add a hook so the check runs every time |
| U9 | Tool errors | Tool calls that failed (wrong command, missing file, failed build) | Insights · E | Over 15% | 5% to 15% | Under 5% *(proposed)* | Put the project's commands in CLAUDE.md ("use pnpm", "tests: `make test`") so Claude stops guessing |

### 4. Context: what Claude carries in the chat

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| U10 ★ | Overlong sessions | Sessions that hit automatic compaction | Logs · E | Over 30% | 10% to 30% | Under 10% | `/clear` between tasks; `/compact` at a natural stop |
| U11 | Cold restarts | Sessions picked up again after the cache expired | Logs · E | Over 25% | 5% to 25% | Under 5% *(proposed)* | Finish or `/compact` before a long break, or start a fresh session after it |
| U12 | Cache efficiency | Input read from the cache | Logs · E | Under 70% | 70% to under 90% | 90% or more *(proposed)* | Choose the model at the start and don't switch mid-task |

### 5. Project memory: say it once

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| U13 ★ | CLAUDE.md coverage | Active projects with a CLAUDE.md | Config · E | Under 50% | 50% to under 100% | 100% | Run `/init` in each project, then trim it |
| U14 | CLAUDE.md health | CLAUDE.md files over 200 lines or with the same rule twice | Config · E | Over 50% | Over 0% to 50% | 0% | Keep it under 200 lines; move step-by-step procedures into skills |
| U15 | Repeated instructions | Chats where you typed a rule you also gave in another chat | Logs · H + J | 3 or more chats | 2 chats | 1 chat or fewer | Press `#` to add the rule to CLAUDE.md, or set an output style for tone and length |
| U16 | Repeated steps | Chats where you asked for the same steps as in another chat | Logs · H | 3 or more chats | 2 chats | 1 chat or fewer | Turn the steps into a skill, such as `/release-notes`, and run them with one line |

### 6. Features and model

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| U17 ★ | Power features used | Of the 10 features that leave a trace: plan mode, CLAUDE.md, skills, hooks, subagents, worktrees, MCP, allow rules, `/compact`, headless runs | Logs + Config · E | 0–3 | 4–7 | 8 or more, including hooks or skills | Try the one feature the report picks from your own work; start with hooks or skills |
| U18 | Subagent use | Sessions with wide searches that handed them to a subagent | Logs + Insights · E + H | Under 10% | 10% to under 40% | 40% or more *(proposed)* | "Use a subagent to find where X is handled" keeps your main chat short |
| U19 | Model fit | Chats with only quick, simple work run on a top model | Logs · E + J | Over 30% | 10% to 30% | Under 10% | Use the everyday model for routine work; `/model` at the start |

### 7. Results (from `/insights`)

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| U20 ★ | Task success | Sessions where the goal was fully or mostly achieved | Insights outcome · J | Under 60% | 60% to under 80% | 80% or more *(proposed)* | Look at the friction behind failed sessions (U21) and fix that habit first |
| U21 | Friction | Friction moments per session (misunderstood request, wrong approach, buggy code) | Insights outcome · J | Over 1.0 | 0.5 to 1.0 | Under 0.5 *(proposed)* | The report links each kind of friction to its parameter: misunderstood → U1, wrong approach → U7, buggy code → U8 |
| U22 | Work committed | Coding sessions that ended with a git commit | Insights · E | Under 30% | 30% to under 60% | 60% or more *(proposed)* | Finish each task to a small commit; ask Claude to commit when the check passes. This is also the link to DORA (Part B) |

### 8. Safety: a gate, no level of its own

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How to get better |
|---|---|---|---|---|---|---|---|
| S1 | Skip-permissions mode | Sessions with all permission checks off | Logs · E | Any | None | None | Use auto mode or allow rules instead |
| S2 | Risky allow rules | Rules that let Claude run any command, such as `Bash(*)` | Config · E | Any | Any | None | Replace wildcards with the exact commands used |
| S3 | Secret files touched | Sessions that read or changed `.env` or key files | Logs · E | Any | Any | None | Add a `Read` deny rule for those files |

Safety findings always go to the top of the report, whatever the level.

---

## Part B: DORA parameters

DORA can't be read from the Claude logs or `/insights`. It needs git, pull request, CI/CD and incident data (phase 2, v4 §11). The only delivery data in `/insights` is commits, pushes and lines changed per session, which U22 uses and which link a change to a Claude session.

Bars follow the DORA research bands: Advanced = Elite, Practicing = High, Basic = Medium or Low. Shown for each team and each person (decided 17 Dec 2026), over 90 days, and split into Claude-assisted and other changes.

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced | How Claude helps |
|---|---|---|---|---|---|---|---|
| D1 | Deployment frequency | Deployments to production per week (person: own PRs that reached production) | CI/CD · E | Less than weekly | Weekly to daily | More than once a day | Smaller changes (U7 plan, one step per PR); release steps as a skill (U16) |
| D2 | Lead time for changes | Median time from first commit to production, in 4 stages: coding, waiting for review, review, deploy | Git + PRs + CI/CD · E | Over 1 week | 1 day to 1 week | Under 1 day | Coding: U1, U4. Review: smaller PRs (U7), and ask Claude for a summary of the PR and its risks for the reviewer |
| D3 | Change failure rate | Deployments followed by a rollback, hotfix or incident within 7 days | CI/CD + incidents · E | Over 30% | Over 15% to 30% | 15% or less | Checked changes (U8) and a test hook; plan before big changes (U7) |
| D4 | Time to restore service | Median time from incident opened to resolved (person: incidents assigned to them) | Incident tool · E | Over 1 day | 1 hour to 1 day | Under 1 hour | A team `/incident` skill: read the logs with `@`, list recent deploys, propose a rollback |

---

## Open questions

1. **Are the 8 ★ parameters the right ones** to set the overall level? Option: swap U13 CLAUDE.md coverage for U15 Repeated instructions, which shows whether the CLAUDE.md is actually used.
2. **Proposed bars** (U2, U3, U9, U11, U12, U18, U20–U22): fine as a starting point for discovery?
3. **Insights outcome data** (U20, U21) wasn't on this Mac. If discovery can't confirm it, U20 leaves the ★ set and the gate uses 7.
4. **U22 Work committed** applies only to coding sessions. Is that fine, or should it be left out for people who mostly do documents and research?
