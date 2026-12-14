# Claude Usage Coach: requirements v4

Dec 13, 2026 · @Hari · Final for discovery · Working name

This is the full version of the [one-page summary](one-page-summary.md), in the same order. It replaces v3, which is in the [archive](archive/README.md) with the older documents.

**New in v4:** every metric has a **current number, a target for next month and a final target**, in percent (§4). All 26 metrics sit in the 7 groups from the one-pager. Everything decided in v3 still holds.

**Words used here:** a *metric* and a *card* are the same thing; the card is how the report shows the metric. *R1* is the first release, with 26 metrics.

| Part | Sections |
| --- | --- |
| The product | 1 What it is · 2 How it works · 3 What the report shows · 4 The 26 metrics |
| The rules behind it | 5 Definitions · 6 Savings · 7 Sharing and privacy |
| What to build | 8 Use cases · 9 Functional requirements · 10 Non-functional requirements · 11 Data sources |
| How we run it | 12 Success measures · 13 Scope, plan and roles · 14 Acceptance criteria · 15 Risks and decisions · 16 Later metrics |

---

## 1. What it is

A Claude Code command, `/usage-coach`. It looks at how a person has used Claude Code, finds the habits that waste time or usage, and shows which Claude feature fixes each one. It works for coding, emails, research and any other work done in Claude Code.

### 1.1 The problem

Claude Code users repeat avoidable habits: vague first prompts, long correction loops, unchecked changes, overloaded sessions and the most expensive model on quick tasks. They do this not because guidance is missing, but because **they cannot see their own patterns**, and the guidance that exists is generic and arrives at the wrong moment. Mistakes corrected in the chat are not fixed in the setup, so they come back. The cost is lost time and frustration for each person, wasted tokens for the organisation, and no evidence of whether training or adoption work is paying off.

### 1.2 Root causes

| # | Root cause | What it looks like today | What the product must do |
| --- | --- | --- | --- |
| RC1 | **Invisible patterns.** Nobody sees their own habits or what they cost | A person who needs 4 corrections a task thinks that is normal | Show each person their own numbers and the instances behind them |
| RC2 | **Generic guidance.** Docs and training are written for everyone | Advice doesn't map to the person's projects, prompts or role | Tie every suggestion to the person's own prompts and logs |
| RC3 | **Wrong moment.** Guidance is read once, if ever, before habits form | Best practice is forgotten by the next busy week | Repeat monthly, focus on a few habits at a time |
| RC4 | **Fixes don't stick.** Corrections live in one chat, not in the setup | "Use pnpm" typed in 6 sessions; the same money-rounding bug corrected 4 times | Turn repeated corrections into a CLAUDE.md rule, hook, skill or permission rule, then check it worked |
| RC5 | **No measurement.** No baseline for anyone | Training and enablement can't show impact | Save a numbers-only monthly snapshot so progress is visible |

### 1.3 Who it is for

Each employee, to improve themselves. The company sees nothing unless the employee chooses to share a summary (§7). The report leads with time and turns, because that is what the person feels, and shows usage second.

| Persona | Who they are | What they need | Cards that don't apply |
| --- | --- | --- | --- |
| P1 Daily developer | Uses Claude Code most days | Top 3 time savers and fixes for good | — |
| P2 New adopter | Started in the last 3 months, or fewer than 10 sessions | Features they're missing, tied to their tasks | Trend cards until there are 2 snapshots |
| P3 Non-developer | PM, QA, BA or designer | Plain-words coaching on asking, context and checking | Test, lint and build checks; headless runs; worktrees |
| P4 Tech lead (phase 2) | Leads 5 to 15 users | Team trends and shared skills worth creating | — |
| P5 AI enablement lead (phase 2) | Runs Claude training | Where training would help most | — |
| P6 Leadership (phase 2) | CTO, delivery head | Adoption and efficiency across teams | — |

The persona is inferred from the logs (share of code edits and test commands) and shown on the About page; the person can change it.

### 1.4 Why not just use what exists

| Option | What it does well | Why it falls short |
| --- | --- | --- |
| Claude Code docs | Accurate, complete guidance | Generic; long; read once; no link to the person's work (RC2, RC3) |
| Training sessions | Builds awareness | One-off; same content for every role; impact unmeasured (RC3, RC5) |
| `/insights` (built into Claude Code) | Analyses recent local sessions and writes a local HTML report: what the person works on, friction points and features to try | **The closest alternative, so the coach builds on it (§2.4).** [Its docs](https://code.claude.com/docs/en/costs#analyze-your-usage-patterns) describe no month-to-month tracking against a target, levels, fixes with backup and undo, recheck of last month's advice, or summary made for sharing (RC4, RC5) |
| `/usage` and `/doctor` (built in) | Usage breakdown with recommendations; setup checkup with fixes | Cover usage and setup, not how the person asks, corrects or plans |
| Admin usage analytics | Shows spend, seats and activity | Volume, not habits; organisation level only; no guidance (RC1, RC2) |
| Year-in-review recap tools | Engaging look back at usage, local and private | Celebrates rather than coaches; no fixes; no follow-through (RC4) |
| Peer tips | Practical and trusted | Patchy; depends on who you sit near |

### 1.5 Design principles

1. **Private by design.** Runs on the person's machine. Nothing is shared unless the person shares it themselves (§7).
2. **Evidence or silence.** No insight without instances from the person's own logs. Weak evidence is marked low confidence.
3. **Priority before coverage.** Every finding is shown, in priority order. At most 3 are marked as priority actions so the person knows where to start.
4. **Fix, don't just tell.** Where a repeated problem has a lasting fix, offer to make it, safely.
5. **Measure the change.** Last month's priority actions are rechecked first.
6. **Suggest, never score.** No overall score, ranking or grade. Levels describe one area at a time and are never combined (§3.3).

### 1.6 What it is not

- Not a performance tool: no scores, rankings or manager view. Levels and targets are for the person only.
- Not a live prompt checker: it reviews prompts already sent.
- Not a replacement for the docs: it summarises and links them.

---

## 2. How it works

### 2.1 One run, step by step

1. **Collect.** Run `/insights` internally (§2.4). Everything else in this step is code, with no AI: read session logs, CLAUDE.md files, settings, skills, hooks and MCP config, skipping excluded projects. Compute every Exact and Heuristic metric. Pick a sample of prompts and log instances for each card. Redact secrets.
2. **Reason (Claude).** Split sessions into tasks where a goal change is unclear, name the kind of work, run both coaches (§2.5), match each finding to the feature guide, judge prompts against a versioned rubric, group repeated corrections, pick a fix for each, and write each card's insight. Uses the everyday model by default, within the run's token budget. Save each decision locally as record IDs and labels, with no message text. Later runs on the same logs and rubric version reuse it, so the numbers repeat.
3. **Prioritise.** Rank every finding (§3.2), mark the top 3, and set next month's target for every metric (§4.1).
4. **Report.** Write a self-contained local HTML page and open it in the default browser.
5. **Fix for good.** In the chat, offer each fix with its scope, exact diff and undo. Apply only on a yes. When a project has no CLAUDE.md, the coach writes a suggested version for it and asks whether to create it.
6. **Snapshot.** Save a numbers-only monthly file with the numbers, next month's targets, and metric and rubric versions, so a full quarter survives the 30-day log cleanup.
7. **Recheck, next month.** Compare each number with the target set last month, and recheck applied fixes first.

The [user journey](user-journey.md) follows one run for three example users, and the [journey page](user-journey.html) shows what each of them sees, with made-up data.

### 2.2 Commands

| Command | What it does |
| --- | --- |
| `/usage-coach` | Analyses the last 30 days and opens the report |
| `/usage-coach quarter` | Combines monthly snapshots into this quarter against last |
| `/usage-coach project <name>` | Analyses one project only |
| `/usage-coach exclude <project>` | Excludes a project from all future runs |
| `/usage-coach undo <fix>` | Restores the file a fix changed |
| `/usage-coach share` | Makes a numbers-only summary the person can check and send themselves |
| `/usage-coach sample` | Builds the report on made-up data |

### 2.3 First run

Before reading any log, the skill shows a short notice in the chat and waits for a yes. It says what is read, that sampled prompts are processed by the Claude model the person already uses, that `/insights` is run as part of it and uses some of their plan, where the report and snapshots are kept, that nothing is shared unless they share it, and how to exclude a project.

### 2.4 One command, with `/insights` inside

The person runs only `/usage-coach`. The coach runs `/insights` itself, in the background, through the `claude` command, then joins the results with the logs by session ID.

| Source | What the coach takes from it |
| --- | --- |
| `/insights` data, per session | Goal, kind of work, outcome, what went wrong and why |
| Session logs | Every number: tokens, model, turns, corrections, breaks, plan mode, repeated instructions, safety settings |
| Feature guide (§4.4) | The best feature, how to use it, related features |

Each wrong usage then shows **what happened → what it cost → the best feature → how to stop it**, and the next run shows whether it went down.

**Rules**

1. **Logs win on numbers.** Token and message counts always come from the logs. The `/insights` counts can be far too low: in one tested session it saved 13 messages where the log had 75.
2. **It is a help, not a must.** Its data files are not documented and can change. If the files are missing or unreadable, `claude` is not signed in, or the run fails or takes over 5 minutes, the coach finishes from the logs alone and says so on the About page.
3. **Check before running.** Confirm that `claude` is installed and signed in first. Look in the usual install folders (such as `/opt/homebrew/bin` and `~/.local/bin`) as well as the PATH, because `claude` can be installed and still give "command not found". Keep a copy of the latest `/insights` report and put it back if the run fails, because a failed run can overwrite it.
4. **Reuse recent results.** If `/insights` ran in the last 24 hours and covers the latest sessions, don't run it again. `/insights` also reuses its own saved results, and a session that continued after the last run can keep its old result. When a log is newer than the saved result, the coach marks that session's goal and friction as out of date and relies on the log.
5. **Exclusions come first.** `/insights` reads every project. If the person has excluded any, the coach asks before running it, and drops the excluded projects from the results. It uses only the per-session data, never the text of the `/insights` report, because that text mixes all projects.
6. **Whole sessions only.** `/insights` describes a session, not each task in it, and can count a copied session twice. The coach still splits tasks and removes copies (§5).
7. **Trends come from counts, not wording.** The `/insights` report text changes between runs on the same sessions. Month-to-month progress uses only numbers the coach computes from the logs and the saved per-session data.

**Tested on Dec 13, 2026 (Claude Code 2.1.128, one Mac, 9 sessions):** once signed in, `claude -p "/insights"` ran from a script with no typing and wrote a full report in 58 seconds, about $0.41 at API list prices. It reused the saved per-session results, so a first run will use more. Signed out, it failed and replaced the latest report with a thin one. Still to confirm in discovery: a first run with many sessions, and people who use only the desktop app, whose `claude` command may be missing or signed out.

### 2.5 The two coaches

Both start from the same place: the logs, split into tasks, with the kind of work named for each task. One set of rules works for everyone. Nothing is set up per person, team or computer. Claude judges by meaning, so it works for any kind of work, in any language or mix of languages, and for steps retyped in different words.

**Feature coach: what the person did.** Every finding follows one pattern:

> What you did → the best Claude feature → how to use it → related features → docs link

It picks the feature from the feature guide (§4.4), which is built from the Claude Code docs. It never suggests a feature that is not in the guide, or one the person already uses for that work.

**Prompt and loop coach: how the person asked.** It checks the first prompt of each task, then counts the corrections that followed, why they were needed, and the better first prompt that could have avoided them. The check has three parts that fit any work:

| Kind of work | What you want | The context | What a good result looks like |
| --- | --- | --- | --- |
| Code change | The problem or change | The file, and a pattern to follow | The test, build or behaviour that proves it |
| Email or document | Who it is for and why | The key points and the source | Length, tone and format |
| Analysis or research | The question to answer | The data or sources to use | The decision it supports, and the format |
| Setup or operations | The end state | The machine, app or account | How to confirm it works |

A first prompt is clear when it has all three parts for its kind of work. Short replies inside a task, such as "yes, push it", are not checked. Open questions while exploring are not marked down.

**All 26 metrics feed the coaches.** Each one names the feature it can suggest (§4.4). The report shows only metrics that fit the person's kind of work.

### 2.6 How judged metrics work (decided Dec 14, 2026)

**This section replaces** every other part of this document that splits sessions into tasks, judges each message, or gives a percentage or average for a metric in the first table below.

**Why it changed.** In the first version, Claude labelled every message with a long list of rules. On one person's 247 messages, two runs gave the same label only about 73% of the time. Stricter rules raised that to 81%, but made the rules longer and tuned them to one person's chats. The exact percentages changed between runs, although the advice mattered more.

**What happens now**

1. **Claude reviews whole chats**, the way an experienced colleague would, with a short guide and no word lists. For each chat it writes what it was for, two ratings, up to 8 moments worth learning from, and any rules or steps the person repeats.
2. **Code turns the reviews into levels and counts.** A level is the average of the chats. A problem seen in one chat is an accident; in two or more it is a habit.
3. **No exact score for a judgement.** Judged metrics show a level or a number of chats, with the person's own examples. Counted metrics keep their percentages.
4. **Next month** is the next level, or no longer a habit. The halfway rule (§4.1) applies to counted metrics only.
5. **Ranking** uses the share of chats a finding touches and how easy it is to fix, until time savings can be measured.

**Judged metrics in the first version**

| Metric (§4.2) | Name in the report | What it shows | Shown as |
| --- | --- | --- | --- |
| 1 | Clear prompts | How often Claude had what it needed the first time | Level |
| 2 | Corrections | How quickly problems were put right | Level |
| 3 | Long loops | Chats where one request took 3 or more corrections | Chats |
| 4 | Early stops | Chats with a wrong turn where you stopped Claude early | Chats, target half or more |
| 7 | Long pasted text | Chats where a long text was pasted instead of opening the file | Chats |
| 13 | Big work without a plan | Chats where bigger work had to change because it started without a plan | Chats |
| 14 | Mistakes you had to find | Chats where you found a mistake Claude could have found itself | Chats |
| 15 | Repeated instructions | Chats where you typed a rule you also gave in another chat | Chats |
| 17 | Repeated steps | Chats where you asked for the same steps as in another chat | Chats |
| 22 | Model fit | Chats with only quick, simple work on a top model | Chats |

**Counted metrics in the first version**

| Metric (§4.2) | Name in the report | What it shows | Shown as |
| --- | --- | --- | --- |
| 6 | Messages per chat | Average messages you sent in a chat | Average, trend only |
| 8 | Overlong sessions | Sessions that hit automatic compaction | Percent |
| 9 | Cold restarts | Sessions resumed after the cache expired | Percent |
| 10 | Cache breaks | Sessions where a model switch reset the cache | Percent |
| 11 | Cache efficiency | Input read from the cache | Percent |
| 12 | Unused MCP servers | Connected servers never used | Percent |
| 18 | CLAUDE.md coverage | Active projects with a CLAUDE.md | Percent |
| 19 | CLAUDE.md health | CLAUDE.md files that are too long or repeat lines | Percent |
| 20 | Power features used | Power features used, out of those that apply | Percent |
| 21 | Subagent use | Sessions that used a subagent | Percent |
| 23 | Risky allow rules | Allow rules that are too wide | Percent |
| 24 | Secret files touched | Sessions that opened a secret file | Percent |
| 25 | Skip-permissions mode | Sessions with permission checks off | Percent |

**How four metrics changed, because chats are no longer split into tasks**

- **Long loops:** every message that says the result is still wrong counts, also when something else is wrong each time. New wishes don't count.
- **Early stops:** the chats where the person stopped Claude, out of all chats where they stopped it or the review found a wrong turn. Stops are counted exactly. It needs 5 such chats, and it shows chats, never a percentage.
- **Turns per task** is now **Messages per chat**. It has no target, because a long chat can be good work. The report says if it went up, down or stayed about the same (within 10%).
- **Model fit:** a chat counts when it has 3 messages or fewer and 2 changed files or fewer, a top model gave every answer, and the review calls the work simple. Changes made by a shell command are not seen. Two such chats are a habit. Top models are the Opus, Fable and Mythos families, checked against the price list on Dec 14, 2026.
- Long loops and Early stops are not ranked. They support Corrections, which holds the advice.

**Not built yet:** Cost of corrections, Repeated mistakes and Potential savings. Cost of corrections needs to know exactly which messages are corrections, and that was the part that changed between runs.

**How it is tested:** the same chats are reviewed several times, from made-up people with different jobs and from volunteers. The level and the top 3 must stay the same.

---

## 3. What the report shows

### 3.1 The summary page (first screen)

The top half (levels, progress and top 3) can be read in under 2 minutes.

1. **Where you are today:** one row per area with the number now, next month's target, the final target and the level (§3.3)
2. **Progress on last month's priorities:** before, after, the target that was set, and the status (§4.1). Hidden on the first run
3. **Start here, your top 3:** what the person did, their goal (now → next month → target), the best Claude feature, how to use it (with one of their own prompts rewritten where that helps), related features, a docs link and the estimated saving as a range
4. **All other improvements:** every remaining finding, in priority order, each with its saving and a link to its card
5. **All 26 metrics:** now, next month and target, in the 7 groups (§4.2)
6. **Fix for good queue:** repeated problems with a ready fix and their status (New, Watching, Fixed, Came back, Undone)
7. **Your month in numbers:** tasks, turns per task, time and tokens, each with trend

### 3.2 How findings are ranked

**How priority is set:** priority = impact × confidence × ease.

- **Impact** puts time and usage on one scale: share of the month's active time saved + half the share of the month's usage saved (§6). Usage counts half because the person feels time first (§1.3).
- **Setup cards** have no measured saving, so they take a fixed impact of 2% (proposed) and show "Setup" instead of a number.
- **Confidence** is high 1.0, medium 0.6 or low 0.3. **Ease** is 1.0 when a fix for good is available, 0.7 for one habit change and 0.4 for several.
- **Safety** findings take the top places, up to 3, because they carry risk rather than a saving: permission checks off first, then risky allow rules, then secret files.
- **Linked cards** (§4.3) are not ranked. They show as evidence under the card that holds the saving.
- Ties go to the finding with more instances.

### 3.3 Where you are today: levels by area

This block answers "where am I with Claude Code?" before the report says what to change. Each area takes its level from one metric, so the person can always open the evidence behind it. The thresholds are proposed; the discovery spike confirms them.

| Area | Metric behind it (§4.2) | Basic | Practicing | Advanced | Personas |
| --- | --- | --- | --- | --- | --- |
| Prompting | Clear first prompts | Under 35% | 35% to under 70% | 70% or more | All |
| Steering | Corrections per task | Over 3.0 | 1.5 to 3.0 | Under 1.5 | All |
| Context | Overlong sessions, as a share of all sessions | Over 30% | 10% to 30% | Under 10% | All |
| Checking | Checked changes | Under 30% | 30% to under 60% | 60% or more | P1, P2 |
| Planning | Plan before big changes | Under 25% | 25% to under 50% | 50% or more | All |
| Project memory | CLAUDE.md coverage | Under 50% | 50% to under 100% | 100% | All |
| Features | Power features used, as a share of those that apply to the persona | Under a third (0–3 of 12) | A third to under two thirds (4–7 of 12) | Two thirds or more (8+ of 12) | All |
| Model choice | Model fit | Over 30% | 10% to 30% | Under 10% | All |

**Advanced starts exactly at the final target** in §4.2, so reaching the target and reaching Advanced are the same thing.

**Rules**

1. **Set by code.** The level comes only from the card's number and the table above. Claude never picks a level.
2. **No overall level.** Levels are never averaged, totalled or compared with other people.
3. **Enough evidence only.** An area with fewer than 5 instances in the period shows "not enough data yet", not Basic. Project memory needs 1 active project. With fewer than 10 sessions, the starter report replaces the block.
4. **Honest at the edges.** A percentage within 5 points of a threshold is marked "close to" the neighbouring level, because judged numbers can move that much between runs (NFR7). 100% is never marked. If the card is experimental (NFR6), so is the level.
5. **Same thresholds for everyone.** Levels use the default thresholds even if goals become editable (§15). Thresholds are versioned with the metrics, and a level change is shown only between matching versions.
6. **Safety has no level.** Safety findings go straight to the top 3 (§3.2).
7. **Private.** Levels are never part of a shared summary, in any phase.

If a later change moves or drops one of these 8 cards, its area leaves the block until the card returns.

### 3.4 Pages and layout

A light, professional page in the style of Google Analytics: the summary first, then self-explaining cards that open into the person's own evidence.

| Page | Content |
| --- | --- |
| Summary | §3.1 |
| The 7 metric groups | The metric cards (§4.2), each with ⓘ and drill-down |
| Fix for good | Every repeated problem, its fix, scope, date applied, status, undo |
| Progress | Month by month against each month's target, and this quarter against last; only metrics with the same definition version are compared |
| About this report | What was read, what could not be read, data coverage, the run's own token cost, metric and rubric versions |

- Left menu: Summary, the 7 groups, Fix for good, Progress, About
- Top bar: filters for period (month or quarter), project and kind of work, and "compare to previous period". Filters work inside the page, with no connection needed. Targets are set on the whole month, so a filtered view shows numbers without targets
- Coaching tone: suggestions, never an overall score or a ranking
- Levels and statuses are written as words, not shown by colour alone
- **Empty and edge states:** first run (no progress block), fewer than 10 sessions (starter report), too little evidence (shown as "not enough data yet", not as zero), unreadable records (count shown on About)

### 3.5 What each metric card shows

1. Name with an **ⓘ icon**: what it measures, how it is counted, source type (Exact, Heuristic, Judged) and confidence
2. **Now → next month → target**, with the trend
3. A one-line insight
4. The estimated saving as a range (minutes, or share of usage), or "Setup" or "Safety" where no saving applies; linked cards point to the card that holds the saving
5. A "this is wrong" control

**Clicking a card opens:**

1. **Your logs:** the instances, each with date, project, redacted prompt snippet, what happened and turns taken
2. **What caused it and what it cost,** in one or two lines
3. **Best feature and how to use it:** one action, with one of the person's own prompts rewritten where that helps, and related features
4. **From the docs:** a 2–3 line plain summary and the link
5. **Fix for good:** the rule, hook, skill or permission rule, where one exists, with its scope

**Explain, don't only point.** Every finding says in detail why it matters for this person, what to do step by step, and gives a ready version to copy where one helps, such as a better prompt or a suggested CLAUDE.md. The report doesn't ask the person to check how chats were split into tasks. The team tests that separately (§14).

---

## 4. The 26 metrics

### 4.1 Current, next month and target

Every metric shows three numbers:

| Number | What it is | Who sets it |
| --- | --- | --- |
| **Current** | The person's own number for the last 30 days | Counted from their logs |
| **Next month** | A realistic step for the next 30 days | Worked out by the rule below |
| **Target** | The final goal, the same for everyone except Turns per task, which starts from the first report | §4.2 |

**The rule for next month: go halfway to the target.**

1. **Halfway.** Next month = the middle point between current and target, rounded to a whole percent on the side of the target. *Example: 52% clear first prompts, target 70%, so next month is 61%.*
2. **Small gap: finish it.** When the gap is 10 points or less, next month is the final target. For the two averages, a gap of up to 20% of the target counts as small.
3. **One-time fixes: finish them.** Unused MCP servers, CLAUDE.md coverage, CLAUDE.md health, Subagent use and the three Safety metrics go straight to the final target, because one action closes the gap.
4. **Target met: keep it.** The card shows "Keep it" and the final target stays.
5. **Missed: same target again.** If next month's target is missed, it stays the same for another month. It never gets easier, and there is no penalty.
6. **Thin evidence: no monthly target.** Metrics with too little data (FR9) show only the final target until there is enough.
7. **Next month is the target: say so.** When next month's step is the final target, the table shows "Reach the target" in the Next month column instead of repeating it (decided Dec 14, 2026).
8. **Chat-count metrics in plain words.** For metrics counted in chats, the target is "1 chat or fewer": once is an accident, twice is a habit. It replaces the earlier label "Not a habit" (decided Dec 14, 2026).

Power features used moves in whole features: 6 of 12 now, target 8, so next month is 7 (58%).

**Status in the next run**

| Status | When |
| --- | --- |
| Target met | The number reached the target set last month |
| Improved | Better by more than 5 points (0.2 for the averages), but the target was not reached |
| No change yet | Within 5 points (0.2 for the averages) of last month |
| Slipped | Worse by more than that |

The halfway rule, the 10-point limit and the status limits are proposed. Discovery checks that people find the steps realistic.

### 4.2 The metrics and their targets

Targets are the same for everyone, except Turns per task. **Current** and **next month** are personal, so the last two columns show one made-up user, Ravi, as an example.

| # | Metric | What the number means | Target | Example: current | Example: next month |
| --- | --- | --- | --- | --- | --- |
| 1 | Clear first prompts | First prompts that are clear | 70% or more | 52% | 61% or more |
| 2 | Corrections per task | Average corrections in a task | Under 1.5 | 2.3 | 1.9 or less |
| 3 | Long loops | Tasks with 3 or more corrections | Under 10% | 32% | 21% or less |
| 4 | Early stops | Redirects made by stopping Claude early | 50% or more | 36% | 43% or more |
| 5 | Cost of corrections | Usage spent on corrections | Under 10% | 21% | 15% or less |
| 6 | Turns per task | Average turns in a task | 20% below your first report | 5.1 | 4.8 or less |
| 7 | Pasted bulk | Messages with a very large paste | 0% | 3% | 0% |
| 8 | Overlong sessions | Sessions that hit automatic compaction | Under 10% | 22% | 16% or less |
| 9 | Cold restarts | Sessions resumed after the cache expired | 0% | 13% | 6% or less |
| 10 | Cache breaks | Sessions where a model switch reset the cache | 0% | 9% | 0% |
| 11 | Cache efficiency | Input read from the cache | 90% or more | 95% | Keep it |
| 12 | Unused MCP servers | Connected servers never used | 0% | 25% | 0% |
| 13 | Plan before big changes | Big changes planned first | 50% or more | 31% | 41% or more |
| 14 | Checked changes | Edit tasks checked before they ended | 60% or more | 46% | 53% or more |
| 15 | Repeated instructions | Sessions where a known instruction was typed again | 0% | 13% | 6% or less |
| 16 | Repeated mistakes | Corrections for a mistake seen in 3 or more sessions | 0% | 4% | 0% |
| 17 | Pasted procedures | Tasks that ask for the same steps again | 0% | 0% | Keep it |
| 18 | CLAUDE.md coverage | Active projects with a CLAUDE.md | 100% | 75% | 100% |
| 19 | CLAUDE.md health | CLAUDE.md files that are too long or repeat lines | 0% | 33% | 0% |
| 20 | Power features used | Power features used, out of those that apply | 67% or more (8 of 12) | 50% | 58% or more |
| 21 | Subagent use | Sessions that used a subagent | Over 0% | 7% | Keep it |
| 22 | Model fit | Quick tasks on the top model | Under 10% | 34% | 22% or less |
| 23 | Risky allow rules | Allow rules that are too wide | 0% | 0% | Keep it |
| 24 | Secret files touched | Sessions that opened a secret file | 0% | 0% | Keep it |
| 25 | Skip-permissions mode | Sessions with permission checks off | 0% | 0% | Keep it |
| 26 | Potential savings | Time that could still be saved | Under 5% | 14% | Under 5% |

- **In percent:** all except Corrections per task and Turns per task, which are averages.
- **By group (changed Dec 14, 2026):** the report shows four groups.
  - **Prompt, how you ask and steer:** Clear prompts, Corrections, Long loops, Early stops, Messages per chat, Big work without a plan, Mistakes you had to find.
  - **Context, what Claude carries in the chat:** Overlong sessions, Cold restarts, Cache breaks, Cache efficiency, Unused MCP servers, Long pasted text, Subagent use, CLAUDE.md coverage, CLAUDE.md health, Repeated instructions.
  - **Setup, features and model:** Repeated steps, Power features used, Model fit.
  - **Safety:** Risky allow rules, Secret files touched, Skip-permissions mode.
- **New in v4, to confirm in discovery:** v3 had no target for Cost of corrections, Turns per task, Cache efficiency and Potential savings. The targets here are proposals. The other targets come from v3. Those v3 gave as counts of 0 are now 0%.

### 4.3 How each metric is counted

**Source:** **E** Exact, counted from logs or config. **H** Heuristic in code, checked against a labelled sample. **J** Judged by Claude against a versioned rubric.

**Saving types:** **Time** (minutes), **Usage** (share of the month's usage), **Setup** (no number, fixed impact), **Safety** (always at the top), **Linked** (evidence for another card, no saving of its own) and **Headline** (not a finding).

| # | Metric | Source | Personas | Saving | How the saving is counted, or the rule that needs care |
| --- | --- | --- | --- | --- | --- |
| 1 | Clear first prompts | J | All | Time | Correction turns in tasks that started unclear |
| 2 | Corrections per task | H | All | Time | Correction turns no other card claims (§6) |
| 3 | Long loops | H | All | Linked | Evidence for Corrections per task |
| 4 | Early stops | E + H | All | Linked | Redirects made by interrupting ÷ all redirects; evidence for Corrections per task |
| 5 | Cost of corrections | H | All | Linked | Usage of correction turns ÷ the month's usage; evidence for Corrections per task |
| 6 | Turns per task | H | All | Headline | Trend only, never ranked. The first report sets the baseline |
| 7 | Pasted bulk | E | All | Usage | The pasted tokens, on the request that carried them |
| 8 | Overlong sessions | E | All | Usage | Automatic compactions only. Input above the person's median request, from the first compaction on |
| 9 | Cold restarts | E | All | Usage | Tokens written to cache again after the break (§5) |
| 10 | Cache breaks | E | All | Usage | Tokens written to cache again after the model switch. A switch Claude Code makes by itself doesn't count |
| 11 | Cache efficiency | E | All | Linked | Evidence for Cold restarts and Cache breaks. The first logs checked were at 99% |
| 12 | Unused MCP servers | E | All | Setup | Servers the person set up in `~/.claude.json` or a project's `.mcp.json` and left on. Account connectors, plugins and the desktop app's own servers are not covered |
| 13 | Plan before big changes | H | All | Time | Correction turns in big changes made without a plan |
| 14 | Checked changes | H | P1, P2 | Time | Correction turns that follow an unchecked edit |
| 15 | Repeated instructions | H + J | All | Time | Turns spent repeating an instruction given in 3 or more sessions |
| 16 | Repeated mistakes | J | All | Time | Correction turns for the same mistake in 3 or more sessions |
| 17 | Pasted procedures | H | All | Time | Turns that ask for the same steps, from the third time on |
| 18 | CLAUDE.md coverage | E | All | Setup | Active projects: at least one session in the period |
| 19 | CLAUDE.md health | E | All | Setup | Over 200 lines, or with the same rule twice. Headings, tables, code and very short lines may repeat |
| 20 | Power features used | E | All | Setup | The 12 features below |
| 21 | Subagent use | E | All | Linked | Evidence for Power features used. Using one once is enough |
| 22 | Model fit | E + J | All | Usage | Quick tasks on the top model, repriced at the everyday model |
| 23 | Risky allow rules | E | All | Safety | Rules that let Claude run any shell command: `Bash`, `Bash(*)`, or a wildcard right after a program that runs anything, such as `Bash(sudo *)` or `Bash(python3 *)`. `Bash(npm run *)` doesn't count. Read from the person's own settings and the projects they worked in |
| 24 | Secret files touched | E | All | Safety | Includes shell commands that open or change the contents. Listing, searching and app signing don't count (§5) |
| 25 | Skip-permissions mode | E | All | Safety | Only the mode that turns all checks off (`bypassPermissions`). Auto mode and accept-edits mode don't count |
| 26 | Potential savings | Derived | All | Headline | Active minutes that could still be saved ÷ the month's active minutes. The usage saving is shown beside it. Never ranked |

**The 12 power features:** plan mode, CLAUDE.md, skills, hooks, subagents, `/rewind`, worktrees, resume, MCP, allow rules, `/compact` and headless runs. Discovery confirms that each one leaves a trace in the logs or config. One that doesn't is left out of both the count and the total. The target stays at two thirds of the features that apply to the person. **First version:** `/rewind` and resume leave no reliable trace, so 10 features count, or 9 for a person who doesn't use git.

**Task-based cards are never Exact.** Task starts depend partly on Claude, so any card counted per task is H or J, even when the count itself is simple.

### 4.4 Feature guide: the best Claude feature for each metric

The guide is the same for everyone and ships with the skill. It was built from the Claude Code docs on Dec 13, 2026, starting from their [list of triggers](https://code.claude.com/docs/en/features-overview#build-your-setup-over-time), and is refreshed each quarter. Claude picks the entry that fits the person's work, then explains it with their own example.

| # | Metric | Best feature | How to use it | Related features | Docs |
| --- | --- | --- | --- | --- | --- |
| 1 | Clear first prompts | A specific prompt | Say what you want, the context and what a good result looks like. Use `@` to include a file | Plan mode, CLAUDE.md | [best-practices](https://code.claude.com/docs/en/best-practices#write-a-specific-prompt) |
| 2 | Corrections per task | `/clear` and one better prompt | After two failed corrections, start fresh with what you learned in the first message | `/rewind`, plan mode | [best-practices](https://code.claude.com/docs/en/best-practices#steer-the-session) |
| 3 | Long loops | `/clear` or `/rewind` | Go back to before it went wrong, or start fresh, instead of a third correction | Plan mode | [best-practices](https://code.claude.com/docs/en/best-practices#steer-the-session) |
| 4 | Early stops | `Esc` | Stop Claude as soon as it drifts, then redirect | `/rewind` | [best-practices](https://code.claude.com/docs/en/best-practices#steer-the-session) |
| 5 | Cost of corrections | `/rewind` | Return to an earlier prompt, so failed attempts are not re-read | `/clear` | [checkpointing](https://code.claude.com/docs/en/checkpointing) |
| 6 | Turns per task | None | Headline only | None | — |
| 7 | Pasted bulk | `@file` | Point to the file and say what to look for | Subagents | [best-practices](https://code.claude.com/docs/en/best-practices#write-a-specific-prompt) |
| 8 | Overlong sessions | `/clear` | Start fresh for each new task; `/resume` brings the old one back | `/compact`, `/btw` | [best-practices](https://code.claude.com/docs/en/best-practices#steer-the-session) |
| 9 | Cold restarts | `/compact` before a break | Compact at a natural stop, while the cache is still warm | `/clear`, `/resume` | [prompt-caching](https://code.claude.com/docs/en/prompt-caching#cache-lifetime) |
| 10 | Cache breaks | Choose the model at the start | Set model and effort before the first prompt, not mid-task | `/effort` | [prompt-caching](https://code.claude.com/docs/en/prompt-caching#switching-models) |
| 11 | Cache efficiency | Fewer mid-task changes | Keep one model and effort level; compact between tasks | `/usage` | [prompt-caching](https://code.claude.com/docs/en/prompt-caching) |
| 12 | Unused MCP servers | `/mcp` | Turn off servers you don't use | `/context` | [mcp](https://code.claude.com/docs/en/mcp#disable-a-server-without-removing-it) |
| 13 | Plan before big changes | Plan mode | Start with `/plan`, agree the approach, then let Claude edit | Subagents | [permission-modes](https://code.claude.com/docs/en/permission-modes#analyze-before-you-edit-with-plan-mode) |
| 14 | Checked changes | A check Claude can run | Ask for the test, build or comparison that proves the change | Stop hook, CLAUDE.md | [best-practices](https://code.claude.com/docs/en/best-practices#give-claude-a-check-to-run) |
| 15 | Repeated instructions | CLAUDE.md, or an output style | Put project rules in CLAUDE.md. For length, tone or format, such as "make it short", set an output style | Hooks | [features-overview](https://code.claude.com/docs/en/features-overview#build-your-setup-over-time) |
| 16 | Repeated mistakes | CLAUDE.md | Write the correction once as a rule | Hooks, when it must never happen | [features-overview](https://code.claude.com/docs/en/features-overview#build-your-setup-over-time) |
| 17 | Pasted procedures | Skill | Save the steps once and run them with one command | Hooks, scheduled tasks | [skills](https://code.claude.com/docs/en/skills#create-your-first-skill) |
| 18 | CLAUDE.md coverage | `/init` | Create a CLAUDE.md for the project, then trim it | Auto memory | [memory](https://code.claude.com/docs/en/memory) |
| 19 | CLAUDE.md health | A shorter CLAUDE.md | Keep it under 200 lines; move procedures into skills | Path-scoped rules, `/doctor` | [best-practices](https://code.claude.com/docs/en/best-practices#keep-claude-md-short) |
| 20 | Power features used | The feature that fits work already done | Try one, chosen from the person's own tasks | `/powerup` | [features-overview](https://code.claude.com/docs/en/features-overview#match-features-to-your-goal) |
| 21 | Subagent use | Subagents | Ask Claude to use a subagent for wide searches and side tasks | Worktrees | [sub-agents](https://code.claude.com/docs/en/sub-agents) |
| 22 | Model fit | `/model` | Use the everyday model for routine work | `/effort` | [costs](https://code.claude.com/docs/en/costs#choose-the-right-model) |
| 23 | Risky allow rules | Permission rules | Replace wildcards with the exact commands used | Auto mode, sandboxing | [permissions](https://code.claude.com/docs/en/permissions) |
| 24 | Secret files touched | A deny rule | Add a `Read` deny rule for the file | Sandboxing | [permissions](https://code.claude.com/docs/en/permissions) |
| 25 | Skip-permissions mode | Auto mode or allow rules | Keep checks on and pre-approve safe commands | Sandboxing | [permission-modes](https://code.claude.com/docs/en/permission-modes) |
| 26 | Potential savings | None | Headline only | None | — |

---

## 5. Definitions

These rules make metrics exact and testable. The discovery spike validates them; any change bumps the metric version.

| Term | Definition | Detection |
| --- | --- | --- |
| Session | One Claude Code conversation. A copied or resumed session is not counted twice | One log file, with records already seen in another file skipped by record ID and request ID |
| Project | The folder that holds the work, not each subfolder | Git root; otherwise the top working folder used in the session |
| Kind of work | Code change, email or document, analysis or research, setup or operations, or other | Judged by Claude for each task |
| Clear first prompt | The first prompt of a task that has all three parts for its kind of work (§2.5) | Judged against the rubric |
| Task | A run of user turns in one session working toward one goal | Starts at session start, after `/clear`, or where Claude detects a change of goal (logged with reason, and saved so reruns reuse it, §2.1). Subagent (sidechain) turns belong to their parent task |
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
| Secret file touched | Claude opened or changed the contents of a key, password or `.env` file | Listing, searching for, copying or loading the file, or signing an app with a key, does not count. Neither does a call that failed or was refused, a template such as `.env.example`, or a public certificate. A file opened inside a script can't be seen |

## 6. How savings are estimated

1. **Two units.** Time is in minutes of active time; usage is a share of the month's usage (§5). They are never added together on screen. Only the ranking combines them (§3.2).
2. **Cost per occurrence** comes from the person's own logs: active minutes per extra turn, and usage per request.
3. **Gap** is the difference between the person's number and the final target (§4.2). No saving is shown when the person meets the target, or when the metric is Linked or Headline.
4. **One cause per occurrence.** Each turn or token is counted on one card only. A correction turn goes to the first of these that fits: Repeated instructions or Repeated mistakes, Plan before big changes, Clear first prompts, Checked changes, then Corrections per task. Linked cards show the same turns but add no saving. Tokens written to cache again go to Cache breaks if the model changed, otherwise to Cold restarts.
5. **Achievability factor:** realistic saving = gap × cost per occurrence × achievability (default 50%). The range shown runs from 25% to 75%.
6. Every saving is labelled an estimate, and the ⓘ text gives the method.

## 7. Sharing and privacy

Sharing is the person's choice, every time. Nothing is sent automatically, and nobody is told whether someone shared or not.

- `/usage-coach share` makes a **summary file** on the person's computer. They see all of it first, then send it themselves, however they like. The skill never sends it.
- **In the summary:** the month, the metric numbers the person leaves ticked, the features used, and how many suggestions were acted on.
- **Never in the summary:** prompts, replies, code, file or project names, evidence, area levels, monthly targets, or any judgement of the person. Their name is added only if they type it.
- **The full report** contains their own prompts. If they want to share that file instead, it is theirs to send; the report says this at the top.
- Shared summaries are for support and training, never for performance review or ranking. An automatic team trend stays in phase 2 and needs notice to employees, their choice, and HR and legal approval.

**Privacy in short:** the report, snapshots and fix log stay on the person's computer. Claude reads some prompts to judge them, through the same Claude account the person already uses. The full privacy requirements are NFR1 to NFR4 (§10).

---

## 8. Use cases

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
| UC17 | Know what to aim for | P1, P2, P3 | Opens any metric | Their number now, next month's target and the final target |

## 9. Functional requirements

| ID | Requirement | Step | Use cases | Priority |
| --- | --- | --- | --- | --- |
| FR1 | Read session logs from the person's machine, tolerating unknown record types and missing or renamed fields; count and report what could not be read | Collect | UC1, UC6 | Must |
| FR2 | Read CLAUDE.md, CLAUDE.local.md and MEMORY.md files, user and project settings, installed skills, hooks, plugins and MCP config | Collect | UC1, UC9 | Must |
| FR3 | Compute every Exact and Heuristic metric in code, so numbers are repeatable on the same logs; count tokens once per request and include file changes made by shell commands (§5) | Collect | UC1, UC7 | Must |
| FR4 | Keep, for each card, the log instances behind it (date, project, redacted prompt snippet, what happened, turns) | Collect | UC3 | Must |
| FR5 | Segment tasks and name the kind of work for each, coding or not, per §5 | Reason | UC1 | Must |
| FR6 | Judge prompt style and AI-usage dimensions against a versioned rubric, quoting the person's own prompts | Reason | UC1, UC3 | Must |
| FR7 | Group repeated instructions and corrections across sessions, and pick the right fix type for each | Reason | UC4 | Must |
| FR8 | Estimate each card's saving per §6: deduplicated, with an achievability factor, shown as a range and labelled an estimate | Reason | UC1 | Must |
| FR9 | Show an insight only with evidence. A rate from fewer than 5 instances shows "not enough data yet" and is not ranked; a finding drawn from fewer than 5 sessions is low confidence. Safety, setup and repeated-problem cards show from their first finding | Reason | UC1, UC3 | Must |
| FR10 | Produce a self-contained HTML report (no external scripts, fonts or calls) and open it in the default browser | Report | UC1 | Must |
| FR11 | Open on the summary page (§3.1), then the 7 metric groups, Fix for good, Progress and About pages | Report | UC1, UC8 | Must |
| FR12 | Give every card an ⓘ icon (meaning, counting rule, source type, confidence) and a drill-down (§3.5) | Report | UC2, UC3 | Must |
| FR13 | Match each insight to an entry in the bundled feature guide (§4.4): feature, when it fits, how to use it, related features, docs link, date last checked | Report | UC3, UC13 | Must |
| FR14 | Offer each fix in the chat with its exact diff, target file and scope; default to personal scope, warn that project files are shared through git; write only after a yes | Fix | UC4 | Must |
| FR15 | Recheck applied fixes in the next run and mark them New, Watching, Fixed, Came back or Undone | Fix | UC4 | Must |
| FR16 | Save a numbers-only snapshot each month, including next month's targets, metric and rubric versions, and product health counts | Snapshot | UC7 | Must |
| FR17 | Combine snapshots into a quarter and compare with the last quarter, only across matching metric versions | Snapshot | UC8 | Must |
| FR18 | Run the full report on sample data | All | UC12 | Should |
| FR19 | Rank every finding by priority (§3.2), mark at most 3 as priority actions, and list all other findings below them in order | Prioritise | UC1 | Must |
| FR20 | Show progress on last month's priority actions before this month's top 3, from the previous snapshot: before, after, the target that was set and a status (§4.1) | Report | UC1, UC8 | Must |
| FR21 | Offer an optional monthly reminder to run the skill; set it up only after a yes | Snapshot | UC7 | Could |
| FR22 | Tag each card with the personas it applies to; hide cards that don't apply rather than show them as failures | Report | UC1 | Must |
| FR23 | Produce a starter report (setup health and features worth trying) when there are fewer than 10 sessions | Report | UC9 | Must |
| FR24 | Redact secrets (keys, tokens, passwords, connection strings) from every snippet in the report and chat; support project and date exclusions | Collect | UC10 | Must |
| FR25 | Before any write, back up the file; keep a local fix log; never write an allow rule broader than the exact commands seen; show hooks in full and run them once in dry-run | Fix | UC4, UC5 | Must |
| FR26 | Let the person flag a card as wrong; hide it for that period and count the flag | Report | UC11 | Should |
| FR27 | Show the run's own token cost and data coverage on the About page | Report | UC1 | Must |
| FR28 | Show a level for each area on the summary page, set by code from the card's number per §3.3, with the number, next month's target, the final target, what reaches the next level and a link to the card; never show an overall level | Report | UC14 | Must |
| FR29 | On the first run, show the notice in §2.3 and read nothing until the person says yes | Collect | UC1, UC10 | Must |
| FR30 | Save Claude's task and label decisions locally, without message text, and reuse them on the same logs and rubric version | Reason | UC1, UC7 | Must |
| FR31 | Show each finding as what the person did, the best feature, how to use it, related features and a docs link; suggest only features in the guide, and not one already used for that work | Reason | UC3, UC15 | Must |
| FR32 | Check the first prompt of each task, coding or not, against the three parts for its kind of work, in any language or mix of languages | Reason | UC3, UC15 | Must |
| FR33 | Skip records copied from another session, so copied and resumed sessions are counted once | Collect | UC1 | Must |
| FR34 | On `/usage-coach share`, make a numbers-only file with only the fields listed in §7; show all of it first; never send it | Share | UC16 | Must |
| FR35 | Run `/insights` internally from the one `/usage-coach` command and join its results with the logs by session ID, following §2.4 | Collect | UC1, UC15 | Must |
| FR36 | Finish from the logs alone when `/insights` can't run or its data can't be read, and say so on the About page | Collect | UC1 | Must |
| FR37 | Show each wrong usage as what happened, what it cost, the best feature and how to stop it, and its count against last month | Report | UC3, UC15 | Must |
| FR38 | Let the person filter the report by project, kind of work and period, and open any number to see the sessions behind it | Report | UC3 | Must |
| FR39 | For each of the 26 metrics, show the current number, next month's target and the final target side by side, in percent except for the two averages (§4.2) | Report | UC17 | Must |
| FR40 | Work out next month's target in code with the rule in §4.1, save it in the snapshot, and compare the next run against it | Prioritise | UC7, UC17 | Must |

## 10. Non-functional requirements

| ID | Area | Requirement |
| --- | --- | --- |
| NFR1 | Privacy | Runs on the person's machine. Sampled prompts are processed only by the Claude model the person already uses for Claude Code, under the same account and terms. The skill sends nothing to any other service and stores no data off the machine. Only the person can share a summary (§7) |
| NFR2 | Privacy | Report, snapshots and fix log are stored in the user's Claude config folder, readable only by the user; snippets are redacted (FR24) |
| NFR3 | Consent | Changes nothing (CLAUDE.md, settings, skills, hooks, reminders) without an explicit yes; every change can be undone |
| NFR4 | Trust | Self-coaching only: no overall score, ranking or performance review; levels are per area and private (§3.3) |
| NFR5 | Accuracy | Every number is computed by code and traceable to the log instances behind it |
| NFR6 | Accuracy | Heuristic (H) and judged (J) cards reach at least 80% precision on a labelled set of at least 200 instances before they show at normal confidence; otherwise they are labelled "experimental" |
| NFR7 | Consistency | Metric definitions and the rubric are versioned; the same logs give the same numbers on every run, because saved decisions are reused (FR30); judged afresh, judged cards stay within ±5 percentage points |
| NFR8 | Robustness | Copes with log format changes and unknown record types, and reports what it could not read |
| NFR9 | Cost | A run over 30 days of logs uses under 200,000 tokens by default (proposed; to be set in discovery), on the everyday model. The `/insights` run is counted and shown separately |
| NFR10 | Performance | Finishes in under 2 minutes for 30 days of logs, excluding the Reason step's model time, and under 5 minutes end to end. A new `/insights` run may add up to 5 minutes; progress is shown |
| NFR11 | Accessibility | Report meets WCAG 2.1 AA; works at laptop and narrow window widths |
| NFR12 | Platforms | macOS, Linux and Windows (including WSL) paths |
| NFR13 | Currency | The feature guide is refreshed every quarter and shows the date last checked |
| NFR14 | Code quality | Typed, tested and linted before each release; parser tested against log samples from at least 3 Claude Code versions |
| NFR15 | One version for all | No rule, pattern or setting is tuned for one person, team or computer. Facts are counted in code; meaning is judged by Claude |

## 11. Data sources and coverage

| Source | Location | What it gives | Constraint |
| --- | --- | --- | --- |
| Session logs | `~/.claude/projects/<project>/<session>.jsonl` | Prompts, replies, tool calls, model, effort, tokens (including cache reads and writes), timestamps, interrupts, compaction, permission mode and decisions, subagent markers, working folder, git branch, entry point, version | Internal format that changes between versions; kept 30 days by default (`cleanupPeriodDays`) |
| Project memory | CLAUDE.md, CLAUDE.local.md and MEMORY.md per project; `~/.claude/CLAUDE.md` | Whether rules exist, their size and content | None |
| `/insights` data | `~/.claude/usage-data/` (`facets` and `session-meta`, one file per session) | Goal, kind of work, outcome and friction for each session | Not documented, so it can change without notice; optional (§2.4) |
| Settings | `~/.claude/settings.json` and project settings | Permissions, hooks, retention | Read only unless the person says yes |
| Extensions | Skills, plugins, MCP config (`~/.claude.json` and `.mcp.json` per project) | Installed against used | None |
| Claude Code docs | code.claude.com/docs pages, summarised in the bundled feature guide | Guidance and link on each card | Docs change; checked every quarter |

**Not covered in phase 1:** Claude Code sessions run on other machines or in the cloud (claude.ai/code), claude.ai chats, and git history (needed for R3 cards). The About page says so.

To keep more than 30 days of raw logs, the person may raise `cleanupPeriodDays`, only after a yes. Monthly snapshots work without it.

---

## 12. Success measures

### 12.1 For the people who use it

Success means each person needs fewer turns, less time and fewer tokens for comparable work, quarter on quarter.

| Goal | Measure | Target (proposed) |
| --- | --- | --- |
| Fewer correction loops | Corrections per task, same task kind | Down 30% after two quarters |
| Better first prompts | Clear first prompts (§5) | 70% |
| More checked work | Edit tasks checked by a test, lint, type check or build | 60% |
| Problems fixed for good | Applied fixes whose problem does not recur for 2 months | 70% |
| Fewer wasted tokens | Tokens per task, same task kind | Down 20% after two quarters |

Baselines come from each person's first run and the discovery spike.

### 12.2 For the product

| Measure | Definition | Target (proposed) |
| --- | --- | --- |
| Activation | Pilot users who complete a first report | 90% |
| Monthly return | Opted-in users who run it each month | 70% |
| Fix acceptance | Offered fixes accepted | 40% |
| Priority follow-through | Top 3 priority actions that are Target met or Improved in the next run | 50% |
| Usefulness | Average rating of the summary page (1–5, asked once per run in the chat) | 4.0 |
| Trust | Cards flagged "this is wrong" by the person | Under 5% of cards viewed |
| Run cost | Tokens the run itself used | Within the NFR9 budget |

All are counted locally and stored in the person's own snapshot. In the pilot, volunteers report them through a short survey, not by upload.

### 12.3 How impact is attributed

- **Like-for-like comparison:** trends compare the same task kind, so a change in the mix of work does not look like progress.
- **Comparison group:** pilot volunteers start in two waves a month apart; the second wave's logs from before their first report act as a comparison for the first wave.
- **Same definitions:** trends are only drawn across snapshots with the same metric version (FR16).

### 12.4 What we still have to prove

| ID | Hypothesis | How we test it | Pass threshold |
| --- | --- | --- | --- |
| H1 | Avoidable turns are a material share of Claude Code effort | Discovery baseline on 5–10 users | Avoidable correction turns ≥ 15% of all user turns |
| H2 | The causes repeat within each person | Clustering of corrections and repeated instructions | ≥ 60% of volunteers have at least one problem repeated in 3+ sessions |
| H3 | Personal evidence changes behaviour more than generic guidance | Pilot: report group compared with a group that starts later | Corrections per task fall faster in the report group over 2 months |
| H4 | People will apply fixes to their setup when offered safely | Pilot fix acceptance | ≥ 40% of offered fixes accepted |
| H5 | The coach adds enough on top of `/insights` | Discovery: volunteers get their `/insights` report and a hand-made coach report that joins it with the logs, and say which they would act on | ≥ 60% choose the coach report |

If H1 or H2 fails, the product narrows to the parts that pass (for example setup health and safety only) before further build. If H5 fails, recommend `/insights` on its own and build only the monthly recheck, fixes and shared summary.

### 12.5 Size of the problem

Today the problem is a well-founded assumption, not a measured fact. Discovery (§13.2) replaces these assumptions with a measured baseline from 5–10 volunteers, analysed locally on their own machines.

| Input | Assumption | Source to confirm |
| --- | --- | --- |
| Active Claude Code users | 100 | Licence data |
| Tasks per user per week | 25 | Discovery baseline |
| Avoidable correction turns per task | 1.1 (2.6 today against a goal of 1.5) | Discovery baseline |
| Minutes per correction turn (reading, typing, waiting) | 2 | Discovery baseline |
| Working weeks per year | 46 | HR calendar |

100 × 25 × 1.1 × 2 min × 46 ≈ **4,200 hours a year** from correction loops alone, before tokens, rework and approval waits. If discovery shows less than a quarter of this, revisit the investment (see H1).

---

## 13. Scope, plan and roles

### 13.1 Scope and releases

| Release | In scope | Exit criteria |
| --- | --- | --- |
| Discovery spike | Task segmentation first, then log feasibility, heuristic validation, baseline and the `/insights` comparison on 5–10 volunteers | H1, H2 and H5 tested; segmentation agreed; R1 cards confirmed feasible |
| R1 (pilot) | Summary page with levels by area, all findings ranked and the top 3 marked, the two coaches and feature guide, fix for good, 26 metrics with current number, next month's target and final target, snapshots, optional shared summary, sample mode, starter report | Acceptance criteria §14 pass; pilot health measures read after 2 months |
| R2 | 23 more metrics (§16), quarter view polish | R2 cards meet the precision target |
| R3 | 5 more metrics that need git history or several months of data (§16) | Feasibility confirmed |
| Later: skill tools | In-chat prompt rewriting | — |
| Later: claude.ai | Prompting-style coaching from a claude.ai data export | Export format and admin permission confirmed |
| Phase 2: org view | Person chooses to share numbers-only snapshots; team and org trends, groups of 5 or more only; for support and training, never monitoring or ranking | Privacy sign-off; pilot trust measures met |

**Out of scope for phase 1**

- Any server, upload or central collection of data, including hidden or automatic sharing
- A live prompt checker
- Overall scores, rankings or performance review of anyone
- Changing any file or setting without the person's yes
- Combining logs from several machines (each machine has its own snapshots)

### 13.2 Delivery plan

**Ready to start discovery when:**

- [ ] A skill maintainer is named (§13.3)
- [ ] 5–10 volunteers have opted in, each with at least 10 sessions in the last 30 days

| Stage | Duration (proposed) | Work | Exit criteria |
| --- | --- | --- | --- |
| Discovery spike | 2 weeks | Task segmentation first, as most cards depend on it; parser on 5–10 volunteers' logs (run locally by each volunteer), including non-coding work and mixed languages; confirm a first `/insights` run with many sessions and on desktop-only computers, and compare the coach report with it (H5); label 200+ instances for the R1 heuristic and judged cards; baseline; test H1 and H2; ask volunteers whether the suggested features are useful; confirm the level thresholds (§3.3), the metric targets (§4.2), the halfway rule (§4.1) and the traceable power features (§4.3), and how many shell-command file changes are missed (§5) | §13.1 discovery exit criteria |
| Build R1 | 4–6 weeks | Collect, Reason, Prioritise, Report, Fix, Snapshot; sample mode; starter report | §14 passes on 3 volunteers |
| Pilot wave 1 | 2 monthly cycles | 10–15 individual volunteers who opt in, from any team | Health measures read; trust under 5% flags |
| Pilot wave 2 | Starts 1 month after wave 1 | 10–15 more volunteers; comparison group for H3 | H3 and H4 tested |
| R2 | 4 weeks | R2 cards that met NFR6 | Precision met |
| Open release to individuals | — | Plugin distribution, short guide, support channel | Pilot health measures met |

### 13.3 Roles

Phase 1 is for individuals, so it needs only two roles. Organisation roles (pilot lead, InfoSec sign-off for shared snapshots, team sponsors) are decided in phase 2.

| Activity | Product owner (@Hari) | Skill maintainer | Volunteers |
| --- | --- | --- | --- |
| Requirements and priorities | Responsible | Consulted | Informed |
| Build and release | Accountable | Responsible | Informed |
| Heuristic labelling and validation | Accountable | Responsible | Label their own instances, locally |
| Feature guide refresh each quarter | Accountable | Responsible | — |
| Pilot survey | Responsible | Consulted | Answer the survey |

## 14. Acceptance criteria

Release 1 is done when all of these pass on real logs from at least 3 volunteers.

- [ ] `/usage-coach` opens the summary page in the default browser, with levels by area, progress (from the second run), the top 3 priority actions, every other finding in priority order, the fix queue and month in numbers
- [ ] Every area level matches the §3.3 thresholds, including values exactly on a threshold; thin evidence shows "not enough data yet"; no overall level appears anywhere
- [ ] All 26 R1 cards show real values, or "not enough data yet" where evidence is thin
- [ ] Every metric shows the current number, next month's target and the final target, and next month's target follows §4.1, including small gaps, met targets and thin evidence
- [ ] The next run compares each result with the target set last month, read from the snapshot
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
- [ ] The shared summary holds only the fields in §7, is shown in full first, and is never sent by the skill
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

## 15. Risks and decisions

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
| Monthly targets feel like pressure | People game the numbers or stop running it | Private, never shared, no penalty for missing one; halfway steps, not the full jump |

**Open decisions**

- [ ] Skill name (working name: Claude Usage Coach, command `/usage-coach`)
- [ ] Goals: fixed suggested defaults, or editable by each person
- [ ] Level thresholds (§3.3): proposed, to be confirmed in discovery
- [ ] Run token budget (NFR9) after discovery
- [ ] Repeated instructions: suggest a rule after 3 sessions, as now, or after 2, as the docs advise
- [ ] Skill maintainer (who builds the skill and refreshes the feature guide): needed before discovery starts
- [ ] The four new targets and the halfway rule (§4.1, §4.2): proposed, to be confirmed in discovery

**Decided (Dec 13, 2026)**

- [x] Every metric shows current, next month's target and final target, in percent (§4)
- [x] R1 / R2 / R3 split (§4.2, §16) accepted; all 26 first-release metrics kept after review
- [x] Every finding is shown in priority order; the top 3 are marked as priority actions (no monthly limit)
- [x] Fixes default to personal scope; project scope only when the person chooses it
- [x] Savings use a 50% achievability factor, shown as a 25–75% range
- [x] The summary page shows Basic, Practicing or Advanced for each area, with no overall level (§3.3)
- [x] Pasted bulk starts at 200 lines or 10,000 characters; only test, lint, type check and build commands count as a check (§5)
- [x] Every R1 card has a target and a saving type; time and usage are ranked together, with usage at half weight (§3.2, §4.2)
- [x] Two coaches (features; prompts and loops) use all 26 cards, for any kind of work, with the same rules for everyone (§2.5)
- [x] The person runs one command, `/usage-coach`, which runs `/insights` internally and joins it with the logs (§2.4)
- [x] Sharing is optional and done by the person; nothing reaches the organisation without them knowing (§7)
- [x] Phase 1 targets individuals only; organisation owners, pilot teams and sharing sign-off move to phase 2

## 16. Later metrics

28 more metrics, not in the first release. Each gets a target and a counting rule before it is built. **G** means it needs git history or several months of data.

| Metric | What it measures | Source | Release | Personas |
| --- | --- | --- | --- | --- |
| Goal stated | Says the outcome and why, not just the action | J | R2 | All |
| Constraints given | States the rules Claude must keep | J | R2 | All |
| Definition of done | Says when the task is finished | J | R2 | All |
| Examples shown | Points to a pattern to follow | H | R2 | All |
| Bundled asks | Unrelated requests in one message | J | R2 | All |
| Feedback quality | Corrections that say why and what is expected | J | R2 | All |
| Guess-backs | Times Claude had to ask what was meant | J | R2 | All |
| Re-explaining context | The same background typed in many sessions | H | R2 | All |
| Searches in main chat | Wide searches run in the main conversation, not a subagent | H | R2 | P1, P2 |
| Blind accepts | Big changes accepted without review | G | R3 | P1, P2 |
| Undone edits | Claude's changes later reverted | G | R3 | P1, P2 |
| Rework | The same feature redone within 7 days | G | R3 | P1, P2 |
| Task size | Very large asks in one go (files changed per task) | H | R2 | All |
| Explore first | Files read before they were edited | E | R2 | P1, P2 |
| Thinking effort | Effort level matched to task difficulty | E + J | R2 | All |
| Must-never-break rules | Always or never rules said repeatedly | J | R2 | All |
| Headless runs | Repeatable jobs run by hand | H | R2 | P1 |
| Cost per finished task | Tokens per likely-completed task, and its trend | H | R2 | All |
| Range of use | Kinds of work given to Claude | J | R2 | All |
| Options asked | Asking for alternatives and trade-offs | J | R2 | All |
| Learning | Asking why, and needing less help over time | G | R3 | All |
| Prompt style | Overall style, such as Commander or Architect | J | R2 | All |
| Time to result | Minutes from first prompt to a working result | G | R3 | All |
| Approval waits | Permission prompts for commands that are always approved | E | R2 | All |
| Parallel work | Tasks run side by side | E | R2 | P1 |
| Resume vs re-explain | Picking up earlier work with resume rather than retyping | E + H | R2 | All |
| Tasks completed | Likely-completed tasks (§5) | H | R2 | All |
| Tasks abandoned | Tasks dropped halfway (§5) | H | R2 | All |
