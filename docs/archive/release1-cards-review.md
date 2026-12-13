# Claude Usage Coach: Release 1 card review

Dec 13, 2026 · For @Hari to review · Source: [requirements-v3.md §11](requirements-v3.md)

**Decided (Dec 13, 2026): keep all 26 cards in Release 1.** The list and totals in §11 of the requirements are unchanged. Targets and saving rules for each card are in [§11.1](requirements-v3.md), and the Claude feature each one suggests is in [§11.2](requirements-v3.md).

**Why a card is in R1:** its number can be counted exactly from the local logs or config (**E**), or it is a key rule-based (**H**) or Claude-judged (**J**) card that feeds the priority list or a fix for good, and can be checked for accuracy in the discovery spike.

**Columns**

- **How it is detected:** the rule that turns the logs into the number
- **Leads to:** the habit change, or the fix for good (CLAUDE.md rule, hook, skill or permission rule)
- **Risk:** what could make the card wrong or unhelpful

## 1. The cards

| # | Section | Card | Src | How it is detected | Leads to | Risk | Your call |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 1 Prompt craft | Clear first prompts | J | Claude checks each task's first prompt for what is wanted, the context and what a good result looks like, for that kind of work | Habit; rewritten example of the person's own prompt | Rubric must reach 80% agreement with volunteer labels | Keep |
| 2 | 2 Steering | Corrections per task | H | Count of correction turns (§7) divided by tasks | Habit: better first prompt | Correction detection accuracy; validated in discovery | Keep |
| 3 | 2 Steering | Long loops | H | Tasks with 3 or more corrections | Habit: after 2 corrections, interrupt, `/clear`, ask again | Same as #2 | Keep |
| 4 | 2 Steering | Early stops | E + H | Interrupt records, compared with corrections made after Claude finished | Habit: interrupt as soon as it goes wrong | Low | Keep |
| 5 | 3 Context and tokens | Cost of corrections | H | Input and output tokens on correction turns | Habit (same as #2) | Overlaps #2, so it has no saving of its own (§12). Tokens are counted once per request | Keep |
| 6 | 3 Context and tokens | Pasted bulk | E | User messages over 200 lines or 10,000 characters (starting limit, tuned in discovery) | Habit: point to the file with @ instead | Low | Keep |
| 7 | 3 Context and tokens | Overlong sessions | E | Sessions with an automatic compaction record | Habit: `/clear` between tasks | Low | Keep |
| 8 | 3 Context and tokens | Cold restarts | E | Turns after more than 60 minutes idle where most input was written to cache, not read from it | Habit: finish or `/clear` before a long break | Cache lifetime may change; threshold kept in config | Keep |
| 9 | 3 Context and tokens | Cache breaks | E | Model changes inside one session | Habit: pick the model at the start | Low | Keep |
| 10 | 3 Context and tokens | Unused MCP servers | E | Servers in MCP config or seen in the logs, with no tool calls in 30 days | Fix: turn the server off | Low; some servers are used rarely on purpose | Keep |
| 11 | 4 Quality and trust | Checked changes | H | Edit tasks where a test, lint, type check or build command ran after the last edit; asking to see the diff does not count | Fix: CLAUDE.md rule "run the tests after changes"; or a hook | Command patterns differ by project; hidden for P3 | Keep |
| 12 | 5 Planning | Plan before big changes | H | Tasks changing 4 or more files, by tool or shell command, that used plan mode first | Habit: plan mode, approve, then edit | Depends on task splitting and on spotting shell-command changes (§7) | Keep |
| 13 | 6 Project memory | CLAUDE.md coverage | E | Active projects (sessions in the period) with a CLAUDE.md | Fix: `/init`, then trim | Low | Keep |
| 14 | 6 Project memory | CLAUDE.md health | E | CLAUDE.md files over 200 lines, or with duplicated lines | Fix: trim; move procedures to skills | "Outdated" can't be counted exactly; R1 counts length and duplicates only | Keep |
| 15 | 6 Project memory | Repeated instructions | H + J | Similar instructions in 3 or more sessions, confirmed by Claude | Fix: one CLAUDE.md rule | Grouping accuracy; validated in discovery | Keep |
| 16 | 6 Project memory | Repeated mistakes | J | The same correction in 3 or more sessions | Fix: a "don't" rule in CLAUDE.md | Needs enough sessions; often low confidence in month 1 | Keep |
| 17 | 7 Automation | Pasted procedures | H | The same steps asked for 3 or more times, pasted or retyped | Fix: a skill | Low to medium | Keep |
| 18 | 7 Automation | Subagent use | E | Sessions with subagent (sidechain) activity | Habit: delegate searches and reviews | Overlaps #19 | Keep |
| 19 | 7 Automation | Power features used | E | Of 12 features (plan mode, CLAUDE.md, skills, hooks, subagents, `/rewind`, worktrees, resume, MCP, allow rules, `/compact`, headless), how many were used | Discovery for P2 | Some features may leave no trace in the logs; checked in discovery | Keep |
| 20 | 8 Models and cost | Model fit | E + J | Quick tasks (3 or fewer turns, 2 or fewer changed files, judged routine) run on a top-tier model (§7) | Habit: everyday model for routine work | The model list must be kept up to date | Keep |
| 21 | 8 Models and cost | Cache efficiency | E | Cache read tokens ÷ all input tokens | Habit: avoid model switches and long idle gaps | Goal set in discovery: the first logs checked were at 99%, so 60% tells people nothing | Keep |
| 22 | 11 Safety | Risky allow rules | E | Allow rules with wildcards on shell commands, such as `Bash(*)` | Fix: narrow to exact commands | Low | Keep |
| 23 | 11 Safety | Secret files touched | E | Opening or changing `.env`, key and credential files, by tool or shell command; listing, searching and app signing don't count | Fix: a deny rule | Low | Keep |
| 24 | 11 Safety | Skip-permissions mode | E | Sessions with all permission checks off; auto mode doesn't count | Habit: allow rules instead | Low | Keep |
| 25 | 12 Outcomes | Turns per task | H | User turns ÷ tasks, with trend | Headline only | Depends on task splitting (§7) | Keep |
| 26 | 12 Outcomes | Potential savings | Derived | Deduplicated total of card savings, as a range | Headline only | Depends on all savings rules (§12) | Keep |

## 2. Suggestions considered

The two merges and the move to R2 were not taken up: all 26 cards stay. Card #1 stays in R1 and shows as "experimental" until it meets the precision target, as NFR6 already requires.

| Suggestion | Cards | Why | Effect |
| --- | --- | --- | --- |
| Merge into one card | #5 into #2 | Cost of corrections only re-states #2 in tokens; show tokens inside the Corrections per task card | 25 cards |
| Merge into one card | #18 into #19 | Subagent use is one of the 12 power features | 24 cards |
| Move to R2 | #16 Repeated mistakes | Usually low confidence until 2 or more months of data; #15 already feeds most CLAUDE.md fixes | 23 cards |
| Keep, but gate | #1 Clear first prompts | It is the heart of the product, so it should stay in R1, but show it as "experimental" until the rubric reaches 80% agreement | No change in count |

With all three changes, R1 would have had **23 cards**.

## 3. Questions

**Still open**

- Are any R2 cards essential for your first users? The ones most often asked for are **Definition of done** and **Feedback quality** (both judged by Claude).

**Decided (Dec 13, 2026)**

- **Pasted bulk:** the limit is 200 lines or 10,000 characters, whichever is reached first. The first proposal (2,000 lines or 50,000 characters) would miss most pastes worth coaching on. Discovery tunes it.
- **Checked changes:** only test, lint, type check and build commands count. Asking to see the diff is a good habit but doesn't show that the code works.
