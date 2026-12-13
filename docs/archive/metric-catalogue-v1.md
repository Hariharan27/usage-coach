# Claude Usage Coach: metric catalogue v1

Saved 13 Dec 2026 for reference. Not final; to be refined later.

Individual report: 12 sections, 54 metric cards. Every card shows what the person did, how to do it better with an example, and what it would save in tokens, turns or minutes. The numbers in the Insight and Saves columns are **sample values**; real ones come from each person's own logs.

---

### 1. Prompt craft: how you ask
| Card | ⓘ What it measures | Insight (sample) | Do this instead | Saves |
|---|---|---|---|---|
| Clear first prompts | First prompts giving file, problem and how to check | 31% of your tasks started clear | "Fix 401 after refresh in @auth/session.ts; run npm test -- auth" | ~1.9 turns per task |
| Goal stated | Says the outcome and why, not just the action | 22% say why | "Add a cache **so the orders page loads under 1 s**" | Fewer wrong solutions |
| Constraints given | States rules Claude must keep | 9 times Claude changed an API you wanted kept | "Don't change the public API" | ~9 redo rounds |
| Definition of done | Says when the task is finished | 12% of prompts | "Done when the 3 failing tests pass" | Ends loops early |
| Examples shown | Points to a pattern to follow | 4% of prompts | "Format like @docs/sample.md" | ~2 style corrections per task |
| Bundled asks | Unrelated requests in one message | 17 prompts had 3+ unrelated asks | One ask per message, or a numbered list | Fewer missed items |

### 2. Steering: how you guide Claude
| Card | ⓘ What it measures | Insight (sample) | Do this instead | Saves |
|---|---|---|---|---|
| Corrections per task | "No, not that" messages per task | 2.6 (goal under 1.5) | Better first prompt (section 1) | ~38 turns a month |
| Long loops | Tasks needing 3+ corrections | 14 of 47 tasks; longest 9 turns | After 2 corrections: Esc, `/clear`, re-ask | ~4.5 hours a quarter |
| Feedback quality | Corrections that say why and what's expected | 70% were just "no / wrong" | "Not that: empty lists must return []" | ~1 turn per correction |
| Early stops | Esc while Claude is heading the wrong way | You stopped early 3 times, corrected late 41 times | Press Esc as soon as it goes wrong | Unneeded edits never made |
| Guess-backs | Claude had to ask what you meant | 11 tasks | Give file and goal up front | 1 turn each |

### 3. Context and tokens: how you spend tokens
| Card | ⓘ What it measures | Insight (sample) | Do this instead | Saves |
|---|---|---|---|---|
| Cost of corrections | Tokens spent on correction turns | Each extra turn re-sent ~25k tokens of context | Fewer loops (section 2) | **~1.1M tokens a month** |
| Pasted bulk | Huge logs or files pasted into chat | 6 pastes over 2,000 lines | "Check @logs/app.log for the 500 errors after 10:00" | **~240k tokens** |
| Re-explaining context | Same background typed every session | ~400 tokens × 58 sessions | Write it once in CLAUDE.md | **~23k tokens** |
| Overlong sessions | Sessions hitting automatic memory squeeze | 6 sessions | `/clear` between tasks; `/compact` at breaks | Faster answers, fewer mix-ups |
| Cold restarts | Returning after the cache expired, re-sending everything | 19 returns after over an hour idle | Finish or `/clear` before a long break | **~15% input cost** |
| Cache breaks | Model switches mid-session reset the cache | 8 switches mid-task | Pick the model at the start | ~200k tokens re-read |
| Unused MCP servers | Tool lists loaded into context but never used | 4 servers, 0 calls in 30 days | Turn them off with `/mcp` | Context on every turn |
| Searches in main chat | Wide searches filling your main conversation | 12 big searches | "Use a subagent to find where X is handled" | ~60k tokens each |

### 4. Quality and trust: how you verify
| Card | ⓘ What it measures | Insight (sample) | Do this instead | Saves |
|---|---|---|---|---|
| Checked changes | Edits proved by a test, lint or build | 38% (goal 60%) | "…then run the tests and show me" | Bugs caught before commit |
| Blind accepts | Big changes accepted without review | 9 changes over 200 lines accepted in under 30 s | "Summarise what changed and the risks" | Fewer later rewrites |
| Undone edits | Claude's changes later reverted | 11 reverts | Plan first; use `/rewind` instead of manual undo | ~20 minutes each |
| Rework | Same feature redone within 7 days | 4 features | Definition of done + tests | ~2 sessions each |

### 5. Planning and task design
| Card | ⓘ What it measures | Insight (sample) | Do this instead | Saves |
|---|---|---|---|---|
| Plan before big changes | Plan mode before 4+ file changes | 4 of 23 | Shift+Tab, approve the plan, then edit | ~35% fewer corrections on big tasks |
| Task size | Huge asks in one go | 7 tasks touched 15+ files | "Plan it, then do step 1 only" | Smaller, safer diffs |
| Explore first | Claude read the code before editing | 52% of edits | "Read @payments/ and explain the flow first" | Fewer wrong-file edits |
| Thinking effort | Effort matched to difficulty | Max effort on 21 quick tasks | Default effort; "ultrathink" only for hard bugs | **~90k thinking tokens** |

### 6. Project memory
| Card | ⓘ What it measures | Insight (sample) | Do this instead | Saves |
|---|---|---|---|---|
| CLAUDE.md coverage | Active projects with a CLAUDE.md | 2 of 4 | `/init`, then trim it | Context every session |
| CLAUDE.md health | Too long, outdated, or duplicated | admin-web: 410 lines | Keep under 200 lines; move procedures to skills | Tokens on every session |
| Repeated instructions | Same instruction in 3+ sessions | "use pnpm" × 6, "short answers" × 9 | One rule each, written once | Repeats gone |
| Repeated mistakes | Same correction across sessions | Decimals for money × 4 | A "don't" rule in CLAUDE.md | Mistake stops |

### 7. Automation and tools
| Card | ⓘ What it measures | Insight (sample) | Do this instead | Saves |
|---|---|---|---|---|
| Pasted procedures | Same steps pasted 3+ times | Release notes × 7 (180 words each) | Turn it into a skill: `/release-notes` | ~9k tokens + 20 minutes |
| Must-never-break rules | Always/never rules said repeatedly | "Lint before commit" × 11, broken twice | A hook enforces it every time | Zero misses |
| Subagent use | Delegating side work to subagents | Never used | Subagents for searches and reviews | Main conversation stays light |
| Headless runs | Repeatable jobs run by hand | Weekly report run by hand 12 times | Schedule `claude -p "..."` | ~1 hour a month |
| Power features used | How many of 12 power features you use | 5 of 12 | Try hooks, subagents, `/rewind` next | — |

### 8. Models and cost
| Card | ⓘ What it measures | Insight (sample) | Do this instead | Saves |
|---|---|---|---|---|
| Model fit | Quick tasks on the top model | 6% (goal under 10%) | Keep it up | — |
| Cost per finished task | Tokens per completed task | 182k, down from 240k | Keep the trend going | — |
| Cache efficiency | Input read from cache | 72% | Avoid model switches and long idle gaps | — |

### 9. Thinking partner: how widely you use AI
| Card | ⓘ What it measures | Insight (sample) | Do this instead | Saves |
|---|---|---|---|---|
| Range of use | Kinds of work you give Claude | 82% coding, 0% review or tests | "Review this PR for edge cases", "Write tests for…" | Quality at no extra effort |
| Options asked | Asking for alternatives and trade-offs | 2 times | "Give me 2 approaches with pros and cons" | Better decisions |
| Learning | Asking "why" and needing less help over time | Same regex help asked 5 times | "Explain why this works" | Repeat questions drop |
| Prompt style | Your overall style | "Commander": short orders | Become an "Architect": goal, context, constraints, done | All of the above |

### 10. Speed and flow
| Card | ⓘ What it measures | Insight (sample) | Do this instead | Saves |
|---|---|---|---|---|
| Time to result | Minutes from first prompt to working result | 24 minutes median | Clear first prompt + a check | ~8 minutes a task |
| Approval waits | Clicks approving safe commands | 78 clicks | Two allow rules | 78 clicks |
| Parallel work | Running tasks side by side | 5 times, all in worktrees | Keep it up | — |
| Resume vs re-explain | Picking up yesterday's work | Re-explained 14 times | `claude --resume` | ~5k tokens each |

### 11. Safety and hygiene
| Card | ⓘ What it measures | Insight (sample) | Do this instead | Saves |
|---|---|---|---|---|
| Risky allow rules | Rules that allow too much | `Bash(*)` in 1 project | Narrow it to the exact commands | Risk |
| Secret files touched | Claude reading or editing .env or keys | 2 edits in July | A deny rule | Risk |
| Skip-permissions mode | Running with all checks off | 3 sessions | Use allow rules instead | Risk |

### 12. Outcomes: the bottom line
| Card | ⓘ What it measures | Insight (sample) |
|---|---|---|
| Tasks completed | Tasks that reached a working result | 81% |
| Tasks abandoned | Tasks dropped halfway | 9, mostly after long loops |
| Turns to result | Messages to a working result | 6.2, down from 7.8 |
| Potential savings | Everything above added up | **~1.4M tokens, ~6 hours and ~120 clicks a quarter** |

---

**How "Saves" is worked out:** the gap between your number and the goal, multiplied by what each occurrence cost you in your own logs (tokens per extra turn, minutes per loop). Every saving is labelled an estimate.

**Clicking any card** opens a drill-down: your log instances → the cause → how to improve with your own example → a plain-words docs summary and link → a fix for good (CLAUDE.md rule, hook, skill or permission rule), where one exists.

**Page order:** Outcomes and potential savings first, then sections 1 to 11.

**Open points for later:**
- Levels per AI-usage dimension (Basic / Practicing / Advanced) or no levels; never one overall score.
- Prompt rewriting is a separate in-chat tool of the skill, not part of the report.
- Report style: light and professional, like Google Analytics.
