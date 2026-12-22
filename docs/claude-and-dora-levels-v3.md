# Claude Usage Coach: Basic, Practicing and Advanced levels for Claude usage and DORA (v3 draft)

Working note, 17 Dec 2026. Draft to discuss; not yet in the requirements.

**The ask:** out of the 26 metrics in [requirements-v4.md](requirements-v4.md) §4, choose a few solid parameters that can be read from the Claude Code logs and `/insights`. Each parameter has a bar for **Basic**, **Practicing** and **Advanced**, and meeting the bars sets the person's level. Do the same, separately, for **DORA**.

**Decided on 17 Dec 2026 (answers to the review questions):**
1. **One overall level, set by gates.** A person reaches a level only when they meet the bar for it on every parameter. Each parameter's own result is still shown, so they know what is holding them back. *This replaces rule 2 of v4 §3.3 ("No overall level").*
2. **DORA is shown for each team and for each person.** The per-person rules are in Part B.

Related: [claude-and-dora-metrics-v2.md](claude-and-dora-metrics-v2.md) (how DORA links to Claude habits).

---

## Part A: Claude usage levels (per person)

### A.1 The 8 parameters

Chosen because each one is **stable between runs**, **changes the result** for the person, and **has a clear feature that fixes it**. Source: **E** = counted exactly from logs or config, **H** = counted by code with a rule, **J** = judged by Claude reading the whole chat, **I** = from `/insights`.

| # | Parameter | What it measures | Source | Basic | Practicing | Advanced |
|---|---|---|---|---|---|---|
| U1 | **Clear first prompts** | Tasks whose first prompt gives what is wanted, the context, and how to check the result | J (logs) | Under 35% | 35% to under 70% | 70% or more |
| U2 | **Corrections per task** | "No, not that" messages per task | H (logs) | Over 3.0 | 1.5 to 3.0 | Under 1.5 |
| U3 | **Plan before big changes** | Changes to 4+ files that started in plan mode | H (logs: plan mode is recorded exactly) | Under 25% | 25% to under 50% | 50% or more |
| U4 | **Checked changes** | Edit tasks where a test, lint or build ran after the last edit | H (logs: tool calls) | Under 30% | 30% to under 60% | 60% or more |
| U5 | **Context hygiene** | Sessions that hit automatic compaction | E (logs) | Over 30% | 10% to 30% | Under 10% |
| U6 | **Project memory** | CLAUDE.md in active projects, and rules typed again by hand | E (files) + H (logs) | CLAUDE.md in under 50% of active projects | CLAUDE.md in 50%+ of active projects | CLAUDE.md in 100%, none over 200 lines, **and** a repeated rule in no more than 1 chat |
| U7 | **Automation** | Power features used, out of the 10 that leave a trace | E (logs, config) | 0–3 | 4–7 | 8+, **including** hooks or skills |
| U8 | **Task success** | Sessions where the goal was fully or mostly achieved | I (`/insights` outcome) | Under 60% | 60% to under 80% | 80% or more |

**Notes on the parameters**

- **U1–U5 and U7 use v4's existing thresholds** (§3.3), so the counting rules and the bars already exist and are tested.
- **U6 joins three v4 metrics** (CLAUDE.md coverage, CLAUDE.md health, repeated instructions). They are the same habit: write it once so Claude knows it.
- **U7's 10 features:** plan mode, CLAUDE.md, skills, hooks, subagents, worktrees, MCP, allow rules, `/compact`, headless runs (v4 §4.3; `/rewind` and resume leave no reliable trace). Advanced needs hooks or skills because those turn a habit into something automatic.
- **U8 is the only parameter from `/insights`.** It uses the per-session outcome in `~/.claude/usage-data/facets/`. Those files were **not present on this Mac on 17 Dec 2026**, only `session-meta`, so it must be confirmed in discovery. If the outcome is missing, U8 shows "not enough data" and the level is set from U1–U7 (rule 3 below).
- **The bars for U8 are new and proposed.** Discovery checks them against real people.

### A.2 Safety: a gate, not a parameter

Safety has no level of its own (v4 §3.3 rule 6), but it caps the overall level:

| To reach | Safety condition |
|---|---|
| Practicing | No sessions in skip-permissions mode (`bypassPermissions`) in the period |
| Advanced | Also no risky allow rules (`Bash(*)` and the like) and no secret files touched |

### A.3 How the overall level is set

1. **Basic** is where everyone starts. It needs at least 10 sessions in the last 30 days; with fewer, the starter report is shown instead of a level.
2. **Practicing:** the Practicing bar or better on **every** parameter with enough data, and the safety condition for Practicing.
3. **Advanced:** the Advanced bar on **every** parameter with enough data, and the safety condition for Advanced.
4. **Enough data:** a parameter needs at least 5 instances in the period (for example 5 big changes for U3). Without that it is skipped, not counted as a miss. At least **6 of the 8** need enough data, or the report shows "not enough data for an overall level yet".
5. **What holds you back:** the report names the parameters that keep the person from the next level. *Example: "You meet Practicing on 7 of 8. U4 Checked changes (22%) holds you at Basic. Ask Claude to run the tests after each change, then add a hook."*
6. **Close to a bar:** a number within 5 points of a bar is marked "close to". A judged number (U1) inside that margin counts as **met**, because judged numbers can move that much between runs (v4 NFR7).
7. **Code sets the level**, never Claude. Bars are versioned; a level change is shown only between matching versions.
8. **Private.** The level is never part of a shared summary (v4 §3.3 rule 7 stays).

### A.4 What each level looks like

| Level | In plain words | Typical next step |
|---|---|---|
| **Basic** | Uses Claude like a chat helper: short orders, many corrections, checks by eye | Clear first prompt with `@` file and "done when…"; `/init` a CLAUDE.md |
| **Practicing** | Steers on purpose: plans big work, asks for proof, keeps sessions short | Plan mode every time; rules into CLAUDE.md instead of retyping |
| **Advanced** | Has a working system: memory, automatic checks, skills, few corrections | Hooks for every must-never-break rule; share skills with the team |

### A.5 The 26 metrics and where they went

| v4 metric | In the 8? | Why |
|---|---|---|
| 1 Clear first prompts | U1 | |
| 2 Corrections per task | U2 | |
| 3 Long loops, 4 Early stops, 5 Cost of corrections, 6 Turns per task | No, evidence for U2 | Same habit as U2; shown in the drill-down |
| 7 Pasted bulk | No | Small effect; stays in the full report |
| 8 Overlong sessions | U5 | |
| 9 Cold restarts, 10 Cache breaks, 11 Cache efficiency, 12 Unused MCP servers | No | About cost, not about using Claude better; stay in the full report |
| 13 Plan before big changes | U3 | |
| 14 Checked changes | U4 | |
| 15 Repeated instructions, 18 CLAUDE.md coverage, 19 CLAUDE.md health | U6 | Joined into one parameter |
| 16 Repeated mistakes, 17 Pasted procedures | No | Not built yet (16); 17 feeds the skills advice in U7 |
| 20 Power features used, 21 Subagent use | U7 | |
| 22 Model fit | No | About cost; stays in the full report |
| 23–25 Safety | Gate (A.2) | |
| 26 Potential savings | No | A headline, not a habit |
| New: Task success | U8 | From `/insights` |

---

## Part B: DORA levels (per team and per person)

DORA can **not** be read from the Claude logs. It needs git, PR, CI/CD and incident data, which v4 §11 puts in phase 2. The `session-meta` files do record commits and pushes per session, which helps link a change to a Claude session, but they don't record deployments.

### B.1 The 4 parameters and their bars

The bars follow the DORA research bands: **Advanced = Elite**, **Practicing = High**, **Basic = Medium or Low**. DORA reports shift these bands slightly from year to year, so the bars are versioned.

| # | Parameter | Basic | Practicing | Advanced |
|---|---|---|---|---|
| D1 | **Deployment frequency** | Less than once a week | Once a week to once a day | More than once a day (on demand) |
| D2 | **Lead time for changes** (first commit → production, median) | Over 1 week | 1 day to 1 week | Under 1 day |
| D3 | **Change failure rate** | Over 30% | Over 15% to 30% | 15% or less |
| D4 | **Time to restore service** (median) | Over 1 day | 1 hour to 1 day | Under 1 hour |

### B.2 How each is counted, for a team and for a person

| # | Team | Person |
|---|---|---|
| D1 | Production deployments per week | The person's merged PRs that reached production, per week |
| D2 | Median hours from a PR's first commit to its deployment | The same, over the PRs the person wrote |
| D3 | Deployments followed by a rollback, hotfix or incident within 7 days ÷ all deployments | The person's deployed PRs that were reverted or needed a hotfix within 7 days ÷ the person's deployed PRs |
| D4 | Median hours from incident opened to resolved | The same, over incidents assigned to the person. Shows "not applicable" for someone with none |

Each number is also split into **Claude-assisted** and **other** changes. A change is Claude-assisted when a commit in the PR has the `Co-Authored-By: Claude` line or matches a Claude session's commits. This is labelled an estimate.

### B.3 How the DORA level is set

The same gate rule as Part A: Practicing needs every applicable parameter at Practicing or better; Advanced needs all at Advanced.

- **Team:** a parameter needs at least 10 deployments (D1–D3) or 3 incidents (D4) in the last 90 days.
- **Person:** a parameter needs at least 10 of the person's own deployed PRs (D1–D3) or 3 incidents (D4) in the last 90 days. D4 is often "not applicable" and is then left out of the gate.
- DORA uses **90 days**, not 30, because deployments and incidents are too rare in one month to give a stable number.

### B.4 Rules for per-person DORA

Per-person DORA was chosen on 17 Dec 2026. It carries risks that team DORA doesn't, so these rules apply:

1. **The person sees their own DORA level privately**, next to their Claude usage level. A team lead sees **team** DORA, plus per-person numbers only in groups of 5 or more and never ranked.
2. **Never used for performance review or ranking.** DORA depends a lot on the release process, the codebase and who reviews, none of which the person controls.
3. **Compared with the person's own past**, not with colleagues.
4. **The report always shows why a number may be unfair**, for example a release freeze, waiting on review, or a shared hotfix credited to the wrong PR.
5. **Pair programming and co-authored PRs:** the change counts for every author.

---

## Part C: Putting both together

One screen for the person:

| | Level | What holds you back |
|---|---|---|
| **Claude usage** | Practicing | U4 Checked changes at 41% (Advanced needs 60%) |
| **My delivery (DORA)** | Practicing | D3 Change failure rate 24% (Advanced needs 15% or less) |
| **The link** | | Your Claude-assisted PRs fail 2× as often as your others. Checked changes is the most likely lever |

The usage level says *how well you use Claude*. The DORA level says *whether your delivery shows it*. The link row comes from the lever map in [claude-and-dora-metrics-v2.md](claude-and-dora-metrics-v2.md).

---

## Open questions

1. **Gates, strict or forgiving:** must every parameter meet the bar, or is one miss allowed (for example "7 of 8")? Strict gates are clearer but may keep almost everyone at Basic in the first months.
2. **U8 Task success:** keep it, given that the `/insights` outcome files weren't on this Mac? If it can't be confirmed in discovery, the set drops to 7.
3. **Per-person D1:** deployments per week depends on role (a platform engineer may ship rarely but big). Keep D1 per person, or show it only for teams?
4. **What counts as a deployment and an incident** for the pilot team: deploy job, release tag or merge to main; which incident tracker?
5. **Who sees per-person DORA:** only the person, or the team lead too (in groups of 5 or more)?
