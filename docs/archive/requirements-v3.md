# Claude Usage Coach — Business Requirements Document v3

> **Archived on Dec 13, 2026.** Replaced by [requirements-v4.md](../requirements-v4.md).

Dec 13, 2026 · @Hari · Draft for review · Working name

Supersedes [requirements-v2.md](requirements-v2.md). The reasons for each change are in [product-review-v1.md](product-review-v1.md).

**What changed from v2:** the problem is reframed around root causes and given a sizing model and testable hypotheses. The solution moves from a 54-card report to a monthly coaching loop (Diagnose → Prioritise → Fix → Recheck): every finding is shown in priority order, with the top 3 marked as the place to start. The summary page opens with "Where you are today", a level for each area and no overall level. Every finding now starts from the work the person did and names the Claude feature that fits it, from a feature coach and a prompt and loop coach (§2.8). The person can choose to share a summary (§2.9). One command runs the built-in `/insights` internally and joins its results with the logs (§8.1). Core terms are defined. Every card is tagged by data source and release. Savings are deduplicated and shown as ranges. Privacy wording is accurate. Fix-for-good writes are made safe. A delivery plan and product health measures are added. Phase 1 is for individuals only; organisation decisions (owners, pilot teams, privacy sign-off for sharing) move to phase 2.

---

## 1. Problem statement

### 1.1 The problem in one paragraph

Claude Code users repeat avoidable habits: vague first prompts, long correction loops, unchecked changes, overloaded sessions and the most expensive model on quick tasks. They do this not because guidance is missing, but because **they cannot see their own patterns**, and the guidance that exists is generic and arrives at the wrong moment. Mistakes corrected in the chat are not fixed in the setup, so they come back. The cost is lost time and frustration for each person, wasted tokens for the organisation, and no evidence of whether training or adoption work is paying off.

### 1.2 Root causes

| # | Root cause | What it looks like today | What the product must do |
| --- | --- | --- | --- |
| RC1 | **Invisible patterns.** Nobody sees their own habits or what they cost | A person who needs 4 corrections a task thinks that is normal | Show each person their own numbers and the instances behind them |
| RC2 | **Generic guidance.** Docs and training are written for everyone | Advice doesn't map to the person's projects, prompts or role | Tie every suggestion to the person's own prompts and logs |
| RC3 | **Wrong moment.** Guidance is read once, if ever, before habits form | Best practice is forgotten by the next busy week | Repeat monthly, focus on a few habits at a time |
| RC4 | **Fixes don't stick.** Corrections live in one chat, not in the setup | "Use pnpm" typed in 6 sessions; the same money-rounding bug corrected 4 times | Turn repeated corrections into a CLAUDE.md rule, hook, skill or permission rule, then check it worked |
| RC5 | **No measurement.** No baseline for anyone | Training and enablement can't show impact | Save a numbers-only monthly snapshot so progress is visible |

"People don't read the docs" (v2) is a symptom of RC2 and RC3, not the cause.

### 1.3 Who is affected and how

| Who | Pain | Cost |
| --- | --- | --- |
| Daily developer (P1) | Back-and-forth, rework, waiting on approvals | Time and focus |
| New adopter (P2) | Doesn't know plan mode, CLAUDE.md, skills or hooks exist | Slow ramp-up; bad habits set early |
| Non-developer (P3) | Docs assume coding depth | Low confidence; gives up on harder tasks |
| Tech lead (P4, phase 2) | No view of where the team struggles | Can't target help or shared skills |
| AI enablement lead (P5, phase 2) | Training is generic | Training spend without measurable effect |
| Leadership (P6, phase 2) | Sees licence and token spend, not usage quality | Can't judge return on the Claude investment |

The person who runs the skill (P1–P3) mostly feels **time** and **frustration**; the organisation mostly feels **tokens** and **unclear return**. The individual report therefore leads with time and turns, and shows tokens second.

### 1.4 Evidence and size

Today the problem is a well-founded assumption, not a measured fact. The values in [metric-catalogue-v1.md](metric-catalogue-v1.md) are illustrative. The discovery spike (§15) replaces assumptions with a measured baseline from 5–10 volunteers, analysed locally on their own machines.

**Sizing model** (every input is an assumption until discovery):

| Input | Assumption | Source to confirm |
| --- | --- | --- |
| Active Claude Code users | 100 | Licence data |
| Tasks per user per week | 25 | Discovery baseline |
| Avoidable correction turns per task | 1.1 (2.6 today against a goal of 1.5) | Discovery baseline |
| Minutes per correction turn (reading, typing, waiting) | 2 | Discovery baseline |
| Working weeks per year | 46 | HR calendar |

100 × 25 × 1.1 × 2 min × 46 ≈ **4,200 hours a year** from correction loops alone, before tokens, rework and approval waits. If discovery shows less than a quarter of this, revisit the investment (see H1).

### 1.5 Problem hypotheses

| ID | Hypothesis | How we test it | Pass threshold |
| --- | --- | --- | --- |
| H1 | Avoidable turns are a material share of Claude Code effort | Discovery baseline on 5–10 users | Avoidable correction turns ≥ 15% of all user turns |
| H2 | The causes repeat within each person | Clustering of corrections and repeated instructions | ≥ 60% of volunteers have at least one problem repeated in 3+ sessions |
| H3 | Personal evidence changes behaviour more than generic guidance | Pilot: report group compared with a group that starts later | Corrections per task fall faster in the report group over 2 months |
| H4 | People will apply fixes to their setup when offered safely | Pilot fix acceptance | ≥ 40% of offered fixes accepted |
| H5 | The coach adds enough on top of `/insights` | Discovery: volunteers get their `/insights` report and a hand-made coach report that joins it with the logs, and say which they would act on | ≥ 60% choose the coach report |

If H1 or H2 fails, the product narrows to the parts that pass (for example setup health and safety only) before further build. If H5 fails, recommend `/insights` on its own and build only the monthly recheck, fixes and shared summary.

### 1.6 Why current options don't solve it

| Option | What it does well | Why it falls short |
| --- | --- | --- |
| Claude Code docs | Accurate, complete guidance | Generic; long; read once; no link to the person's work (RC2, RC3) |
| Training sessions | Builds awareness | One-off; same content for every role; impact unmeasured (RC3, RC5) |
| `/insights` (built into Claude Code) | Analyses recent local sessions and writes a local HTML report: what the person works on, friction points and features to try | **The closest alternative, so the coach builds on it (§8.1).** [Its docs](https://code.claude.com/docs/en/costs#analyze-your-usage-patterns) describe no month-to-month tracking against a target, levels, fixes with backup and undo, recheck of last month's advice, or summary made for sharing (RC4, RC5) |
| `/usage` and `/doctor` (built in) | Usage breakdown with recommendations; setup checkup with fixes | Cover usage and setup, not how the person asks, corrects or plans |
| Admin usage analytics | Shows spend, seats and activity | Volume, not habits; organisation level only; no guidance (RC1, RC2) |
| Year-in-review recap tools | Engaging look back at usage, local and private | Celebrates rather than coaches; no fixes; no follow-through (RC4) |
| Peer tips | Practical and trusted | Patchy; depends on who you sit near |

---

## 2. Solution

### 2.1 Value proposition

*For Claude Code users who want to get more done with less back-and-forth, Usage Coach is a private coach that looks at the work they did, names the Claude feature that fits it and how to use it, marks the 3 changes that matter most, and fixes repeated problems in their setup for good. Unlike docs and training, it is about their own work, shows its evidence, and makes the fix with them.*

| Persona | Promise |
| --- | --- |
| P1 Daily developer | "Here are the 3 habits costing you the most time, and 2 repeated problems I can fix for you right now." |
| P2 New adopter | "Here are the features you haven't tried that fit work you already do." |
| P3 Non-developer | "Here is how to ask so Claude gets it right first time, in plain words." |

### 2.2 Design principles

1. **Private by design.** Runs on the person's machine. Nothing is shared unless the person shares it themselves (§2.9).
2. **Evidence or silence.** No insight without instances from the person's own logs. Weak evidence is marked low confidence.
3. **Priority before coverage.** Every finding is shown, in priority order. At most 3 are marked as priority actions so the person knows where to start.
4. **Fix, don't just tell.** Where a repeated problem has a lasting fix, offer to make it, safely.
5. **Measure the change.** Last month's priority actions are rechecked first.
6. **Suggest, never score.** No overall score, ranking or grade. Levels describe one area at a time and are never combined (§2.7).

### 2.3 The coaching loop

Each monthly run goes round one loop:

| Step | What happens | Person sees |
| --- | --- | --- |
| 1. Diagnose | The coach runs `/insights` internally and joins it with the logs (§8.1). Code computes metrics; Claude splits the logs into tasks, works out what each task was about, and runs the two coaches (§2.8) | The work they did and the evidence behind each card |
| 2. Prioritise | All findings are ranked by impact × confidence × ease; the top 3 (fewer if fewer qualify) are marked as priority actions | "Start here: your top 3", then every other finding in order |
| 3. Fix | Repeated problems with a lasting fix are offered in the chat; written only after a yes | Exact change, where it goes, how to undo it |
| 4. Recheck | Next run measures last month's priority actions and applied fixes first | "Improved", "No change yet", "Fixed", "Came back" |

### 2.4 The monthly summary page (first screen)

The report opens on one page. Its top half (levels, progress and top 3) can be read in under 2 minutes; the rest of the page lists every other improvement:

1. **Where you are today**: one compact row per area with its level (Basic, Practicing or Advanced), the number behind it and what reaches the next level (§2.7)
2. **Progress on last month's priorities**: each habit with its before and after (hidden on the first run)
3. **Start here: your top 3**: the highest-priority actions from both coaches. Each shows what the person did, the best Claude feature, how to use it (with one of their own prompts rewritten where that helps), a docs link, related features and the estimated saving as a range
4. **All other improvements**: every remaining finding, in priority order, each with its saving and a link to its card
5. **Fix for good queue**: repeated problems with a ready fix and their status (New, Watching, Fixed, Came back)
6. **Your month in numbers**: tasks, turns per task, time and tokens, each with trend
7. **Explore all cards**: link into the full catalogue by section

**How priority is set:** priority = impact × confidence × ease.

- **Impact** puts time and usage on one scale: share of the month's active time saved + half the share of the month's usage saved (§12). Usage counts half because the person feels time first (§1.3).
- **Setup cards** have no measured saving, so they take a fixed impact of 2% (proposed) and show "Setup" instead of a number.
- **Confidence** is high 1.0, medium 0.6 or low 0.3. **Ease** is 1.0 when a fix for good is available, 0.7 for one habit change and 0.4 for several.
- **Safety** findings take the top places, up to 3, because they carry risk rather than a saving: permission checks off first, then risky allow rules, then secret files.
- **Linked cards** (§11.1) are not ranked. They show as evidence under the card that holds the saving.
- Ties go to the finding with more instances.

### 2.5 Report structure

| Page | Content |
| --- | --- |
| Summary | §2.4 |
| Sections 1–12 | The metric cards (§11), each with ⓘ and drill-down; outcomes first |
| Fix for good | Every repeated problem, its fix, scope, date applied, status, undo |
| Progress | Month by month, and this quarter against last; only metrics with the same definition version are compared |
| About this report | What was read, what could not be read, data coverage, the run's own token cost, metric and rubric versions |

### 2.6 What it is not

- Not a performance tool: no scores, rankings or manager view in phase 1. Area levels are for the person only.
- Not a live prompt checker: it reviews prompts already sent (later: in-chat prompt rewriting).
- Not a replacement for the docs: it summarises and links them.

### 2.7 Where you are today: levels by area

This block answers "where am I with Claude Code?" before the report says what to change. Each area takes its level from one R1 card, so the person can always open the evidence behind it. The thresholds are proposed; the discovery spike confirms them.

| Area | Card behind it (§11) | Basic | Practicing | Advanced | Personas |
| --- | --- | --- | --- | --- | --- |
| Prompting | Clear first prompts | Under 35% | 35% to under 70% | 70% or more | All |
| Steering | Corrections per task | Over 3.0 | 1.5 to 3.0 | Under 1.5 | All |
| Context | Overlong sessions, as a share of all sessions | Over 30% | 10% to 30% | Under 10% | All |
| Checking | Checked changes | Under 30% | 30% to under 60% | 60% or more | P1, P2 |
| Planning | Plan before big changes | Under 25% | 25% to under 50% | 50% or more | All |
| Project memory | CLAUDE.md coverage | Under 50% | 50% to under 100% | 100% | All |
| Features | Power features used, as a share of those that apply to the persona | Under a third (0–3 of 12) | A third to under two thirds (4–7 of 12) | Two thirds or more (8+ of 12) | All |
| Model choice | Model fit | Over 30% | 10% to 30% | Under 10% | All |

**Rules**

1. **Set by code.** The level comes only from the card's number and the table above. Claude never picks a level.
2. **No overall level.** Levels are never averaged, totalled or compared with other people.
3. **Enough evidence only.** An area with fewer than 5 instances in the period shows "not enough data yet", not Basic. Project memory needs 1 active project. With fewer than 10 sessions, the starter report replaces the block.
4. **Honest at the edges.** A percentage within 5 points of a threshold is marked "close to" the neighbouring level, because judged numbers can move that much between runs (NFR7). 100% is never marked. If the card is experimental (NFR6), so is the level.
5. **Same thresholds for everyone.** Levels use the default thresholds even if goals become editable (§18). Thresholds are versioned with the metrics, and a level change is shown only between matching versions.
6. **Safety has no level.** Safety findings go straight to the top 3 (§2.4).
7. **Private.** Levels are not part of any snapshot shared in phase 2.

If a later change moves or drops one of these 8 cards, its area leaves the block until the card returns.

### 2.8 The two coaches

Both start from the same place: the logs, split into tasks, with the kind of work named for each task. One set of rules works for everyone. Nothing is set up per person, team or computer. Claude judges by meaning, so it works for any kind of work, in any language or mix of languages, and for steps retyped in different words.

**Feature coach: what the person did.** Every finding follows one pattern:

> What you did → the best Claude feature → how to use it → related features → docs link

It picks the feature from the feature guide (§11.2), which is built from the Claude Code docs. It never suggests a feature that is not in the guide, or one the person already uses for that work.

**Prompt and loop coach: how the person asked.** It checks the first prompt of each task, then counts the corrections that followed, why they were needed, and the better first prompt that could have avoided them. The check has three parts that fit any work:

| Kind of work | What you want | The context | What a good result looks like |
| --- | --- | --- | --- |
| Code change | The problem or change | The file, and a pattern to follow | The test, build or behaviour that proves it |
| Email or document | Who it is for and why | The key points and the source | Length, tone and format |
| Analysis or research | The question to answer | The data or sources to use | The decision it supports, and the format |
| Setup or operations | The end state | The machine, app or account | How to confirm it works |

A first prompt is clear when it has all three parts for its kind of work. Short replies inside a task, such as "yes, push it", are not checked. Open questions while exploring are not marked down.

**All 26 cards feed the coaches.** Each R1 card names the feature it can suggest (§11.2). The report shows only cards that fit the person's kind of work.

### 2.9 Sharing a report

Sharing is the person's choice, every time. Nothing is sent automatically, and nobody is told whether someone shared or not.

- `/usage-coach share` makes a **summary file** on the person's computer. They see all of it first, then send it themselves, however they like. The skill never sends it.
- **In the summary:** the month, the R1 numbers the person leaves ticked, the features used, and how many suggestions were acted on.
- **Never in the summary:** prompts, replies, code, file or project names, evidence, area levels, or any judgement of the person. Their name is added only if they type it.
- **The full report** contains their own prompts. If they want to share that file instead, it is theirs to send; the report says this at the top.
- Shared summaries are for support and training, never for performance review or ranking. An automatic team trend stays in phase 2 and needs notice to employees, their choice, and HR and legal approval.

---

## 3. Goals and success measures

### 3.1 Outcome measures (user behaviour)

Success means each person needs fewer turns, less time and fewer tokens for comparable work, quarter on quarter.

| Goal | Measure | Target (proposed) |
| --- | --- | --- |
| Fewer correction loops | Corrections per task, same task kind | Down 30% after two quarters |
| Better first prompts | First prompts that give the file, the problem and how to check | 70% |
| More checked work | Edit tasks checked by a test, lint, type check or build | 60% |
| Problems fixed for good | Applied fixes whose problem does not recur for 2 months | 70% |
| Fewer wasted tokens | Tokens per task, same task kind | Down 20% after two quarters |

Baselines come from each person's first run and the discovery spike.

### 3.2 Product health measures (does the skill work?)

| Measure | Definition | Target (proposed) |
| --- | --- | --- |
| Activation | Pilot users who complete a first report | 90% |
| Monthly return | Opted-in users who run it each month | 70% |
| Fix acceptance | Offered fixes accepted | 40% |
| Priority follow-through | Top 3 priority actions that improve by next run | 50% |
| Usefulness | Average rating of the summary page (1–5, asked once per run in the chat) | 4.0 |
| Trust | Cards flagged "this is wrong" by the person | Under 5% of cards viewed |
| Run cost | Tokens the run itself used | Within the NFR9 budget |

All are counted locally and stored in the person's own snapshot. In the pilot, volunteers report them through a short survey, not by upload.

### 3.3 How impact is attributed

- **Like-for-like comparison:** trends compare the same task kind, so a change in the mix of work does not look like progress.
- **Comparison group:** pilot volunteers start in two waves a month apart; the second wave's logs from before their first report act as a comparison for the first wave.
- **Same definitions:** trends are only drawn across snapshots with the same metric version (FR16).

---

## 4. Scope and releases

| Release | In scope | Exit criteria |
| --- | --- | --- |
| Discovery spike | Task segmentation first, then log feasibility, heuristic validation, baseline and the `/insights` comparison on 5–10 volunteers | H1, H2 and H5 tested; segmentation agreed; R1 cards confirmed feasible |
| R1 (pilot) | Summary page with levels by area, all findings ranked and the top 3 marked, the two coaches and feature guide, fix for good, 26 R1 cards, snapshots, optional shared summary, sample mode, starter report | Acceptance criteria §17 pass; pilot health measures read after 2 months |
| R2 | 23 R2 cards (rubric judgements, secondary heuristics), quarter view polish | R2 cards meet the precision target |
| R3 | 5 R3 cards needing git history or several months of data | Feasibility confirmed |
| Later: skill tools | In-chat prompt rewriting | — |
| Later: claude.ai | Prompting-style coaching from a claude.ai data export | Export format and admin permission confirmed |
| Phase 2: org view | Person chooses to share numbers-only snapshots; team and org trends, groups of 5 or more only; for support and training, never monitoring or ranking | Privacy sign-off; pilot trust measures met |

**Out of scope for phase 1**

- Any server, upload or central collection of data, including hidden or automatic sharing
- A live prompt checker
- Overall scores, rankings or performance review of anyone
- Changing any file or setting without the person's yes
- Combining logs from several machines (each machine has its own snapshots)

## 5. User personas

| Persona | Who they are | What they need | Cards that don't apply |
| --- | --- | --- | --- |
| P1 Daily developer | Uses Claude Code most days | Top 3 time savers and fixes for good | — |
| P2 New adopter | Started in the last 3 months, or fewer than 10 sessions | Features they're missing, tied to their tasks | Trend cards until there are 2 snapshots |
| P3 Non-developer | PM, QA, BA or designer | Plain-words coaching on asking, context and checking | Test, lint and build checks; headless runs; worktrees |
| P4 Tech lead (phase 2) | Leads 5 to 15 users | Team trends and shared skills worth creating | — |
| P5 AI enablement lead (phase 2) | Runs Claude training | Where training would help most | — |
| P6 Leadership (phase 2) | CTO, delivery head | Adoption and efficiency across teams | — |

The persona is inferred from the logs (share of code edits and test commands) and shown on the About page; the person can change it.

## 6. Use cases

| ID | Use case | Persona | Trigger | Outcome |
| --- | --- | --- | --- | --- |
| UC1 | Get my monthly coaching report | P1, P2, P3 | Runs `/usage-coach` | Summary page of the last 30 days opens in the default browser |
| UC2 | Understand a metric | P1, P2, P3 | Hovers the ⓘ icon | What it measures, how it is counted, its source type and confidence |
| UC3 | See why and how to improve | P1, P2, P3 | Clicks a card | Their log instances, the cause, one action with their own prompt rewritten, a short docs summary and link |
| UC4 | Fix a repeated problem for good | P1, P2 | Accepts a fix in the chat | The change is written to the chosen scope after a yes, backed up, and rechecked next month |
| UC5 | Undo a fix | P1, P2 | Runs `/usage-coach undo <fix>` | The file is restored from backup; the fix is marked Undone |
| UC6 | Check one project | P1 | Runs `/usage-coach project <name>` | The same report for one project |
| UC7 | Keep monthly history | P1, P2, P3 | Each run | A numbers-only snapshot saved locally |
| UC8 | See my quarter | P1, P2, P3 | Runs `/usage-coach quarter` | This quarter against last, month by month |
| UC9 | Discover features (starter report) | P2, P3 | First run with fewer than 10 sessions | Setup health and features worth trying, instead of thin trends |
| UC10 | Keep things private | P1, P2, P3 | Runs `/usage-coach exclude <project>` or sets a date range | Excluded data is never read or shown |
| UC11 | Flag a wrong finding | P1, P2, P3 | Clicks "this is wrong" on a card | The card is hidden for that period and the flag is counted |
| UC12 | Demo the report | Anyone | Runs `/usage-coach sample` | The full report on made-up data |
| UC13 | Refresh the feature guide | Skill maintainer | Quarterly, or when the docs change | Feature guide updated with current guidance, links and date last checked |
| UC14 | See where I am today | P1, P2, P3 | Opens the summary page | A level for each area, the number behind it and what reaches the next level |
| UC15 | Find the best feature for my work | P1, P2, P3 | Opens a finding | What they did, the best feature, how to use it, related features and a docs link |
| UC16 | Share my summary, if I want to | P1, P2, P3 | Runs `/usage-coach share` | A numbers-only file they have checked and can send themselves |

### 6.1 User journey

[user-journey.md](../user-journey.md) follows one monthly run for three example users (mostly Basic, mostly Practicing and mostly Advanced) and lists the other paths, such as the starter report. [user-journey.html](../user-journey.html) shows what each of them sees on screen, with made-up data.

## 7. Definitions

These rules make metrics exact and testable. The discovery spike validates them; any change bumps the metric version.

| Term | Definition | Detection |
| --- | --- | --- |
| Session | One Claude Code conversation. A copied or resumed session is not counted twice | One log file, with records already seen in another file skipped by record ID and request ID |
| Project | The folder that holds the work, not each subfolder | Git root; otherwise the top working folder used in the session |
| Kind of work | Code change, email or document, analysis or research, setup or operations, or other | Judged by Claude for each task |
| Clear first prompt | The first prompt of a task that has all three parts for its kind of work (§2.8) | Judged against the rubric |
| Task | A run of user turns in one session working toward one goal | Starts at session start, after `/clear`, or where Claude detects a change of goal (logged with reason, and saved so reruns reuse it, §8). Subagent (sidechain) turns belong to their parent task |
| Turn | One message typed by the person and Claude's response to it, including tool calls | Log records marked as human. Automated messages, such as task notifications and hook output, are not turns |
| Request | One call to the model | Request ID. The logs repeat the same token counts on several lines, so tokens are counted once per request |
| Usage | Tokens weighted by published price, so cheap cached tokens and costly models count fairly | Input, output, cache read and cache write tokens per request × the price ratios in a dated model list shipped with the skill |
| Active time | Time the person and Claude spent working | Gaps between log records in a session, each capped at 5 minutes |
| File change | Any file Claude created, edited or deleted, by an edit tool or a shell command | Edit tool calls, plus shell commands that write files, matched by pattern. Discovery measures how many are missed |
| Edit task | A task with at least one file change | As above |
| Big change | A task that changes 4 or more files | As above |
| Quick task | A task with 3 or fewer turns and 2 or fewer changed files that Claude judges routine | Counts in code; "routine" from the rubric |
| Top model | A model in the top price tier | The dated model list; today the Opus and Fable families |
| Correction | A user turn that rejects or redirects Claude's previous output | An interrupt, followed by a redirecting message; or a message judged as rejection or redirection by the rubric |
| Long loop | A task with 3 or more corrections | Count of corrections |
| Checked task | An edit task (above) where a test, lint, type check or build command ran after the last edit and before the task ended | Bash commands matched against a pattern list plus project scripts in `package.json`, `Makefile` and similar. Asking to see the diff does not count |
| Likely completed | A task that ended with a passing check, a commit, or an acknowledgement, without abandonment | Labelled "likely" because the logs hold no ground truth |
| Abandoned | A task that ended after a correction with no later progress, and was not resumed within 7 days | Heuristic |
| Pasted bulk | A user message over 200 lines or 10,000 characters, whichever is reached first | Line and character count of the message; starting limit, tuned in discovery |
| Cold restart | A turn after more than 60 minutes idle whose input was mostly re-written to cache instead of read from it | Timestamp gap plus cache write and read token counts |
| Repeated problem | The same instruction or correction in 3 or more sessions within 30 days | Grouped by meaning, in any wording or language |
| Pasted procedure | The same steps asked for 3 or more times, pasted or retyped in different words | Grouped by meaning |
| Secret file touched | Claude opened or changed the contents of a key, password or `.env` file | Listing or searching for the file, or signing an app with a key, does not count |

## 8. How the skill runs

**Commands** (working name)

| Command | What it does |
| --- | --- |
| `/usage-coach` | Analyses the last 30 days and opens the report |
| `/usage-coach quarter` | Combines monthly snapshots into this quarter against last |
| `/usage-coach project <name>` | Analyses one project only |
| `/usage-coach exclude <project>` | Excludes a project from all future runs |
| `/usage-coach undo <fix>` | Restores the file a fix changed |
| `/usage-coach share` | Makes a numbers-only summary the person can check and send themselves |
| `/usage-coach sample` | Builds the report on made-up data |

**First run.** Before reading any log, the skill shows a short notice in the chat and waits for a yes. It says what is read, that sampled prompts are processed by the Claude model the person already uses, that `/insights` is run as part of it and uses some of their plan, where the report and snapshots are kept, that nothing is shared unless they share it, and how to exclude a project.

**The six steps**

1. **Collect.** Run `/insights` internally (§8.1). Everything else in this step is code, with no AI: read session logs, CLAUDE.md files, settings, skills, hooks and MCP config, skipping excluded projects. Compute every Exact and Heuristic metric. Pick a sample of prompts and log instances for each card. Redact secrets.
2. **Reason (Claude).** Segment tasks where a goal change is unclear, name the kind of work, run both coaches (§2.8), match each finding to the feature guide, judge prompt style against a versioned rubric, group repeated corrections, pick a fix for each, and write each card's insight. Uses the everyday model by default, within the run's token budget. Save each decision (task starts, labels and groups) locally as record IDs and labels, with no message text. Later runs on the same logs and rubric version reuse it, so the numbers repeat.
3. **Prioritise.** Rank every finding by impact × confidence × ease (§2.4); mark the top 3 as priority actions.
4. **Report.** Write a self-contained local HTML page and open it in the default browser.
5. **Fix for good.** In the chat, offer each fix with its scope, exact diff and undo. Apply only on a yes.
6. **Snapshot.** Save a numbers-only monthly file with metric and rubric versions, so a full quarter survives the 30-day log cleanup.

### 8.1 One command, with `/insights` inside

The person runs only `/usage-coach`. The coach runs `/insights` itself, in the background, through the `claude` command, then joins the results with the logs by session ID.

| Source | What the coach takes from it |
| --- | --- |
| `/insights` data, per session | Goal, kind of work, outcome, what went wrong and why |
| Session logs | Every number: tokens, model, turns, corrections, breaks, plan mode, repeated instructions, safety settings |
| Feature guide (§11.2) | The best feature, how to use it, related features |

Each wrong usage then shows **what happened → what it cost → the best feature → how to stop it**, and the next run shows whether it went down.

**Rules**

1. **Logs win on numbers.** Token and message counts always come from the logs. The `/insights` counts can be far too low: in one tested session it saved 13 messages where the log had 75.
2. **It is a help, not a must.** Its data files are not documented and can change. If the files are missing or unreadable, `claude` is not signed in, or the run fails or takes over 5 minutes, the coach finishes from the logs alone and says so on the About page.
3. **Check before running.** Confirm that `claude` is installed and signed in first. Look in the usual install folders (such as `/opt/homebrew/bin` and `~/.local/bin`) as well as the PATH, because `claude` can be installed and still give "command not found". Keep a copy of the latest `/insights` report and put it back if the run fails, because a failed run can overwrite it.
4. **Reuse recent results.** If `/insights` ran in the last 24 hours and covers the latest sessions, don't run it again. `/insights` also reuses its own saved results, and a session that continued after the last run can keep its old result. When a log is newer than the saved result, the coach marks that session's goal and friction as out of date and relies on the log.
5. **Exclusions come first.** `/insights` reads every project. If the person has excluded any, the coach asks before running it, and drops the excluded projects from the results. It uses only the per-session data, never the text of the `/insights` report, because that text mixes all projects.
6. **Whole sessions only.** `/insights` describes a session, not each task in it, and can count a copied session twice. The coach still splits tasks and removes copies (§7).
7. **Trends come from counts, not wording.** The `/insights` report text changes between runs on the same sessions. Month-to-month progress uses only numbers the coach computes from the logs and the saved per-session data.

**Tested on Dec 13, 2026 (Claude Code 2.1.128, one Mac, 9 sessions):** once signed in, `claude -p "/insights"` ran from a script with no typing and wrote a full report in 58 seconds, about $0.41 at API list prices. It reused the saved per-session results, so a first run will use more. Signed out, it failed and replaced the latest report with a thin one. Still to confirm in discovery: a first run with many sessions, and people who use only the desktop app, whose `claude` command may be missing or signed out.

## 9. Functional requirements

| ID | Requirement | Step | Use cases | Priority |
| --- | --- | --- | --- | --- |
| FR1 | Read session logs from the person's machine, tolerating unknown record types and missing or renamed fields; count and report what could not be read | Collect | UC1, UC6 | Must |
| FR2 | Read CLAUDE.md, CLAUDE.local.md and MEMORY.md files, user and project settings, installed skills, hooks, plugins and MCP config | Collect | UC1, UC9 | Must |
| FR3 | Compute every Exact and Heuristic metric in code, so numbers are repeatable on the same logs; count tokens once per request and include file changes made by shell commands (§7) | Collect | UC1, UC7 | Must |
| FR4 | Keep, for each card, the log instances behind it (date, project, redacted prompt snippet, what happened, turns) | Collect | UC3 | Must |
| FR5 | Segment tasks and name the kind of work for each, coding or not, per §7 | Reason | UC1 | Must |
| FR6 | Judge prompt style and AI-usage dimensions against a versioned rubric, quoting the person's own prompts | Reason | UC1, UC3 | Must |
| FR7 | Group repeated instructions and corrections across sessions, and pick the right fix type for each | Reason | UC4 | Must |
| FR8 | Estimate each card's saving per §12: deduplicated, with an achievability factor, shown as a range and labelled an estimate | Reason | UC1 | Must |
| FR9 | Show an insight only with evidence. A rate from fewer than 5 instances shows "not enough data yet" and is not ranked; a finding drawn from fewer than 5 sessions is low confidence. Safety, setup and repeated-problem cards show from their first finding | Reason | UC1, UC3 | Must |
| FR10 | Produce a self-contained HTML report (no external scripts, fonts or calls) and open it in the default browser | Report | UC1 | Must |
| FR11 | Open on the summary page (§2.4), then the 12 sections, Fix for good, Progress and About pages | Report | UC1, UC8 | Must |
| FR12 | Give every card an ⓘ icon (meaning, counting rule, source type, confidence) and a drill-down (§10) | Report | UC2, UC3 | Must |
| FR13 | Match each insight to an entry in the bundled feature guide (§11.2): feature, when it fits, how to use it, related features, docs link, date last checked | Report | UC3, UC13 | Must |
| FR14 | Offer each fix in the chat with its exact diff, target file and scope; default to personal scope, warn that project files are shared through git; write only after a yes | Fix | UC4 | Must |
| FR15 | Recheck applied fixes in the next run and mark them New, Watching, Fixed, Came back or Undone | Fix | UC4 | Must |
| FR16 | Save a numbers-only snapshot each month, including metric and rubric versions and product health counts | Snapshot | UC7 | Must |
| FR17 | Combine snapshots into a quarter and compare with the last quarter, only across matching metric versions | Snapshot | UC8 | Must |
| FR18 | Run the full report on sample data | All | UC12 | Should |
| FR19 | Rank every finding by priority (§2.4), mark at most 3 as priority actions, and list all other findings below them in order | Prioritise | UC1 | Must |
| FR20 | Show progress on last month's priority actions before this month's top 3, from the previous snapshot | Report | UC1, UC8 | Must |
| FR21 | Offer an optional monthly reminder to run the skill; set it up only after a yes | Snapshot | UC7 | Could |
| FR22 | Tag each card with the personas it applies to; hide cards that don't apply rather than show them as failures | Report | UC1 | Must |
| FR23 | Produce a starter report (setup health and features worth trying) when there are fewer than 10 sessions | Report | UC9 | Must |
| FR24 | Redact secrets (keys, tokens, passwords, connection strings) from every snippet in the report and chat; support project and date exclusions | Collect | UC10 | Must |
| FR25 | Before any write, back up the file; keep a local fix log; never write an allow rule broader than the exact commands seen; show hooks in full and run them once in dry-run | Fix | UC4, UC5 | Must |
| FR26 | Let the person flag a card as wrong; hide it for that period and count the flag | Report | UC11 | Should |
| FR27 | Show the run's own token cost and data coverage on the About page | Report | UC1 | Must |
| FR28 | Show a level for each area on the summary page, set by code from the card's number per §2.7, with the number, what reaches the next level and a link to the card; never show an overall level | Report | UC14 | Must |
| FR29 | On the first run, show the notice in §8 and read nothing until the person says yes | Collect | UC1, UC10 | Must |
| FR30 | Save Claude's task and label decisions locally, without message text, and reuse them on the same logs and rubric version | Reason | UC1, UC7 | Must |
| FR31 | Show each finding as what the person did, the best feature, how to use it, related features and a docs link; suggest only features in the guide, and not one already used for that work | Reason | UC3, UC15 | Must |
| FR32 | Check the first prompt of each task, coding or not, against the three parts for its kind of work, in any language or mix of languages | Reason | UC3, UC15 | Must |
| FR33 | Skip records copied from another session, so copied and resumed sessions are counted once | Collect | UC1 | Must |
| FR34 | On `/usage-coach share`, make a numbers-only file with only the fields listed in §2.9; show all of it first; never send it | Share | UC16 | Must |
| FR35 | Run `/insights` internally from the one `/usage-coach` command and join its results with the logs by session ID, following §8.1 | Collect | UC1, UC15 | Must |
| FR36 | Finish from the logs alone when `/insights` can't run or its data can't be read, and say so on the About page | Collect | UC1 | Must |
| FR37 | Show each wrong usage as what happened, what it cost, the best feature and how to stop it, and its count against last month | Report | UC3, UC15 | Must |
| FR38 | Let the person filter the report by project, kind of work and period, and open any number to see the sessions behind it | Report | UC3 | Must |

## 10. Report requirements

The report is a light, professional page in the style of Google Analytics: the summary page first, then self-explaining cards that open into the person's own evidence.

**Layout**

- Left menu: Summary, sections 1–12, Fix for good, Progress, About
- Top bar: filters for period (month or quarter), project and kind of work, and "compare to previous period". Filters work inside the page, with no connection needed
- Coaching tone: suggestions, never an overall score or a ranking
- Levels are written as words, not shown by colour alone

**Every metric card shows**

1. Name with an **ⓘ icon**: what it measures, how it is counted, source type (Exact, Heuristic, Judged) and confidence
2. The person's number against a suggested goal, with trend
3. A one-line insight
4. The estimated saving as a range (minutes, or share of usage), or "Setup" or "Safety" where no saving applies; linked cards point to the card that holds the saving
5. A "this is wrong" control

**Clicking a card opens a drill-down with**

1. **Your logs:** the instances, each with date, project, redacted prompt snippet, what happened and turns taken
2. **What caused it:** the pattern behind them, in one or two lines
3. **Best feature and how to use it:** one action, with one of the person's own prompts rewritten where that helps, and related features
4. **From the docs:** a 2–3 line plain summary and the link
5. **Fix for good:** the rule, hook, skill or permission rule, where one exists, with its scope

**Empty and edge states:** first run (no progress block), fewer than 10 sessions (starter report), card with too little evidence under FR9 (shown as "not enough data yet", not as zero), unreadable records (count shown on About).

## 11. Metric catalogue

54 cards in 12 sections. Goals are suggested defaults. Improvement examples are as in [metric-catalogue-v1.md](metric-catalogue-v1.md).

**Source:** **E** Exact, counted from logs or config. **H** Heuristic in code, validated against a labelled sample. **J** Judged by Claude against a versioned rubric. **G** Needs git history or several months of data.
**Release:** R1 pilot, R2 after validation, R3 after feasibility is confirmed.

| Section | Card | ⓘ What it measures | Source | Release | Personas |
| --- | --- | --- | --- | --- | --- |
| 1 Prompt craft | Clear first prompts | First prompts that say what is wanted, the context and what a good result looks like, for that kind of work (goal 70%) | J | R1 | All |
| 1 Prompt craft | Goal stated | Says the outcome and why, not just the action | J | R2 | All |
| 1 Prompt craft | Constraints given | States the rules Claude must keep | J | R2 | All |
| 1 Prompt craft | Definition of done | Says when the task is finished | J | R2 | All |
| 1 Prompt craft | Examples shown | Points to a pattern to follow | H | R2 | All |
| 1 Prompt craft | Bundled asks | Unrelated requests in one message | J | R2 | All |
| 2 Steering | Corrections per task | Corrections per task (goal under 1.5) | H | R1 | All |
| 2 Steering | Long loops | Tasks with 3 or more corrections (goal under 10%) | H | R1 | All |
| 2 Steering | Feedback quality | Corrections that say why and what is expected | J | R2 | All |
| 2 Steering | Early stops | Interrupts while Claude heads the wrong way, against late corrections | E + H | R1 | All |
| 2 Steering | Guess-backs | Times Claude had to ask what was meant | J | R2 | All |
| 3 Context and tokens | Cost of corrections | Tokens spent on correction turns | H | R1 | All |
| 3 Context and tokens | Pasted bulk | Very large pastes into the chat (§7) | E | R1 | All |
| 3 Context and tokens | Re-explaining context | The same background typed in many sessions | H | R2 | All |
| 3 Context and tokens | Overlong sessions | Sessions hitting automatic compaction | E | R1 | All |
| 3 Context and tokens | Cold restarts | Returns after the cache expired (§7) | E | R1 | All |
| 3 Context and tokens | Cache breaks | Model switches mid-session that reset the cache | E | R1 | All |
| 3 Context and tokens | Unused MCP servers | Servers configured but never called in 30 days | E | R1 | All |
| 3 Context and tokens | Searches in main chat | Wide searches run in the main conversation, not a subagent | H | R2 | P1, P2 |
| 4 Quality and trust | Checked changes | Edit tasks checked by a test, lint, type check or build (goal 60%) | H | R1 | P1, P2 |
| 4 Quality and trust | Blind accepts | Big changes accepted without review | G | R3 | P1, P2 |
| 4 Quality and trust | Undone edits | Claude's changes later reverted | G | R3 | P1, P2 |
| 4 Quality and trust | Rework | The same feature redone within 7 days | G | R3 | P1, P2 |
| 5 Planning | Plan before big changes | Plan mode before changes to 4 or more files (goal 50%) | H | R1 | All |
| 5 Planning | Task size | Very large asks in one go (files changed per task) | H | R2 | All |
| 5 Planning | Explore first | Files read before they were edited | E | R2 | P1, P2 |
| 5 Planning | Thinking effort | Effort level matched to task difficulty | E + J | R2 | All |
| 6 Project memory | CLAUDE.md coverage | Active projects with a CLAUDE.md (goal 100%) | E | R1 | All |
| 6 Project memory | CLAUDE.md health | Files over 200 lines or with duplicated lines ("outdated" comes later, as it can't be counted) | E | R1 | All |
| 6 Project memory | Repeated instructions | The same instruction in 3 or more sessions | H + J | R1 | All |
| 6 Project memory | Repeated mistakes | The same correction across sessions | J | R1 | All |
| 7 Automation | Pasted procedures | The same steps asked for 3 or more times, pasted or retyped | H | R1 | All |
| 7 Automation | Must-never-break rules | Always or never rules said repeatedly | J | R2 | All |
| 7 Automation | Subagent use | Side work delegated to subagents | E | R1 | All |
| 7 Automation | Headless runs | Repeatable jobs run by hand | H | R2 | P1 |
| 7 Automation | Power features used | How many of 12 power features are used | E | R1 | All |
| 8 Models and cost | Model fit | Quick tasks on the top model (goal under 10%) | E + J | R1 | All |
| 8 Models and cost | Cost per finished task | Tokens per likely-completed task, and its trend | H | R2 | All |
| 8 Models and cost | Cache efficiency | Share of input read from cache (goal set in discovery) | E | R1 | All |
| 9 Thinking partner | Range of use | Kinds of work given to Claude | J | R2 | All |
| 9 Thinking partner | Options asked | Asking for alternatives and trade-offs | J | R2 | All |
| 9 Thinking partner | Learning | Asking why, and needing less help over time | G | R3 | All |
| 9 Thinking partner | Prompt style | Overall style, such as Commander or Architect | J | R2 | All |
| 10 Speed and flow | Time to result | Minutes from first prompt to a working result | G | R3 | All |
| 10 Speed and flow | Approval waits | Permission prompts for commands that are always approved | E | R2 | All |
| 10 Speed and flow | Parallel work | Tasks run side by side | E | R2 | P1 |
| 10 Speed and flow | Resume vs re-explain | Picking up earlier work with resume rather than retyping | E + H | R2 | All |
| 11 Safety | Risky allow rules | Rules that allow too much | E | R1 | All |
| 11 Safety | Secret files touched | Claude reading or editing .env or key files, by tool or shell command | E | R1 | All |
| 11 Safety | Skip-permissions mode | Sessions with permission checks off (auto mode doesn't count) | E | R1 | All |
| 12 Outcomes | Tasks completed | Likely-completed tasks (§7) | H | R2 | All |
| 12 Outcomes | Tasks abandoned | Tasks dropped halfway (§7) | H | R2 | All |
| 12 Outcomes | Turns per task | User turns per task, and trend (replaces "Turns to result" until completion is reliable) | H | R1 | All |
| 12 Outcomes | Potential savings | Deduplicated total of estimated savings, as a range (§12) | Derived | R1 | All |

Totals: R1 26 cards, R2 23, R3 5.

### 11.1 Release 1 rules

Every R1 card has a target and one way of counting its saving, so every finding can be ranked. Targets without a source are proposed and confirmed in discovery.

**Saving types:** **Time** (minutes), **Usage** (share of the month's usage), **Setup** (no number, fixed impact), **Safety** (always at the top), **Linked** (evidence for another card, no saving of its own) and **Headline** (not a finding).

| # | R1 card | Target | Saving | How the saving is counted, or the rule that needs care |
| --- | --- | --- | --- | --- |
| 1 | Clear first prompts | 70% or more | Time | Correction turns in tasks that started unclear |
| 2 | Corrections per task | Under 1.5 | Time | Correction turns no other card claims (§12) |
| 3 | Long loops | Under 10% | Linked | Evidence for Corrections per task |
| 4 | Early stops | Half of redirects or more | Linked | Redirects made by interrupting ÷ all redirects; evidence for Corrections per task |
| 5 | Cost of corrections | None | Linked | Usage of correction turns; evidence for Corrections per task |
| 6 | Pasted bulk | 0 | Usage | The pasted tokens, on the request that carried them |
| 7 | Overlong sessions | Under 10% | Usage | Automatic compactions only. Input above the person's median request, from the first compaction on |
| 8 | Cold restarts | 0 | Usage | Tokens written to cache again after the break |
| 9 | Cache breaks | 0 | Usage | Tokens written to cache again after the model switch |
| 10 | Unused MCP servers | 0 | Setup | Servers in local config or seen in the logs. Account connectors that leave no trace in the logs are not covered |
| 11 | Checked changes | 60% or more | Time | Correction turns that follow an unchecked edit |
| 12 | Plan before big changes | 50% or more | Time | Correction turns in big changes made without a plan |
| 13 | CLAUDE.md coverage | 100% | Setup | Active projects: at least one session in the period |
| 14 | CLAUDE.md health | 0 files | Setup | Over 200 lines, or with duplicated lines |
| 15 | Repeated instructions | 0 | Time | Turns spent repeating the instruction |
| 16 | Repeated mistakes | 0 | Time | Correction turns for the same mistake in 3 or more sessions |
| 17 | Pasted procedures | 0 | Time | Turns that ask for the same steps, from the third time on |
| 18 | Subagent use | Used at least once | Linked | Sessions with subagent activity; evidence for Power features used |
| 19 | Power features used | 8 of 12 | Setup | The 12 features below |
| 20 | Model fit | Under 10% | Usage | Quick tasks on the top model, repriced at the everyday model |
| 21 | Cache efficiency | Set in discovery | Linked | Evidence for Cold restarts and Cache breaks. The earlier 60% goal is dropped: the first logs checked were at 99% |
| 22 | Risky allow rules | 0 | Safety | Wildcard allow rules on shell commands, such as `Bash(*)` |
| 23 | Secret files touched | 0 | Safety | Includes shell commands that open or change the contents. Listing, searching and app signing don't count (§7) |
| 24 | Skip-permissions mode | 0 | Safety | Only the mode that turns all checks off (`bypassPermissions`). Auto mode and accept-edits mode don't count |
| 25 | Turns per task | None | Headline | Trend only |
| 26 | Potential savings | None | Headline | Total of the Time and Usage savings, shown separately |

**The 12 power features:** plan mode, CLAUDE.md, skills, hooks, subagents, `/rewind`, worktrees, resume, MCP, allow rules, `/compact` and headless runs. Discovery confirms that each one leaves a trace in the logs or config. One that doesn't is left out of both the count and the total.

**Task-based cards are never Exact.** Task starts depend partly on Claude, so any card counted per task is H or J, even when the count itself is simple.

### 11.2 Feature guide for the R1 cards

The guide is the same for everyone and ships with the skill. It was built from the Claude Code docs on Dec 13, 2026, starting from their [list of triggers](https://code.claude.com/docs/en/features-overview#build-your-setup-over-time), and is refreshed each quarter. Claude picks the entry that fits the person's work, then explains it with their own example.

| # | R1 card | Best feature | How to use it | Related features | Docs |
| --- | --- | --- | --- | --- | --- |
| 1 | Clear first prompts | A specific prompt | Say what you want, the context and what a good result looks like. Use `@` to include a file | Plan mode, CLAUDE.md | [best-practices](https://code.claude.com/docs/en/best-practices#write-a-specific-prompt) |
| 2 | Corrections per task | `/clear` and one better prompt | After two failed corrections, start fresh with what you learned in the first message | `/rewind`, plan mode | [best-practices](https://code.claude.com/docs/en/best-practices#steer-the-session) |
| 3 | Long loops | `/clear` or `/rewind` | Go back to before it went wrong, or start fresh, instead of a third correction | Plan mode | [best-practices](https://code.claude.com/docs/en/best-practices#steer-the-session) |
| 4 | Early stops | `Esc` | Stop Claude as soon as it drifts, then redirect | `/rewind` | [best-practices](https://code.claude.com/docs/en/best-practices#steer-the-session) |
| 5 | Cost of corrections | `/rewind` | Return to an earlier prompt, so failed attempts are not re-read | `/clear` | [checkpointing](https://code.claude.com/docs/en/checkpointing) |
| 6 | Pasted bulk | `@file` | Point to the file and say what to look for | Subagents | [best-practices](https://code.claude.com/docs/en/best-practices#write-a-specific-prompt) |
| 7 | Overlong sessions | `/clear` | Start fresh for each new task; `/resume` brings the old one back | `/compact`, `/btw` | [best-practices](https://code.claude.com/docs/en/best-practices#steer-the-session) |
| 8 | Cold restarts | `/compact` before a break | Compact at a natural stop, while the cache is still warm | `/clear`, `/resume` | [prompt-caching](https://code.claude.com/docs/en/prompt-caching#cache-lifetime) |
| 9 | Cache breaks | Choose the model at the start | Set model and effort before the first prompt, not mid-task | `/effort` | [prompt-caching](https://code.claude.com/docs/en/prompt-caching#switching-models) |
| 10 | Unused MCP servers | `/mcp` | Turn off servers you don't use | `/context` | [mcp](https://code.claude.com/docs/en/mcp#disable-a-server-without-removing-it) |
| 11 | Checked changes | A check Claude can run | Ask for the test, build or comparison that proves the change | Stop hook, CLAUDE.md | [best-practices](https://code.claude.com/docs/en/best-practices#give-claude-a-check-to-run) |
| 12 | Plan before big changes | Plan mode | Start with `/plan`, agree the approach, then let Claude edit | Subagents | [permission-modes](https://code.claude.com/docs/en/permission-modes#analyze-before-you-edit-with-plan-mode) |
| 13 | CLAUDE.md coverage | `/init` | Create a CLAUDE.md for the project, then trim it | Auto memory | [memory](https://code.claude.com/docs/en/memory) |
| 14 | CLAUDE.md health | A shorter CLAUDE.md | Keep it under 200 lines; move procedures into skills | Path-scoped rules, `/doctor` | [best-practices](https://code.claude.com/docs/en/best-practices#keep-claude-md-short) |
| 15 | Repeated instructions | CLAUDE.md, or an output style | Put project rules in CLAUDE.md. For length, tone or format, such as "make it short", set an output style | Hooks | [features-overview](https://code.claude.com/docs/en/features-overview#build-your-setup-over-time) |
| 16 | Repeated mistakes | CLAUDE.md | Write the correction once as a rule | Hooks, when it must never happen | [features-overview](https://code.claude.com/docs/en/features-overview#build-your-setup-over-time) |
| 17 | Pasted procedures | Skill | Save the steps once and run them with one command | Hooks, scheduled tasks | [skills](https://code.claude.com/docs/en/skills#create-your-first-skill) |
| 18 | Subagent use | Subagents | Ask Claude to use a subagent for wide searches and side tasks | Worktrees | [sub-agents](https://code.claude.com/docs/en/sub-agents) |
| 19 | Power features used | The feature that fits work already done | Try one, chosen from the person's own tasks | `/powerup` | [features-overview](https://code.claude.com/docs/en/features-overview#match-features-to-your-goal) |
| 20 | Model fit | `/model` | Use the everyday model for routine work | `/effort` | [costs](https://code.claude.com/docs/en/costs#choose-the-right-model) |
| 21 | Cache efficiency | Fewer mid-task changes | Keep one model and effort level; compact between tasks | `/usage` | [prompt-caching](https://code.claude.com/docs/en/prompt-caching) |
| 22 | Risky allow rules | Permission rules | Replace wildcards with the exact commands used | Auto mode, sandboxing | [permissions](https://code.claude.com/docs/en/permissions) |
| 23 | Secret files touched | A deny rule | Add a `Read` deny rule for the file | Sandboxing | [permissions](https://code.claude.com/docs/en/permissions) |
| 24 | Skip-permissions mode | Auto mode or allow rules | Keep checks on and pre-approve safe commands | Sandboxing | [permission-modes](https://code.claude.com/docs/en/permission-modes) |
| 25 | Turns per task | None | Headline only | None | — |
| 26 | Potential savings | None | Headline only | None | — |

## 12. How savings are estimated

1. **Two units.** Time is in minutes of active time; usage is a share of the month's usage (§7). They are never added together on screen. Only the ranking combines them (§2.4).
2. **Cost per occurrence** comes from the person's own logs: active minutes per extra turn, and usage per request.
3. **Gap** is the difference between the person's number and the R1 target (§11.1). No saving is shown when the person meets the target, or when the card has none.
4. **One cause per occurrence.** Each turn or token is counted on one card only. A correction turn goes to the first of these that fits: Repeated instructions or Repeated mistakes, Plan before big changes, Clear first prompts, Checked changes, then Corrections per task. Linked cards show the same turns but add no saving. Tokens written to cache again go to Cache breaks if the model changed, otherwise to Cold restarts.
5. **Achievability factor:** realistic saving = gap × cost per occurrence × achievability (default 50%). The range shown runs from 25% to 75%.
6. Every saving is labelled an estimate, and the ⓘ text gives the method.

## 13. Non-functional requirements

| ID | Area | Requirement |
| --- | --- | --- |
| NFR1 | Privacy | Runs on the person's machine. Sampled prompts are processed only by the Claude model the person already uses for Claude Code, under the same account and terms. The skill sends nothing to any other service and stores no data off the machine. Only the person can share a summary (§2.9) |
| NFR2 | Privacy | Report, snapshots and fix log are stored in the user's Claude config folder, readable only by the user; snippets are redacted (FR24) |
| NFR3 | Consent | Changes nothing (CLAUDE.md, settings, skills, hooks, reminders) without an explicit yes; every change can be undone |
| NFR4 | Trust | Self-coaching only: no overall score, ranking or performance review; levels are per area and private (§2.7) |
| NFR5 | Accuracy | Every number is computed by code and traceable to the log instances behind it |
| NFR6 | Accuracy | Heuristic (H) and judged (J) cards reach at least 80% precision on a labelled set of at least 200 instances before they show at normal confidence; otherwise they are labelled "experimental" |
| NFR7 | Consistency | Metric definitions and the rubric are versioned; the same logs give the same numbers on every run, because saved decisions are reused (FR30); judged afresh, judged cards stay within ±5 percentage points |
| NFR8 | Robustness | Copes with log format changes and unknown record types, and reports what it could not read |
| NFR9 | Cost | A run over 30 days of logs uses under 200,000 tokens by default (proposed; to be set in discovery), on the everyday model. The `/insights` run is counted and shown separately |
| NFR10 | Performance | Finishes in under 2 minutes for 30 days of logs, excluding the Reason step's model time, and under 5 minutes end to end. A new `/insights` run may add up to 5 minutes; progress is shown |
| NFR11 | Accessibility | Report meets WCAG 2.1 AA; works at laptop and narrow window widths |
| NFR12 | Platforms | macOS, Linux and Windows (including WSL) paths |
| NFR13 | Currency | The feature guide is refreshed every quarter and shows the date last checked |
| NFR15 | One version for all | No rule, pattern or setting is tuned for one person, team or computer. Facts are counted in code; meaning is judged by Claude |
| NFR14 | Code quality | Typed, tested and linted before each release; parser tested against log samples from at least 3 Claude Code versions |

## 14. Data sources and coverage

| Source | Location | What it gives | Constraint |
| --- | --- | --- | --- |
| Session logs | `~/.claude/projects/<project>/<session>.jsonl` | Prompts, replies, tool calls, model, effort, tokens (including cache reads and writes), timestamps, interrupts, compaction, permission mode and decisions, subagent markers, working folder, git branch, entry point, version | Internal format that changes between versions; kept 30 days by default (`cleanupPeriodDays`) |
| Project memory | CLAUDE.md, CLAUDE.local.md and MEMORY.md per project; `~/.claude/CLAUDE.md` | Whether rules exist, their size and content | None |
| `/insights` data | `~/.claude/usage-data/` (`facets` and `session-meta`, one file per session) | Goal, kind of work, outcome and friction for each session | Not documented, so it can change without notice; optional (§8.1) |
| Settings | `~/.claude/settings.json` and project settings | Permissions, hooks, retention | Read only unless the person says yes |
| Extensions | Skills, plugins, MCP config (`~/.claude.json` and `.mcp.json` per project) | Installed against used | None |
| Claude Code docs | code.claude.com/docs pages, summarised in the bundled feature guide | Guidance and link on each card | Docs change; checked every quarter |

**Not covered in phase 1:** Claude Code sessions run on other machines or in the cloud (claude.ai/code), claude.ai chats, and git history (needed for R3 cards). The About page says so.

To keep more than 30 days of raw logs, the person may raise `cleanupPeriodDays`, only after a yes. Monthly snapshots work without it.

## 15. Delivery plan

**Ready to start discovery when:**

- [ ] A skill maintainer is named (§16)
- [ ] 5–10 volunteers have opted in, each with at least 10 sessions in the last 30 days

| Stage | Duration (proposed) | Work | Exit criteria |
| --- | --- | --- | --- |
| Discovery spike | 2 weeks | Task segmentation first, as most cards depend on it; parser on 5–10 volunteers' logs (run locally by each volunteer), including non-coding work and mixed languages; confirm a first `/insights` run with many sessions and on desktop-only computers, and compare the coach report with it (H5); label 200+ instances for the R1 heuristic and judged cards; baseline; test H1 and H2; ask volunteers whether the suggested features are useful; confirm the level thresholds (§2.7), the R1 targets and the traceable power features (§11.1), and how many shell-command file changes are missed (§7) | §4 discovery exit criteria |
| Build R1 | 4–6 weeks | Collect, Reason, Prioritise, Report, Fix, Snapshot; sample mode; starter report | §17 passes on 3 volunteers |
| Pilot wave 1 | 2 monthly cycles | 10–15 individual volunteers who opt in, from any team | Health measures read; trust under 5% flags |
| Pilot wave 2 | Starts 1 month after wave 1 | 10–15 more volunteers; comparison group for H3 | H3 and H4 tested |
| R2 | 4 weeks | R2 cards that met NFR6 | Precision met |
| Open release to individuals | — | Plugin distribution, short guide, support channel | Pilot health measures met |

## 16. Roles

Phase 1 is for individuals, so it needs only two roles. Organisation roles (pilot lead, InfoSec sign-off for shared snapshots, team sponsors) are decided in phase 2.

| Activity | Product owner (@Hari) | Skill maintainer | Volunteers |
| --- | --- | --- | --- |
| Requirements and priorities | Responsible | Consulted | Informed |
| Build and release | Accountable | Responsible | Informed |
| Heuristic labelling and validation | Accountable | Responsible | Label their own instances, locally |
| Feature guide refresh each quarter | Accountable | Responsible | — |
| Pilot survey | Responsible | Consulted | Answer the survey |

## 17. Acceptance criteria

Release 1 is done when all of these pass on real logs from at least 3 volunteers.

- [ ] `/usage-coach` opens the summary page in the default browser, with levels by area, progress (from the second run), the top 3 priority actions, every other finding in priority order, the fix queue and month in numbers
- [ ] Every area level matches the §2.7 thresholds, including values exactly on a threshold; thin evidence shows "not enough data yet"; no overall level appears anywhere
- [ ] All 26 R1 cards show real values, or "not enough data yet" where evidence is thin
- [ ] Every card has an ⓘ explanation with source type and confidence, evidence from the person's own logs, and a working drill-down
- [ ] Every drill-down has the instances, the cause, the best feature, how to use it, related features, a docs summary and a working link
- [ ] Only features in the guide are suggested, and none the person already uses for that work
- [ ] The prompt check gives sensible results on coding and non-coding tasks, and on prompts that mix languages
- [ ] Task splitting agrees with the volunteer's own split for at least 80% of task starts
- [ ] A copied session adds nothing to any count
- [ ] One command gives the full report; the person never has to run `/insights` themselves
- [ ] With `/insights` signed out, missing, failing or in a changed format, the report still opens from the logs alone and says so
- [ ] `claude` is found when it is installed but not on the PATH
- [ ] A session that continued after the last `/insights` run is marked out of date, not shown as current
- [ ] A failed `/insights` run leaves the person's latest `/insights` report unchanged
- [ ] Filters by project, kind of work and period give the same totals as the logs
- [ ] The shared summary holds only the fields in §2.9, is shown in full first, and is never sent by the skill
- [ ] R1 heuristic and judged cards meet 80% precision on the labelled set, or are labelled "experimental"
- [ ] Running twice on the same logs gives identical numbers, with saved decisions reused
- [ ] Token totals count each request once, checked against a log with repeated lines
- [ ] A file changed only by a shell command is counted as a file change
- [ ] Time, usage, setup and safety findings all appear in one ranked list
- [ ] The first run reads nothing until the person accepts the notice
- [ ] Potential savings counts no turn or token twice and shows a range
- [ ] At least one repeated problem found in real logs becomes a fix, is applied to personal scope after a yes, is backed up, and can be undone
- [ ] A fix applied last month shows as Watching, Fixed or Came back in the next run
- [ ] The monthly snapshot is saved with metric versions, and `/usage-coach quarter` combines snapshots
- [ ] No secret appears in the report; excluded projects never appear
- [ ] Nothing is sent anywhere except the Claude model already in use, and nothing is written without a yes
- [ ] The run meets NFR9 and NFR10; the About page shows its token cost and anything it could not read
- [ ] The report passes an accessibility check against WCAG 2.1 AA

## 18. Assumptions, risks and open decisions

**Assumptions**

- People run Claude Code on their own machines, so logs are local.
- An existing log reader can be reused and extended.
- Volunteers can label their own instances locally for validation.

**Risks**

| Risk | Impact | Mitigation |
| --- | --- | --- |
| The skill feels like surveillance | People stop using it | Local only, no scores, nothing shared unless the person shares it, exclusions, accurate privacy wording |
| Heuristics misread the logs | Wrong advice | Validation target (NFR6), "experimental" label, "this is wrong" control |
| Claude splits or reads tasks wrongly | Most cards and suggestions are off | Test segmentation first in discovery, with an 80% target; show the tasks behind each finding |
| `/insights` already does enough, or grows to cover this | Wasted build | Build on it, not beside it; H5 in discovery, before the build; check again before each release |
| `/insights` changes its data files or can't be run from a command | Less context per session | Optional by design (FR36); tested against each new Claude Code version |
| People feel pressed to share | Trust lost; numbers gamed | Sharing is never tracked or required; no levels or names in the summary |
| Levels feel like a grade, or a level is wrong | People feel judged or stop trusting the report | One area at a time, no overall level, number and evidence shown, private, thresholds checked in discovery |
| Report overload | People skim and leave | Top 3 marked first, everything else ranked below; progressive disclosure |
| The log format changes | Metrics break | Tolerant parser; tests on several versions; coverage shown on About |
| A definition change looks like progress | Misleading trends | Versioned metrics; trends only across same version |
| A fix breaks someone's workflow or a teammate's setup | Loss of trust | Personal scope by default, diff, backup, undo, dry-run hooks, least-privilege allow rules |
| Savings look too precise or too large | Loss of trust | Deduplication, achievability factor, ranges, method in ⓘ |
| The run itself costs many tokens | Undercuts the message | Token budget, everyday model, cost shown |
| Doc guidance changes | Outdated advice | Dated feature guide; skill maintainer refreshes it each quarter |
| Discovery shows a small problem | Weak business case | H1 and H2 gates; narrow scope before further build |

**Open decisions**

- [ ] Skill name (working name: Claude Usage Coach, command `/usage-coach`)
- [ ] Goals: fixed suggested defaults, or editable by each person
- [ ] Level thresholds (§2.7): proposed, to be confirmed in discovery
- [ ] Run token budget (NFR9) after discovery
- [ ] Repeated instructions: suggest a rule after 3 sessions, as now, or after 2, as the docs advise
- [ ] Skill maintainer (who builds the skill and refreshes the feature guide): needed before discovery starts

**Decided (Dec 13, 2026)**

- [x] R1 / R2 / R3 split in §11 accepted; all 26 R1 cards kept after the review in [release1-cards-review.md](release1-cards-review.md)
- [x] Every finding is shown in priority order; the top 3 are marked as priority actions (no monthly limit)
- [x] Fixes default to personal scope; project scope only when the person chooses it
- [x] Savings use a 50% achievability factor, shown as a 25–75% range
- [x] The summary page shows Basic, Practicing or Advanced for each area, with no overall level (§2.7)
- [x] Pasted bulk starts at 200 lines or 10,000 characters; only test, lint, type check and build commands count as a check (§7)
- [x] Every R1 card has a target and a saving type; time and usage are ranked together, with usage at half weight (§2.4, §11.1)
- [x] Two coaches (features; prompts and loops) use all 26 cards, for any kind of work, with the same rules for everyone (§2.8)
- [x] The person runs one command, `/usage-coach`, which runs `/insights` internally and joins it with the logs (§8.1)
- [x] Sharing is optional and done by the person; nothing reaches the organisation without them knowing (§2.9)
- [x] Phase 1 targets individuals only; organisation owners, pilot teams and sharing sign-off move to phase 2
