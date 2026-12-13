# Claude Usage Coach — Business Requirements Document v3

Dec 13, 2026 · @Hari · Draft for review · Working name

Supersedes [requirements-v2.md](requirements-v2.md). The reasons for each change are in [product-review-v1.md](product-review-v1.md).

**What changed from v2:** the problem is reframed around root causes and given a sizing model and testable hypotheses. The solution moves from a 54-card report to a monthly coaching loop (Diagnose → Prioritise → Fix → Recheck): every finding is shown in priority order, with the top 3 marked as the place to start. The summary page opens with "Where you are today", a level for each area and no overall level. Core terms are defined. Every card is tagged by data source and release. Savings are deduplicated and shown as ranges. Privacy wording is accurate. Fix-for-good writes are made safe. A delivery plan and product health measures are added. Phase 1 is for individuals only; organisation decisions (owners, pilot teams, privacy sign-off for sharing) move to phase 2.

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

If H1 or H2 fails, the product narrows to the parts that pass (for example setup health and safety only) before further build.

### 1.6 Why current options don't solve it

| Option | What it does well | Why it falls short |
| --- | --- | --- |
| Claude Code docs | Accurate, complete guidance | Generic; long; read once; no link to the person's work (RC2, RC3) |
| Training sessions | Builds awareness | One-off; same content for every role; impact unmeasured (RC3, RC5) |
| Admin usage analytics | Shows spend, seats and activity | Volume, not habits; organisation level only; no guidance (RC1, RC2) |
| Vibe Wrapped | Engaging look back at usage, local and private | Celebrates rather than coaches; no fixes; no follow-through (RC4) |
| Peer tips | Practical and trusted | Patchy; depends on who you sit near |

---

## 2. Solution

### 2.1 Value proposition

*For Claude Code users who want to get more done with less back-and-forth, Usage Coach is a private coach that turns their own logs into a ranked list of improvements, with the 3 that matter most marked first, and fixes repeated problems in their setup for good. Unlike docs and training, it is about their own work, shows its evidence, and makes the fix with them.*

| Persona | Promise |
| --- | --- |
| P1 Daily developer | "Here are the 3 habits costing you the most time, and 2 repeated problems I can fix for you right now." |
| P2 New adopter | "Here are the features you haven't tried that fit work you already do." |
| P3 Non-developer | "Here is how to ask so Claude gets it right first time, in plain words." |

### 2.2 Design principles

1. **Private by design.** Runs on the person's machine. Nothing is shared in phase 1.
2. **Evidence or silence.** No insight without instances from the person's own logs. Weak evidence is marked low confidence.
3. **Priority before coverage.** Every finding is shown, in priority order. At most 3 are marked as priority actions so the person knows where to start.
4. **Fix, don't just tell.** Where a repeated problem has a lasting fix, offer to make it, safely.
5. **Measure the change.** Last month's priority actions are rechecked first.
6. **Suggest, never score.** No overall score, ranking or grade. Levels describe one area at a time and are never combined (§2.7).

### 2.3 The coaching loop

Each monthly run goes round one loop:

| Step | What happens | Person sees |
| --- | --- | --- |
| 1. Diagnose | Code computes metrics; Claude interprets them against a fixed rubric | Evidence behind each card |
| 2. Prioritise | All findings are ranked by saving × confidence × ease; the top 3 (fewer if fewer qualify) are marked as priority actions | "Start here: your top 3", then every other finding in order |
| 3. Fix | Repeated problems with a lasting fix are offered in the chat; written only after a yes | Exact change, where it goes, how to undo it |
| 4. Recheck | Next run measures last month's priority actions and applied fixes first | "Improved", "No change yet", "Fixed", "Came back" |

### 2.4 The monthly summary page (first screen)

The report opens on one page. Its top half (levels, progress and top 3) can be read in under 2 minutes; the rest of the page lists every other improvement:

1. **Where you are today**: one compact row per area with its level (Basic, Practicing or Advanced), the number behind it and what reaches the next level (§2.7)
2. **Progress on last month's priorities**: each habit with its before and after (hidden on the first run)
3. **Start here: your top 3**: the highest-priority actions, each with one line of evidence, one rewritten prompt of the person's own, and the estimated saving as a range
4. **All other improvements**: every remaining finding, in priority order, each with its saving and a link to its card
5. **Fix for good queue**: repeated problems with a ready fix and their status (New, Watching, Fixed, Came back)
6. **Your month in numbers**: tasks, turns per task, time and tokens, each with trend
7. **Explore all cards**: link into the full catalogue by section

**How priority is set:** priority = estimated saving (midpoint, in minutes) × confidence (high 1.0, medium 0.6, low 0.3) × ease (fix for good available 1.0, one habit change 0.7, several changes 0.4). Safety findings (section 11) always rank in the top 3 when present, because they carry risk rather than a saving. Ties go to the finding with more instances.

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
- Not a prompt checker inside the report (later: in-chat prompt rewriting).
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
| Discovery spike | Log feasibility, task segmentation, heuristic validation, baseline on 5–10 volunteers | H1 and H2 tested; segmentation agreed; R1 cards confirmed feasible |
| R1 (pilot) | Summary page with levels by area, all findings ranked and the top 3 marked, fix for good, 26 R1 cards, snapshots, sample mode, starter report | Acceptance criteria §17 pass; pilot health measures read after 2 months |
| R2 | 23 R2 cards (rubric judgements, secondary heuristics), quarter view polish | R2 cards meet the precision target |
| R3 | 5 R3 cards needing git history or several months of data | Feasibility confirmed |
| Later: skill tools | In-chat prompt rewriting | — |
| Later: claude.ai | Prompting-style coaching from a claude.ai data export | Export format and admin permission confirmed |
| Phase 2: org view | Person chooses to share numbers-only snapshots; team and org trends, groups of 5 or more only; for support and training, never monitoring or ranking | Privacy sign-off; pilot trust measures met |

**Out of scope for phase 1**

- Any server, upload or central collection of data
- A prompt checker inside the report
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
| UC13 | Refresh the doc rules | Skill maintainer | Quarterly, or when the docs change | Rules file updated with current guidance, links and date last checked |
| UC14 | See where I am today | P1, P2, P3 | Opens the summary page | A level for each area, the number behind it and what reaches the next level |

### 6.1 User journey

[user-journey.md](user-journey.md) follows one monthly run for three example users (mostly Basic, mostly Practicing and mostly Advanced) and lists the other paths, such as the starter report. [user-journey.html](user-journey.html) shows what each of them sees on screen, with made-up data.

## 7. Definitions

These rules make metrics exact and testable. The discovery spike validates them; any change bumps the metric version.

| Term | Definition | Detection |
| --- | --- | --- |
| Session | One Claude Code session log file | File per session |
| Task | A run of user turns in one session working toward one goal | Starts at session start, after `/clear`, or where Claude detects a change of goal (logged with reason). Subagent (sidechain) turns belong to their parent task |
| Turn | One user message and Claude's response to it, including tool calls | Log records |
| Correction | A user turn that rejects or redirects Claude's previous output | An interrupt, followed by a redirecting message; or a message judged as rejection or redirection by the rubric |
| Long loop | A task with 3 or more corrections | Count of corrections |
| Checked task | An edit task where a test, lint, type check or build command ran after the last edit and before the task ended | Bash commands matched against a pattern list plus project scripts in `package.json`, `Makefile` and similar. Asking to see the diff does not count |
| Likely completed | A task that ended with a passing check, a commit, or an acknowledgement, without abandonment | Labelled "likely" because the logs hold no ground truth |
| Abandoned | A task that ended after a correction with no later progress, and was not resumed within 7 days | Heuristic |
| Pasted bulk | A user message over 200 lines or 10,000 characters, whichever is reached first | Line and character count of the message; starting limit, tuned in discovery |
| Cold restart | A turn after more than 60 minutes idle whose input was mostly re-written to cache instead of read from it | Timestamp gap plus cache write and read token counts |
| Repeated problem | The same instruction or correction in 3 or more sessions within 30 days | Clustering of similar messages, confirmed by Claude |

## 8. How the skill runs

**Commands** (working name)

| Command | What it does |
| --- | --- |
| `/usage-coach` | Analyses the last 30 days and opens the report |
| `/usage-coach quarter` | Combines monthly snapshots into this quarter against last |
| `/usage-coach project <name>` | Analyses one project only |
| `/usage-coach exclude <project>` | Excludes a project from all future runs |
| `/usage-coach undo <fix>` | Restores the file a fix changed |
| `/usage-coach sample` | Builds the report on made-up data |

**The six steps**

1. **Collect (code, no AI).** Read session logs, CLAUDE.md files, settings, skills, hooks and MCP config, skipping excluded projects. Compute every Exact and Heuristic metric. Pick a sample of prompts and log instances for each card. Redact secrets.
2. **Reason (Claude).** Segment tasks where a goal change is unclear, classify task kind, judge prompt style against a versioned rubric, group repeated corrections, pick a fix for each, and write each card's insight. Uses the everyday model by default, within the run's token budget.
3. **Prioritise.** Rank every finding by estimated saving × confidence × ease of change (§2.4); mark the top 3 as priority actions.
4. **Report.** Write a self-contained local HTML page and open it in the default browser.
5. **Fix for good.** In the chat, offer each fix with its scope, exact diff and undo. Apply only on a yes.
6. **Snapshot.** Save a numbers-only monthly file with metric and rubric versions, so a full quarter survives the 30-day log cleanup.

## 9. Functional requirements

| ID | Requirement | Step | Use cases | Priority |
| --- | --- | --- | --- | --- |
| FR1 | Read session logs from the person's machine, tolerating unknown record types and missing or renamed fields; count and report what could not be read | Collect | UC1, UC6 | Must |
| FR2 | Read CLAUDE.md, CLAUDE.local.md and MEMORY.md files, user and project settings, installed skills, hooks, plugins and MCP config | Collect | UC1, UC9 | Must |
| FR3 | Compute every Exact and Heuristic metric in code, so numbers are exact and repeatable on the same logs | Collect | UC1, UC7 | Must |
| FR4 | Keep, for each card, the log instances behind it (date, project, redacted prompt snippet, what happened, turns) | Collect | UC3 | Must |
| FR5 | Segment tasks and classify them by kind (bug fix, feature, docs, review, question, analysis, other) per §7 | Reason | UC1 | Must |
| FR6 | Judge prompt style and AI-usage dimensions against a versioned rubric, quoting the person's own prompts | Reason | UC1, UC3 | Must |
| FR7 | Group repeated instructions and corrections across sessions, and pick the right fix type for each | Reason | UC4 | Must |
| FR8 | Estimate each card's saving per §12: deduplicated, with an achievability factor, shown as a range and labelled an estimate | Reason | UC1 | Must |
| FR9 | Show an insight only with evidence; mark findings from fewer than 5 instances or fewer than 5 sessions as low confidence | Reason | UC1, UC3 | Must |
| FR10 | Produce a self-contained HTML report (no external scripts, fonts or calls) and open it in the default browser | Report | UC1 | Must |
| FR11 | Open on the summary page (§2.4), then the 12 sections, Fix for good, Progress and About pages | Report | UC1, UC8 | Must |
| FR12 | Give every card an ⓘ icon (meaning, counting rule, source type, confidence) and a drill-down (§10) | Report | UC2, UC3 | Must |
| FR13 | Match each insight to a rule in a bundled doc rules file: rule, plain summary, link, date last checked | Report | UC3, UC13 | Must |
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

## 10. Report requirements

The report is a light, professional page in the style of Google Analytics: the summary page first, then self-explaining cards that open into the person's own evidence.

**Layout**

- Left menu: Summary, sections 1–12, Fix for good, Progress, About
- Top bar: period (month or quarter), project filter, "compare to previous period"
- Coaching tone: suggestions, never an overall score or a ranking
- Levels are written as words, not shown by colour alone

**Every metric card shows**

1. Name with an **ⓘ icon**: what it measures, how it is counted, source type (Exact, Heuristic, Judged) and confidence
2. The person's number against a suggested goal, with trend
3. A one-line insight
4. The estimated saving as a range (tokens, turns or minutes)
5. A "this is wrong" control

**Clicking a card opens a drill-down with**

1. **Your logs:** the instances, each with date, project, redacted prompt snippet, what happened and turns taken
2. **What caused it:** the pattern behind them, in one or two lines
3. **How to improve:** one action, with one of the person's own prompts rewritten
4. **From the docs:** a 2–3 line plain summary and the link
5. **Fix for good:** the rule, hook, skill or permission rule, where one exists, with its scope

**Empty and edge states:** first run (no progress block), fewer than 10 sessions (starter report), card with too little evidence (shown as "not enough data yet", not as zero), unreadable records (count shown on About).

## 11. Metric catalogue

54 cards in 12 sections. Goals are suggested defaults. Improvement examples are as in [metric-catalogue-v1.md](metric-catalogue-v1.md).

**Source:** **E** Exact, counted from logs or config. **H** Heuristic in code, validated against a labelled sample. **J** Judged by Claude against a versioned rubric. **G** Needs git history or several months of data.
**Release:** R1 pilot, R2 after validation, R3 after feasibility is confirmed.

| Section | Card | ⓘ What it measures | Source | Release | Personas |
| --- | --- | --- | --- | --- | --- |
| 1 Prompt craft | Clear first prompts | First prompts giving the file, the problem and how to check (goal 70%) | J | R1 | All |
| 1 Prompt craft | Goal stated | Says the outcome and why, not just the action | J | R2 | All |
| 1 Prompt craft | Constraints given | States the rules Claude must keep | J | R2 | All |
| 1 Prompt craft | Definition of done | Says when the task is finished | J | R2 | All |
| 1 Prompt craft | Examples shown | Points to a pattern to follow | H | R2 | All |
| 1 Prompt craft | Bundled asks | Unrelated requests in one message | J | R2 | All |
| 2 Steering | Corrections per task | Corrections per task (goal under 1.5) | H | R1 | All |
| 2 Steering | Long loops | Tasks with 3 or more corrections (goal under 10%) | H | R1 | All |
| 2 Steering | Feedback quality | Corrections that say why and what is expected | J | R2 | All |
| 2 Steering | Early stops | Interrupts while Claude heads the wrong way, against late corrections | E | R1 | All |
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
| 5 Planning | Plan before big changes | Plan mode before changes to 4 or more files (goal 50%) | E | R1 | All |
| 5 Planning | Task size | Very large asks in one go (files changed per task) | E | R2 | All |
| 5 Planning | Explore first | Files read before they were edited | E | R2 | P1, P2 |
| 5 Planning | Thinking effort | Effort level matched to task difficulty | E + J | R2 | All |
| 6 Project memory | CLAUDE.md coverage | Active projects with a CLAUDE.md (goal 100%) | E | R1 | All |
| 6 Project memory | CLAUDE.md health | Files over 200 lines, outdated or duplicated | E | R1 | All |
| 6 Project memory | Repeated instructions | The same instruction in 3 or more sessions | H + J | R1 | All |
| 6 Project memory | Repeated mistakes | The same correction across sessions | J | R1 | All |
| 7 Automation | Pasted procedures | The same steps pasted 3 or more times | H | R1 | All |
| 7 Automation | Must-never-break rules | Always or never rules said repeatedly | J | R2 | All |
| 7 Automation | Subagent use | Side work delegated to subagents | E | R1 | All |
| 7 Automation | Headless runs | Repeatable jobs run by hand | H | R2 | P1 |
| 7 Automation | Power features used | How many of 12 power features are used | E | R1 | All |
| 8 Models and cost | Model fit | Quick tasks on the top model (goal under 10%) | E + J | R1 | All |
| 8 Models and cost | Cost per finished task | Tokens per likely-completed task, and its trend | H | R2 | All |
| 8 Models and cost | Cache efficiency | Share of input read from cache (goal over 60%) | E | R1 | All |
| 9 Thinking partner | Range of use | Kinds of work given to Claude | J | R2 | All |
| 9 Thinking partner | Options asked | Asking for alternatives and trade-offs | J | R2 | All |
| 9 Thinking partner | Learning | Asking why, and needing less help over time | G | R3 | All |
| 9 Thinking partner | Prompt style | Overall style, such as Commander or Architect | J | R2 | All |
| 10 Speed and flow | Time to result | Minutes from first prompt to a working result | G | R3 | All |
| 10 Speed and flow | Approval waits | Permission prompts for commands that are always approved | E | R2 | All |
| 10 Speed and flow | Parallel work | Tasks run side by side | E | R2 | P1 |
| 10 Speed and flow | Resume vs re-explain | Picking up earlier work with resume rather than retyping | E + H | R2 | All |
| 11 Safety | Risky allow rules | Rules that allow too much | E | R1 | All |
| 11 Safety | Secret files touched | Claude reading or editing .env or key files | E | R1 | All |
| 11 Safety | Skip-permissions mode | Sessions with permission checks off | E | R1 | All |
| 12 Outcomes | Tasks completed | Likely-completed tasks (§7) | H | R2 | All |
| 12 Outcomes | Tasks abandoned | Tasks dropped halfway (§7) | H | R2 | All |
| 12 Outcomes | Turns per task | User turns per task, and trend (replaces "Turns to result" until completion is reliable) | E | R1 | All |
| 12 Outcomes | Potential savings | Deduplicated total of estimated savings, as a range (§12) | Derived | R1 | All |

Totals: R1 26 cards, R2 23, R3 5.

## 12. How savings are estimated

1. **Per occurrence cost** comes from the person's own logs: tokens per extra turn (including re-sent context), minutes per turn (median gap between turns), minutes per loop.
2. **Gap** is the difference between the person's number and the suggested goal; no saving is shown when the person meets the goal.
3. **One primary cause per occurrence:** each turn or token is counted on one card only (for example a correction turn counts under Corrections per task, not again under Cost of corrections or Long loops). Related cards cross-reference instead of adding up.
4. **Achievability factor:** realistic saving = gap × cost per occurrence × achievability (default 50%). The range shown runs from 25% to 75%.
5. Every saving is labelled an estimate, and the ⓘ text gives the method.

## 13. Non-functional requirements

| ID | Area | Requirement |
| --- | --- | --- |
| NFR1 | Privacy | Runs on the person's machine. Sampled prompts are processed only by the Claude model the person already uses for Claude Code, under the same account and terms. Nothing is sent to any other service, and no data is stored off the machine |
| NFR2 | Privacy | Report, snapshots and fix log are stored in the user's Claude config folder, readable only by the user; snippets are redacted (FR24) |
| NFR3 | Consent | Changes nothing (CLAUDE.md, settings, skills, hooks, reminders) without an explicit yes; every change can be undone |
| NFR4 | Trust | Self-coaching only: no overall score, ranking or performance review; levels are per area and private (§2.7) |
| NFR5 | Accuracy | Every number is computed by code and traceable to the log instances behind it |
| NFR6 | Accuracy | Heuristic (H) and judged (J) cards reach at least 80% precision on a labelled set of at least 200 instances before they show at normal confidence; otherwise they are labelled "experimental" |
| NFR7 | Consistency | Metric definitions and the rubric are versioned; the same logs give the same Exact and Heuristic numbers on every run; judged cards are stable within ±5 percentage points across reruns |
| NFR8 | Robustness | Copes with log format changes and unknown record types, and reports what it could not read |
| NFR9 | Cost | A run over 30 days of logs uses under 200,000 tokens by default (proposed; to be set in discovery), on the everyday model |
| NFR10 | Performance | Finishes in under 2 minutes for 30 days of logs, excluding the Reason step's model time, and under 5 minutes end to end |
| NFR11 | Accessibility | Report meets WCAG 2.1 AA; works at laptop and narrow window widths |
| NFR12 | Platforms | macOS, Linux and Windows (including WSL) paths |
| NFR13 | Currency | The doc rules file is refreshed every quarter and shows the date last checked |
| NFR14 | Code quality | Typed, tested and linted before each release; parser tested against log samples from at least 3 Claude Code versions |

## 14. Data sources and coverage

| Source | Location | What it gives | Constraint |
| --- | --- | --- | --- |
| Session logs | `~/.claude/projects/<project>/<session>.jsonl` | Prompts, replies, tool calls, model, effort, tokens (including cache reads and writes), timestamps, interrupts, compaction, permission mode and decisions, subagent markers, working folder, git branch, entry point, version | Internal format that changes between versions; kept 30 days by default (`cleanupPeriodDays`) |
| Project memory | CLAUDE.md, CLAUDE.local.md and MEMORY.md per project; `~/.claude/CLAUDE.md` | Whether rules exist, their size and content | None |
| Settings | `~/.claude/settings.json` and project settings | Permissions, hooks, retention | Read only unless the person says yes |
| Extensions | Skills, plugins, MCP config | Installed against used | None |
| Claude Code docs | code.claude.com/docs pages, summarised in the bundled rules file | Guidance and link on each card | Docs change; checked every quarter |

**Not covered in phase 1:** Claude Code sessions run on other machines or in the cloud (claude.ai/code), claude.ai chats, and git history (needed for R3 cards). The About page says so.

To keep more than 30 days of raw logs, the person may raise `cleanupPeriodDays`, only after a yes. Monthly snapshots work without it.

## 15. Delivery plan

| Stage | Duration (proposed) | Work | Exit criteria |
| --- | --- | --- | --- |
| Discovery spike | 2 weeks | Parser on 5–10 volunteers' logs (run locally by each volunteer); task segmentation; label 200+ instances for the R1 heuristic and judged cards; baseline; test H1 and H2; confirm the level thresholds (§2.7) | §4 discovery exit criteria |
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
| Doc rules refresh each quarter | Accountable | Responsible | — |
| Pilot survey | Responsible | Consulted | Answer the survey |

## 17. Acceptance criteria

Release 1 is done when all of these pass on real logs from at least 3 volunteers.

- [ ] `/usage-coach` opens the summary page in the default browser, with levels by area, progress (from the second run), the top 3 priority actions, every other finding in priority order, the fix queue and month in numbers
- [ ] Every area level matches the §2.7 thresholds, including values exactly on a threshold; thin evidence shows "not enough data yet"; no overall level appears anywhere
- [ ] All 26 R1 cards show real values, or "not enough data yet" where evidence is thin
- [ ] Every card has an ⓘ explanation with source type and confidence, evidence from the person's own logs, and a working drill-down
- [ ] Every drill-down has the instances, the cause, one action with a rewritten prompt, a docs summary and a working link
- [ ] R1 heuristic and judged cards meet 80% precision on the labelled set, or are labelled "experimental"
- [ ] Running twice on the same logs gives identical Exact and Heuristic numbers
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
- The log reader from Vibe Wrapped can be reused and extended.
- Volunteers can label their own instances locally for validation.

**Risks**

| Risk | Impact | Mitigation |
| --- | --- | --- |
| The skill feels like surveillance | People stop using it | Local only, no scores, nothing shared in phase 1, exclusions, accurate privacy wording |
| Heuristics misread the logs | Wrong advice | Validation target (NFR6), "experimental" label, "this is wrong" control |
| Levels feel like a grade, or a level is wrong | People feel judged or stop trusting the report | One area at a time, no overall level, number and evidence shown, private, thresholds checked in discovery |
| Report overload | People skim and leave | Top 3 marked first, everything else ranked below; progressive disclosure |
| The log format changes | Metrics break | Tolerant parser; tests on several versions; coverage shown on About |
| A definition change looks like progress | Misleading trends | Versioned metrics; trends only across same version |
| A fix breaks someone's workflow or a teammate's setup | Loss of trust | Personal scope by default, diff, backup, undo, dry-run hooks, least-privilege allow rules |
| Savings look too precise or too large | Loss of trust | Deduplication, achievability factor, ranges, method in ⓘ |
| The run itself costs many tokens | Undercuts the message | Token budget, everyday model, cost shown |
| Doc guidance changes | Outdated advice | Dated rules file; skill maintainer refreshes it each quarter |
| Discovery shows a small problem | Weak business case | H1 and H2 gates; narrow scope before further build |

**Open decisions**

- [ ] Skill name (working name: Claude Usage Coach, command `/usage-coach`)
- [ ] Goals: fixed suggested defaults, or editable by each person
- [ ] Level thresholds (§2.7): proposed, to be confirmed in discovery
- [ ] Run token budget (NFR9) after discovery
- [ ] Skill maintainer (who builds the skill and refreshes the doc rules)

**Decided (Dec 13, 2026)**

- [x] R1 / R2 / R3 split in §11 accepted; all 26 R1 cards kept after the review in [release1-cards-review.md](release1-cards-review.md)
- [x] Every finding is shown in priority order; the top 3 are marked as priority actions (no monthly limit)
- [x] Fixes default to personal scope; project scope only when the person chooses it
- [x] Savings use a 50% achievability factor, shown as a 25–75% range
- [x] The summary page shows Basic, Practicing or Advanced for each area, with no overall level (§2.7)
- [x] Pasted bulk starts at 200 lines or 10,000 characters; only test, lint, type check and build commands count as a check (§7)
- [x] Phase 1 targets individuals only; organisation owners, pilot teams and sharing sign-off move to phase 2
