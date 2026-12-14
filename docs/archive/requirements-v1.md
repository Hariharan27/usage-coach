# Claude Usage Coach — Business Requirements Document

Dec 13, 2026 · @Hari · Draft for review · Working name

**Superseded.** The current requirements are in [Claude Usage Coach — Business Requirements Document v2](https://claude.ai/artifact/SiPb3cjNYN6GcbRjLYkBuT). This version is kept for history.

## Overview and problem statement

Claude Usage Coach is a Claude Code skill. It reads a person's own Claude Code session logs, compares how they work against the official Claude Code docs, and tells them which habits to change, with a doc link and an example from their own sessions for each one.

**The problem.** People use Claude Code every day but not efficiently. The docs already explain how to prompt well, plan before editing, manage context, and use skills, hooks and subagents. Most people never read them, so the same mistakes repeat: vague first prompts, long correction loops, one session for many tasks, and costly models on trivial work.

**The answer.** Instead of asking people to read the docs, bring the relevant parts of the docs to them, based on what they actually did. Repeat it every quarter so the person and the org can see whether usage is improving.

The skill follows the pattern of year-in-review recap tools: it runs locally, reads local logs and has no server of its own. A recap celebrates usage; this skill coaches it.

## Business goals and success metrics

The goal is measurable improvement in how people use Claude Code from one quarter to the next, without asking anyone to read the docs cover to cover.

| Goal | Success metric | Target (proposed) |
| --- | --- | --- |
| Fewer correction loops | Average turns spent correcting Claude per task | Down 30% after two quarters |
| Better first prompts | Share of first prompts that name a file, error or success check | Up from baseline by 20 points |
| More verification | Share of edit tasks that end with a test, lint or build run | Over 60% |
| Better context hygiene | Share of sessions that mix unrelated tasks | Down 30% |
| Feature adoption | People using plan mode, CLAUDE.md, skills or hooks at least once a month | Over 50% of active users |
| Cost fit | Share of short tasks run on the most expensive model or max effort | Down 25% |
| Adoption of the skill | Opted-in users who run it every quarter | Over 70% of opted-in users |

The targets are proposals. Baselines come from the first quarterly run.

## Scope

**In scope (phase 1)**

- Claude Code session logs on the person's own machine
- Project setup files: CLAUDE.md, MEMORY.md, settings.json, installed skills and MCP servers
- An individual report with insights, doc links and examples rewritten from their own prompts
- A monthly metrics snapshot, combined into a quarterly comparison
- An optional, metrics-only snapshot the person can share with the org

**In scope (phase 2)**

- An org view of monthly progress by team, rolled up each quarter, used to support people's growth, not to monitor or criticize them

**Out of scope**

- claude.ai chat history. Planned for a later phase as a prompting-style module, since it needs a manual data export and has no tool or token detail
- Any server, upload or central collection of prompt text
- Grading, ranking or performance review of individuals
- Changing the person's settings without asking them

## User personas

Six personas use the skill. The first three run it on their own logs; the last three see only shared, metrics-only snapshots.

| Persona | Who they are | What they want | Pain today | What the skill gives them |
| --- | --- | --- | --- | --- |
| P1 Daily developer | Engineer using Claude Code most days | Get work done in fewer turns | Long correction loops; never read the docs | Their top 3 habits to fix, each with a doc link and their own prompt rewritten |
| P2 New adopter | Started Claude Code in the last 3 months | Learn the right way early | Does not know plan mode, CLAUDE.md, skills or hooks exist | A starter report that introduces the features they have not used, tied to their own tasks |
| P3 Non-developer user | PM, QA, BA or designer using Claude Code for docs, analysis or test work | Use it well without coding depth | Docs are written for developers | Plain-language insights about prompting, context and verification for their kind of work |
| P4 Tech lead | Leads a team of 5 to 15 Claude Code users | Help the team improve; spot shared fixes | No view of how the team uses Claude | Team-level trends from shared snapshots; prompts worth turning into team skills |
| P5 AI enablement lead | Runs Claude adoption or training for the org | Target training where it is needed | Generic training that does not match real gaps | Org-wide gaps by area, quarter on quarter, to plan training and playbooks |
| P6 Engineering leadership | CTO, delivery head or finance partner | Know whether Claude spend is used well | Sees licence cost, not usage quality | A quarterly summary of adoption, efficiency and cost fit across teams |

P1 to P3 are the phase 1 users. P4 to P6 depend on the phase 2 org view.

## Use cases

The skill supports 14 use cases: 9 for individuals in phase 1, 3 for the org in phase 2, and 2 for running and maintaining the skill.

**Individual (phase 1)**

| ID | Use case | Personas | Trigger | Outcome |
| --- | --- | --- | --- | --- |
| UC1 | Personal usage assessment | P1, P2, P3 | Runs the skill, e.g. `/usage-coach` | Report covering every insight area, each with evidence, doc link and a suggested change |
| UC2 | Prompting style profile | P1, P2, P3 | Part of UC1, or asked on its own | Their prompting style (short orders, step-by-step, full spec), its strengths and gaps, and 2 or 3 of their own prompts rewritten |
| UC3 | Correction-loop review | P1, P3 | Part of UC1 | The tasks that took 3 or more corrections, the first prompt behind each, and what would have avoided the loop |
| UC4 | Feature discovery | P2, P3 | Part of UC1 | Features they have never used (plan mode, CLAUDE.md, skills, hooks, subagents, worktrees, rewind) that fit tasks they already do |
| UC5 | Explain an insight | P1, P2, P3 | Asks "why does this matter?" or "show me" on an insight | A short explanation from the doc page, using their own session as the example |
| UC6 | Apply a quick fix | P1, P2 | Accepts a suggestion | A draft for them to review: a CLAUDE.md, a permission allowlist, or a skill made from a repeated prompt. Nothing is saved without a yes |
| UC7 | Project-level check | P1, P4 | Runs the skill on one project | Setup gaps for that repo: missing or oversized CLAUDE.md, repeated context, permission friction |
| UC8 | Monthly snapshot | P1, P2, P3 | Scheduled monthly, or run by hand | A metrics-only snapshot saved locally, so data survives the 30-day log cleanup |
| UC9 | Quarterly report and comparison | P1, P2, P3 | End of quarter | This quarter against last: what improved, what did not, and the next 3 habits to work on |

**Org (phase 2)**

| ID | Use case | Personas | Trigger | Outcome |
| --- | --- | --- | --- | --- |
| UC10 | Share snapshot with the org | P1, P2, P3 | Person chooses to share, each month | Metrics-only snapshot sent to the org collection point; no prompt text |
| UC11 | Team trends | P4 | Quarterly | Month-by-month progress by insight area, rolled into a quarterly view: where the team is improving, where support would help, and repeated prompts worth a shared team skill |
| UC12 | Training gap and leadership summary | P5, P6 | Quarterly | Monthly progress across the org, rolled up each quarter: areas where training would help most, feature adoption and cost fit by team |

**Running and maintaining the skill**

| ID | Use case | Personas | Trigger | Outcome |
| --- | --- | --- | --- | --- |
| UC13 | Demo on sample data | All | Runs the skill in sample mode | A full report on made-up logs, for demos and training |
| UC14 | Refresh doc rules | Skill maintainer | Quarterly, or when the Claude Code docs change | The rules file updated with current guidance, doc links and the date last checked |

## Functional requirements

The skill works in four steps: collect, reason, report and coach. Each requirement below belongs to one of those steps or to the quarterly snapshot.

| ID | Requirement | Step | Use cases | Priority |
| --- | --- | --- | --- | --- |
| FR1 | Read Claude Code session logs from the person's machine, defensively, since the log format changes between versions | Collect | UC1, UC7 | Must |
| FR2 | Read CLAUDE.md, MEMORY.md, settings.json, installed skills and MCP servers | Collect | UC1, UC4, UC7 | Must |
| FR3 | Compute the metrics in plain code, not AI, so the numbers are exact and repeatable | Collect | UC1, UC8 | Must |
| FR4 | Pick a sample of real prompts for style analysis; prompt text never leaves the machine | Collect | UC2, UC3 | Must |
| FR5 | Work out the prompting style and other patterns from metrics plus sampled prompts | Reason | UC2, UC3 | Must |
| FR6 | Match each pattern to a rule in a versioned doc rules file (rule, doc URL, date last checked) | Reason | UC1, UC14 | Must |
| FR7 | Show an insight only when it has evidence: counts, sessions or a quoted prompt of their own | Report | UC1 | Must |
| FR8 | For each insight show a one-line tip, one line of evidence, and an "instead of → try" example from their own prompts; the doc link is optional and tucked away, so no one has to read the docs to act. Show it all as a dashboard | Report | UC1, UC5 | Must |
| FR9 | Cover the insight areas: prompting, verification, planning, correction loops, context, project setup, automation, permissions, cost and model, parallel work | Report | UC1 | Must |
| FR10 | Use one professional coaching tone: findings are suggestions, never violations, jokes or scores of the person | Report | UC1 | Must |
| FR11 | Produce the report as an interactive HTML page that opens in the browser (Chrome), in the style of a year-in-review recap | Report | UC1, UC9 | Must |
| FR12 | Rewrite 2 or 3 of the person's own prompts into stronger versions | Coach | UC2 | Must |
| FR13 | Draft fixes (CLAUDE.md, allowlist, skill) and save them only after the person says yes | Coach | UC6 | Should |
| FR14 | Save a metrics-only snapshot every month | Snapshot | UC8 | Must |
| FR15 | Combine monthly snapshots into a quarter and compare with the previous quarter | Snapshot | UC9 | Must |
| FR16 | Let the person export a metrics-only snapshot for the org, after showing them what it contains | Snapshot | UC10 | Should |
| FR17 | Aggregate shared snapshots by team and org, showing groups only above a minimum size | Org view | UC11, UC12 | Could (phase 2) |
| FR18 | Run on sample data for demos | All | UC13 | Should |

**Example reports (sample data):** [Individual report](https://claude.ai/artifact/SAS4jpGLDKUoqTjtMPqyGQ) for P1 to P3, and [org report](https://claude.ai/artifact/WCmHFGkF9SEPer81xoVq7x) for P4 to P6.

## Non-functional requirements

Privacy comes first: if people feel watched, they stop using the skill, or stop using Claude honestly.

| ID | Area | Requirement |
| --- | --- | --- |
| NFR1 | Privacy | All analysis runs locally. Prompt text and code never leave the person's machine |
| NFR2 | Privacy | Shared snapshots hold metrics only, and the person sees the exact contents before sharing |
| NFR3 | Privacy | The org view shows groups only above a minimum size (proposed: 5 people), so no one can be singled out |
| NFR4 | Consent | Opt-in only. Nothing is shared, saved to settings or scheduled without a yes |
| NFR5 | Trust | The report is self-coaching, not performance review. It is never used to rank people. The org view tracks monthly progress to plan support and training, not to monitor or criticize anyone |
| NFR6 | Accuracy | Every number is computed by code and can be traced to the sessions it came from |
| NFR7 | Accuracy | Doc rules carry a date last checked and are refreshed every quarter |
| NFR8 | Robustness | The skill handles missing or renamed log fields without failing, and says what it could not read |
| NFR9 | Performance | A run over 30 days of logs finishes in under 2 minutes on a normal laptop |
| NFR10 | Quality | Code is typed, tested and linted, as with other skills in this series |

## Data sources and constraints

The skill needs only files already on the person's machine, but Claude Code deletes logs after 30 days by default. That is why snapshots are monthly.

| Source | Location | What it gives | Constraint |
| --- | --- | --- | --- |
| Session logs | `~/.claude/projects/<project>/<session>.jsonl` | Prompts, replies, tool calls, model, tokens, timestamps, interrupts | Internal format that changes between versions; kept 30 days by default (`cleanupPeriodDays`) |
| Project memory | `CLAUDE.md`, `MEMORY.md` per project | Whether setup exists and its size | None |
| Settings | `~/.claude/settings.json`, project settings | Permissions, hooks, retention setting | Read only; changed only with the person's yes |
| Installed extensions | Skills, plugins, MCP config | Which features are installed versus used | None |
| Claude Code docs | [Best practices](https://code.claude.com/docs/en/best-practices), [Memory](https://code.claude.com/docs/en/memory), [Sessions](https://code.claude.com/docs/en/sessions), [Costs](https://code.claude.com/docs/en/costs) and related pages | The rules each insight cites | Docs change; rules are re-checked every quarter |

To keep a full quarter, the skill offers two options: monthly snapshots (recommended, no settings change), or raising `cleanupPeriodDays` to 100 or more (only with the person's yes).

## Assumptions, risks and open questions

**Assumptions**

- People run Claude Code on their own machines, so logs are local.
- An existing log reader can be reused for collection.
- The org will accept metrics-only sharing as enough for the phase 2 view.

**Risks**

| Risk | Impact | Mitigation |
| --- | --- | --- |
| The skill feels like surveillance | People opt out or change how they use Claude | Local only, metrics-only sharing, minimum group size, clear self-coaching framing |
| The log format changes | Metrics break after a Claude Code update | Defensive parser; the report names anything it could not read |
| Doc guidance changes | Insights cite outdated advice | Versioned rules file with dates; quarterly refresh |
| Insights feel generic | People ignore the report | No insight without evidence from their own sessions |
| Wrong conclusions from small samples | Bad advice | Minimum session count per insight; low-confidence findings are marked |

**Open questions**

- [ ] Final name for the skill (working name: Claude Usage Coach)
- [ ] Where shared snapshots go in phase 2, and who can see them
- [ ] Minimum group size for the org view
- [ ] Pilot group for the first quarter
- [ ] For the later claude.ai module: current export format and whether admins on our plan allow exports
