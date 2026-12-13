# Claude Usage Coach — Business Requirements Document v2

Dec 13, 2026 · @Hari

**Superseded.** The current requirements are in [requirements-v3.md](requirements-v3.md). This version is kept for history.

The Claude Usage Coach is a Claude Code skill that reads a person's own Claude Code logs and gives them a report showing how they use Claude, where they lose time and tokens, what to change, and which repeated problems can be fixed for good. Phase 1 covers the individual report.

## Purpose and problem statement

Employees use Claude Code every day but not efficiently, and they do not read the documentation that explains how to use it well. The skill closes that gap by bringing the right guidance to each person, based on what they actually did.

**The problem**

- The Claude Code docs explain how to prompt, plan, check work, manage context and use skills, hooks and subagents. Most people never read them.
- The same mistakes repeat: vague first prompts, long correction loops, unchecked changes, one session for many tasks, the most expensive model for quick tasks.
- These mistakes cost turns, time and tokens, and nobody can see them today.

**The answer**

One command reads the person's own Claude Code logs and opens a report in the browser, like Vibe Wrapped. The report shows, in plain words:

1. How they use Claude
2. Where they lose time and tokens
3. Exactly what to change, with an example from their own work
4. Which repeated problems can be fixed for good, with a CLAUDE.md rule, hook, skill or permission rule

## Business goals and success measures

Success means each person needs fewer turns, less time and fewer tokens for the same work, quarter on quarter, without reading the docs cover to cover.

| Goal | Measure | Target (proposed) |
| --- | --- | --- |
| Fewer correction loops | Corrections per task | Down 30% after two quarters |
| Better first prompts | First prompts that give the file, the problem and how to check | 70% |
| More checked work | Edits checked by a test, lint or build | 60% |
| Fewer wasted tokens | Estimated tokens saved from the report's suggestions | Tracked from the first run |
| Problems fixed for good | Repeated problems that stop after a fix | 70% of applied fixes |
| Use of the skill | People who run it every month | 70% of opted-in users |

Baselines come from each person's first run.

## Scope and phases

Phase 1 delivers the individual report from Claude Code logs. Everything else waits for later phases.

| Phase | In scope |
| --- | --- |
| Phase 1 (this BRD) | Individual report from the person's own Claude Code logs; fix for good; monthly snapshots and the quarter view; sample mode |
| Later: skill tools | Prompt rewriting in the chat: the person types a prompt and the skill rewrites it better |
| Later: claude.ai | Prompting-style coaching from a claude.ai data export |
| Phase 2: org view | Shared numbers-only snapshots, monthly progress by team, rolled up each quarter, used to plan support and training, never to monitor or rank |

**Out of scope for phase 1**

- Any server, upload or central collection of data
- A prompt checker inside the report
- Scores, rankings or performance review of anyone
- Changing any file or setting without the person's yes

## User personas

Phase 1 serves three kinds of individual Claude Code user. The org personas are listed for phase 2.

| Persona | Who they are | What they need from the report |
| --- | --- | --- |
| P1 Daily developer | Uses Claude Code most days | Where they lose turns and tokens, and the top fixes |
| P2 New adopter | Started in the last 3 months | Which features and habits they are missing, explained simply |
| P3 Non-developer | PM, QA, BA or designer using Claude Code | Plain-words coaching on prompting, context and checking work |
| P4 Tech lead (phase 2) | Leads 5 to 15 users | Team trends and shared skills worth creating |
| P5 AI enablement lead (phase 2) | Runs Claude training | Where training would help most |
| P6 Leadership (phase 2) | CTO, delivery head | Adoption and efficiency across teams |

## Use cases

Phase 1 has eight use cases.

| ID | Use case | Persona | Trigger | Outcome |
| --- | --- | --- | --- | --- |
| UC1 | Get my usage report | P1, P2, P3 | Runs `/usage-coach` | Report of the last 30 days opens in Chrome |
| UC2 | Understand a metric | P1, P2, P3 | Hovers the ⓘ icon on a card | What the metric measures and how it is counted |
| UC3 | See why and how to improve | P1, P2, P3 | Clicks a card | Their log instances, the cause, how to improve with their own example, a short docs summary and the link |
| UC4 | Fix a repeated problem for good | P1, P2 | Accepts a fix in the chat | The CLAUDE.md rule, hook, skill or permission rule is written after a yes, and rechecked next month |
| UC5 | Check one project | P1 | Runs `/usage-coach project <name>` | The same report for one project |
| UC6 | Keep monthly history | P1, P2, P3 | Each run | A numbers-only snapshot saved locally |
| UC7 | See my quarter | P1, P2, P3 | Runs `/usage-coach quarter` | This quarter against last, month by month |
| UC8 | Demo the report | Anyone | Runs `/usage-coach sample` | The full report on made-up data |

## How the skill runs

One command runs five steps: code collects exact numbers, Claude reasons over them, and the person gets a report plus fixes they can apply.

**Commands** (the skill name is a working name)

| Command | What it does |
| --- | --- |
| `/usage-coach` | Analyses the last 30 days and opens the report |
| `/usage-coach quarter` | Combines the monthly snapshots into a quarter, compared with the last quarter |
| `/usage-coach project <name>` | Analyses one project only |
| `/usage-coach sample` | Builds the report on made-up data |

**The five steps**

1. **Collect (code, no AI).** Read session logs, CLAUDE.md files, settings, skills, hooks and MCP config. Compute every metric. Pick a sample of prompts and log instances for each card.
2. **Reason (Claude).** Classify tasks, judge prompt style and how the person works with AI, group repeated corrections, and write each card's insight: the cause, the fix, their own prompt rewritten, and the estimated saving.
3. **Report.** Write a local HTML page and open it in Chrome.
4. **Fix for good.** In the chat, offer each fix found (CLAUDE.md rule, personal rule, hook, skill, allow rule, deny rule). Show the exact change. Apply it only on a yes.
5. **Snapshot.** Save a numbers-only monthly file, so a full quarter survives Claude Code's 30-day log cleanup.

## Functional requirements

Eighteen requirements, grouped by step.

| ID | Requirement | Step | Priority |
| --- | --- | --- | --- |
| FR1 | Read Claude Code session logs from the person's machine, tolerating missing or renamed fields | Collect | Must |
| FR2 | Read CLAUDE.md files, settings.json, installed skills, hooks and MCP config | Collect | Must |
| FR3 | Compute every metric in code, so numbers are exact and repeatable | Collect | Must |
| FR4 | Keep, for each card, the log instances behind it (date, project, prompt snippet, what happened) | Collect | Must |
| FR5 | Classify tasks by kind (bug fix, feature, docs, review, question, other) | Reason | Must |
| FR6 | Judge prompt style and AI-usage dimensions against a fixed rubric, quoting the person's own prompts | Reason | Must |
| FR7 | Group repeated instructions and corrections across sessions, and pick the right fix for each | Reason | Must |
| FR8 | Estimate each card's saving in tokens, turns or minutes, from the person's own costs, labelled as an estimate | Reason | Must |
| FR9 | Write an insight only when there is evidence; mark findings from too few sessions as low confidence | Reason | Must |
| FR10 | Produce a local HTML report and open it in Chrome | Report | Must |
| FR11 | Show all 12 sections of the metric catalogue, starting with outcomes and potential savings | Report | Must |
| FR12 | Give every card an ⓘ icon and a drill-down (see Report requirements) | Report | Must |
| FR13 | Match each insight to a rule in a bundled doc rules file: rule, plain summary, link, date last checked | Report | Must |
| FR14 | Offer each fix in the chat with the exact change and where it goes; write it only after a yes | Fix for good | Must |
| FR15 | Recheck applied fixes in the next run and mark them New, Watching or Fixed | Fix for good | Must |
| FR16 | Save a numbers-only snapshot each month | Snapshot | Must |
| FR17 | Combine snapshots into a quarter and compare with the last quarter | Snapshot | Must |
| FR18 | Run the full report on sample data | All | Should |

## Report requirements

The report is a light, professional page in the style of Google Analytics, built from metric cards that each explain themselves and open into the person's own evidence.

**Layout**

- Left menu with the 12 sections; date range (month or quarter) and project filter at the top; "compare to previous period" option
- Opens on Outcomes and potential savings, then sections 1 to 11
- Two extra pages: **Fix for good** (every repeated problem, its fix and its status) and **Progress** (month by month, and this quarter against last)
- Professional coaching tone: suggestions, never a score or a ranking

**Every metric card shows**

1. The metric name with an **ⓘ icon**: what it measures and how it is counted
2. The person's number against a goal, with its trend
3. A one-line insight
4. The estimated saving in tokens, turns or minutes

**Clicking a card opens a drill-down with**

1. **Your logs:** the actual instances, each with date, project, a prompt snippet, what happened and how many turns it took
2. **What caused it:** the pattern behind those instances, in one or two lines
3. **How to improve:** one action, with one of the person's own prompts rewritten
4. **From the docs:** a 2 to 3 line plain-words summary of the official guidance, and the link
5. **Fix for good:** the CLAUDE.md rule, hook, skill or permission rule to apply, where one exists

## Metric catalogue

The report has 54 metric cards in 12 sections. Goals are suggested defaults.

| Section | Card | ⓘ What it measures | Improvement example |
| --- | --- | --- | --- |
| 1 Prompt craft | Clear first prompts | First prompts giving the file, the problem and how to check (goal 70%) | "Fix 401 after refresh in @auth/session.ts; run npm test -- auth" |
| 1 Prompt craft | Goal stated | Says the outcome and why, not just the action | "Add a cache so the orders page loads under 1 s" |
| 1 Prompt craft | Constraints given | States the rules Claude must keep | "Don't change the public API" |
| 1 Prompt craft | Definition of done | Says when the task is finished | "Done when the 3 failing tests pass" |
| 1 Prompt craft | Examples shown | Points to a pattern to follow | "Format like @docs/sample.md" |
| 1 Prompt craft | Bundled asks | Unrelated requests in one message | One ask per message, or a numbered list |
| 2 Steering | Corrections per task | "No, not that" messages per task (goal under 1.5) | A better first prompt |
| 2 Steering | Long loops | Tasks needing 3 or more corrections (goal under 10%) | After 2 corrections: Esc, /clear, ask again |
| 2 Steering | Feedback quality | Corrections that say why and what is expected | "Not that: empty lists must return \[\]" |
| 2 Steering | Early stops | Esc while Claude heads the wrong way, against late corrections | Press Esc as soon as it goes wrong |
| 2 Steering | Guess-backs | Times Claude had to ask what you meant | Give the file and goal up front |
| 3 Context and tokens | Cost of corrections | Tokens spent on correction turns | Fewer loops |
| 3 Context and tokens | Pasted bulk | Huge logs or files pasted into the chat | "Check @logs/app.log for the 500 errors after 10:00" |
| 3 Context and tokens | Re-explaining context | The same background typed every session | Write it once in CLAUDE.md |
| 3 Context and tokens | Overlong sessions | Sessions hitting automatic compaction | /clear between tasks; /compact at breaks |
| 3 Context and tokens | Cold restarts | Returning after the cache expired | Finish or /clear before a long break |
| 3 Context and tokens | Cache breaks | Model switches mid-session that reset the cache | Pick the model at the start |
| 3 Context and tokens | Unused MCP servers | Tool lists loaded but never used | Turn them off with /mcp |
| 3 Context and tokens | Searches in main chat | Wide searches filling the main conversation | "Use a subagent to find where X is handled" |
| 4 Quality and trust | Checked changes | Edits proved by a test, lint or build (goal 60%) | "...then run the tests and show me" |
| 4 Quality and trust | Blind accepts | Big changes accepted without review | "Summarise what changed and the risks" |
| 4 Quality and trust | Undone edits | Claude's changes later reverted | Plan first; use /rewind |
| 4 Quality and trust | Rework | The same feature redone within 7 days | Definition of done plus tests |
| 5 Planning | Plan before big changes | Plan mode before changes to 4 or more files (goal 50%) | Shift+Tab, approve the plan, then edit |
| 5 Planning | Task size | Huge asks in one go | "Plan it, then do step 1 only" |
| 5 Planning | Explore first | Claude read the code before editing | "Read @payments/ and explain the flow first" |
| 5 Planning | Thinking effort | Effort matched to difficulty | Default effort; ultrathink only for hard problems |
| 6 Project memory | CLAUDE.md coverage | Active projects with a CLAUDE.md (goal 100%) | /init, then trim it |
| 6 Project memory | CLAUDE.md health | Files too long, outdated or duplicated | Under 200 lines; move procedures to skills |
| 6 Project memory | Repeated instructions | The same instruction in 3 or more sessions | One rule, written once |
| 6 Project memory | Repeated mistakes | The same correction across sessions | A "don't" rule in CLAUDE.md |
| 7 Automation | Pasted procedures | The same steps pasted 3 or more times | A skill, such as /release-notes |
| 7 Automation | Must-never-break rules | Always or never rules said repeatedly | A hook that enforces it |
| 7 Automation | Subagent use | Side work delegated to subagents | Subagents for searches and reviews |
| 7 Automation | Headless runs | Repeatable jobs run by hand | Schedule `claude -p "..."` |
| 7 Automation | Power features used | How many of 12 power features are used | Try hooks, subagents, /rewind |
| 8 Models and cost | Model fit | Quick tasks on the top model (goal under 10%) | Everyday model for routine work |
| 8 Models and cost | Cost per finished task | Tokens per completed task, and its trend | Keep the trend going down |
| 8 Models and cost | Cache efficiency | Share of input read from cache (goal over 60%) | Avoid model switches and long idle gaps |
| 9 Thinking partner | Range of use | Kinds of work given to Claude | "Review this PR for edge cases" |
| 9 Thinking partner | Options asked | Asking for alternatives and trade-offs | "Give me 2 approaches with pros and cons" |
| 9 Thinking partner | Learning | Asking why, and needing less help over time | "Explain why this works" |
| 9 Thinking partner | Prompt style | Overall style, such as Commander or Architect | Goal, context, constraints and done in every prompt |
| 10 Speed and flow | Time to result | Minutes from first prompt to a working result | A clear first prompt plus a check |
| 10 Speed and flow | Approval waits | Clicks approving safe commands | Allow rules |
| 10 Speed and flow | Parallel work | Tasks run side by side | One worktree per parallel session |
| 10 Speed and flow | Resume vs re-explain | Picking up earlier work | `claude --resume` |
| 11 Safety | Risky allow rules | Rules that allow too much | Narrow to the exact commands |
| 11 Safety | Secret files touched | Claude reading or editing .env or keys | A deny rule |
| 11 Safety | Skip-permissions mode | Sessions with all checks off | Allow rules instead |
| 12 Outcomes | Tasks completed | Tasks that reached a working result | — |
| 12 Outcomes | Tasks abandoned | Tasks dropped halfway | — |
| 12 Outcomes | Turns to result | Messages to a working result | — |
| 12 Outcomes | Potential savings | All estimated savings added up | — |

**How savings are estimated:** the gap between the person's number and the goal, multiplied by what each occurrence cost in their own logs (tokens per extra turn, minutes per loop). Every saving is labelled an estimate.

## Non-functional requirements

Privacy and trust come first: if people feel watched, they stop using the skill.

| ID | Area | Requirement |
| --- | --- | --- |
| NFR1 | Privacy | Runs only on the person's machine. Prompts and code never leave it |
| NFR2 | Consent | Changes nothing (CLAUDE.md, settings, skills, hooks) without an explicit yes |
| NFR3 | Trust | Self-coaching only: no score, ranking or performance review |
| NFR4 | Accuracy | Every number is computed by code and traceable to the log instances behind it |
| NFR5 | Accuracy | Heuristic metrics (corrections, guess-backs, unrelated tasks) say so in their ⓘ text; findings from too few sessions are marked low confidence |
| NFR6 | Robustness | Copes with log format changes and reports what it could not read |
| NFR7 | Currency | The doc rules file is refreshed every quarter and shows the date last checked |
| NFR8 | Performance | Finishes in under 2 minutes for 30 days of logs |
| NFR9 | Readability | Plain words, works at laptop and narrow window widths |
| NFR10 | Code quality | Typed, tested and linted before each release |

## Data sources and constraints

Everything the skill needs is already on the person's machine, but Claude Code deletes logs after 30 days by default, so the skill saves monthly snapshots.

| Source | Location | What it gives | Constraint |
| --- | --- | --- | --- |
| Session logs | `~/.claude/projects/<project>/<session>.jsonl` | Prompts, replies, tool calls, models, tokens, timestamps, interrupts, compaction | Internal format that changes between versions; kept 30 days by default (`cleanupPeriodDays`) |
| Project memory | CLAUDE.md and MEMORY.md per project; `~/.claude/CLAUDE.md` | Whether project rules exist, their size and content | None |
| Settings | `~/.claude/settings.json` and project settings | Permissions, hooks, retention | Read only unless the person says yes |
| Extensions | Skills, plugins, MCP config | What is installed against what is used | None |
| Claude Code docs | code.claude.com/docs pages, summarised in the bundled rules file | The guidance and link on each card | Docs change; checked every quarter |

## Acceptance criteria

Phase 1 is done when all of these pass on a real person's logs.

- [ ] `/usage-coach` opens the report in Chrome with all 12 sections filled from real logs
- [ ] Every card has an ⓘ explanation, evidence from the person's own logs and a working drill-down
- [ ] Every drill-down has the log instances, the cause, how to improve, a plain docs summary and a working link
- [ ] At least one repeated problem found in real logs is turned into a fix and applied after a yes
- [ ] A fix applied last month shows as Watching or Fixed in the next run
- [ ] The monthly snapshot is saved, and `/usage-coach quarter` combines snapshots
- [ ] Nothing leaves the machine, and nothing is written without a yes
- [ ] The run finishes in under 2 minutes for 30 days of logs

## Assumptions, risks and open decisions

**Assumptions**

- People run Claude Code on their own machines, so the logs are local.
- The log reader from Vibe Wrapped can be reused.

**Risks**

| Risk | Impact | Mitigation |
| --- | --- | --- |
| The skill feels like surveillance | People stop using it | Local only, no scores, nothing shared in phase 1 |
| Heuristics misread the logs | Wrong advice | Evidence on every card; low-confidence marking |
| The log format changes | Metrics break | Tolerant parser that reports what it could not read |
| Doc guidance changes | Outdated advice | Dated rules file, refreshed every quarter |
| Savings estimates look too precise | Loss of trust | Always labelled as estimates, with the method in the ⓘ text |

**Open decisions**

- [ ] Skill name (working name: Claude Usage Coach, command `/usage-coach`)
- [ ] Levels per AI-usage dimension (Basic, Practicing, Advanced), or no levels at all
- [ ] Goals: fixed defaults, or editable by each person
