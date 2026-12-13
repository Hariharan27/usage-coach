# Claude Usage Coach: product review and strengthening direction

Dec 13, 2026 · Senior BA / product owner review of [requirements-v2.md](requirements-v2.md) and [metric-catalogue-v1.md](metric-catalogue-v1.md) · Changes are applied in [requirements-v3.md](requirements-v3.md)

## 1. Executive summary

The idea is strong and well timed. A private, local coach that reads a person's own Claude Code logs and turns them into personal advice solves a real gap: generic guidance never reaches people when they need it. The v2 BRD already has a good privacy stance, clear personas and a useful "fix for good" idea.

The weak point is not the idea. It is how the problem is proven and how the solution is shaped. Five issues put the product at risk:

1. **The problem is stated, not shown.** No baseline, no size and no cost. "People don't read the docs" is a symptom; the real cause is that people never see their own patterns.
2. **The solution coaches by volume.** 54 cards in 12 sections is itself a document people won't read, the same failure the product is meant to fix.
3. **The core unit is undefined.** "Task", "correction", "completed" and "working result" drive most metrics, but none is defined. Several cards cannot be computed reliably from the logs at all.
4. **Trust is claimed, not engineered.** Heuristics and Claude's judgements are not validated, metric definitions are not versioned (so trends can break), savings double-count, and "prompts never leave the machine" is inaccurate because the Reason step sends prompts to the model.
5. **No path to value.** There is no discovery step, pilot, rollout plan, owner, or measure of whether the skill itself works.

**Recommended direction:** move from *a report* to *a coaching loop*: **Diagnose → Prioritise → Fix → Recheck**. Each month the person gets a summary page that shows every finding in priority order with the top 3 marked as where to start, a list of repeated problems they can fix for good, and progress on last month's priorities. The full catalogue stays as evidence behind that page, not as the main experience. Release 1 ships only the 26 cards that can be computed reliably.

## 2. What is already strong (keep)

| Strength | Why it matters |
| --- | --- |
| Local-only, numbers-only snapshots, no scores | The right trust stance; without it nobody uses it honestly |
| Evidence on every card, with drill-down to the person's own log instances | Makes advice specific and checkable |
| "Fix for good" (CLAUDE.md rule, hook, skill, permission rule) with a recheck | The clear differentiator: it changes the setup, not just the person's memory |
| Code computes numbers; Claude reasons over them | The right split for repeatable figures |
| Monthly snapshots to survive the 30-day log cleanup | Solves a real data constraint early |
| Phase 2 org view kept separate and support-focused | Avoids poisoning phase 1 trust |

## 3. Assessment scorecard

| Area | Rating | Comment |
| --- | --- | --- |
| Problem definition | Weak | Asserted, unsized, root cause misframed |
| Value proposition | Medium | Implied; not stated per persona; tokens lead, though individuals care more about time |
| Scope and focus | Weak | 54 cards in phase 1; no MVP cut |
| Data feasibility | Weak | Not assessed; about 5 cards are not computable from logs alone |
| Definitions and rules | Weak | No glossary for task, correction, completion |
| Success measures | Medium | Good targets; no product health measures; same tool measures its own success; no attribution method |
| Privacy and trust | Medium–strong | Strong intent; one inaccurate claim; no secret redaction; no exclusion controls |
| Safety of writes | Medium | Consent exists; no scope choice, backup, undo or least-privilege rule |
| Non-functional | Medium | Missing: the skill's own token cost, accessibility, platforms, offline report |
| Delivery plan | Missing | No discovery, pilot, rollout, owner or RACI |
| Traceability | Weak | v2 dropped the use-case column from functional requirements |

## 4. Gap catalogue

Severity: **Critical** = could make the product fail or mislead users. **High** = big loss of value or trust. **Medium** = quality gap.

### 4.1 Problem

| ID | Finding | Impact | Severity | Recommendation | v3 section |
| --- | --- | --- | --- | --- | --- |
| G1 | No evidence or sizing of the problem; the sample numbers in the catalogue are illustrative only | Can't justify investment or prioritise | Critical | Run a 2-week discovery spike on 5–10 volunteers' logs to set a baseline; add a sizing model with labelled assumptions | §1.4, §15 |
| G2 | Root cause given as "people don't read the docs" | Leads to a "docs delivery" product instead of a feedback product | High | Reframe around 5 causes: invisible patterns, generic guidance, wrong moment, fixes that don't stick, no measurement | §1.2 |
| G3 | Individual and organisation pains are mixed | The person running it is not the one who pays for tokens; the report leads with tokens | High | Split value: individuals get time and less frustration; the org gets spend and evidence that training works. The report leads with time and turns | §1.3, §2.1 |
| G4 | No problem hypotheses with pass/fail tests | No way to stop or pivot | High | Add H1–H4 with validation method and threshold | §1.5 |
| G5 | Alternatives not analysed (docs, training, admin analytics, Vibe Wrapped) | Unclear why this product is needed | Medium | Add "why current options fail" | §1.6 |

### 4.2 Solution and scope

| ID | Finding | Impact | Severity | Recommendation | v3 section |
| --- | --- | --- | --- | --- | --- |
| G6 | 54 cards in phase 1; the report opens on a large dashboard | Overload: people skim and leave, repeating the docs problem | Critical | Summary page with every finding ranked and the top 3 marked first; progressive disclosure; tiered releases | §2.4, §2.5, §11 |
| G7 | "Task", "correction", "completed", "working result" undefined | Core metrics are unstable and can't be tested | Critical | Add a glossary with exact detection rules; validate task segmentation in the spike | §7 |
| G8 | Feasibility not assessed; Blind accepts, Undone edits, Rework, Time to result and Learning need git history, ground truth or several months of data | Cards that can't be built, or that mislead | Critical | Tag every card by source: Exact, Heuristic, Judged or Needs git; move unreliable cards to Release 3 | §11 |
| G9 | No habit loop: a monthly report with no follow-through | Usage drops after the first look | High | Top 3 priority actions each month, measured first in the next run; optional monthly reminder with consent | §2.3, FR19–FR21 |
| G10 | P3 (non-developers) get developer cards (tests, lint, builds) | Irrelevant advice, lost trust | Medium | Cards declare who they apply to; cards that don't apply are hidden, not shown as failures | FR22 |
| G11 | Feature discovery for new adopters (v1 UC4) was dropped in v2 | P2 loses their main value | Medium | Restore it as a use case and a starter report for low-data users | UC9, FR23 |
| G12 | Chrome is hard-coded | Needless constraint | Medium | Open in the default browser; self-contained file | FR10 |

### 4.3 Trust and accuracy

| ID | Finding | Impact | Severity | Recommendation | v3 section |
| --- | --- | --- | --- | --- | --- |
| G13 | Heuristics and Claude's judgements are not validated | Wrong advice presented with confidence | Critical | Precision target ≥ 80% on a labelled set before a card shows at normal confidence; otherwise it is marked "experimental" | NFR6, §17 |
| G14 | Metric definitions are not versioned | A definition change looks like progress or decline | High | Every snapshot stores metric and rubric versions; trends only compare the same version | FR16, NFR7 |
| G15 | Savings double-count (Cost of corrections, Corrections per task and Long loops count the same turns) and assume 100% of the gap can be closed | Inflated "potential savings" destroys trust | High | Assign each turn to one primary cause; apply an achievability factor; show a range | §12 |
| G16 | "Prompts and code never leave the machine" is inaccurate: the Reason step sends sampled prompts to Claude | Credibility and compliance risk | High | Precise wording: processed only by the Claude model the person already uses, under the same account and terms; no other service | NFR1 |
| G17 | Secrets in prompts can appear in report snippets | Leaks into a local HTML file people may share | High | Redact secrets in snippets; store the report with user-only file permissions; let people exclude projects or dates | FR24, NFR2 |
| G18 | The skill's own token cost is not limited | A token-saving tool that burns tokens | Medium | Budget per run; the report shows what the run cost | NFR9 |

### 4.4 Fix for good (safety)

| ID | Finding | Impact | Severity | Recommendation | v3 section |
| --- | --- | --- | --- | --- | --- |
| G19 | No choice between personal and project scope; project CLAUDE.md and settings are shared through git | One person's fix silently changes teammates' setup | High | Default to personal scope (`~/.claude/CLAUDE.md`, `CLAUDE.local.md`, user settings); project scope only when chosen, with a warning | FR14 |
| G20 | No backup or undo; allow rules could be broader than needed; hooks could break workflows | Risky writes | High | Show the diff, back up, one-step undo, allow rules limited to exact commands seen, hooks shown in full and dry-run first | FR14, FR25 |

### 4.5 Measurement and delivery

| ID | Finding | Impact | Severity | Recommendation | v3 section |
| --- | --- | --- | --- | --- | --- |
| G21 | No measures of the product itself (activation, fix acceptance, usefulness) | Can't tell if the skill works | High | Add product health measures | §3.2 |
| G22 | Improvement can't be attributed: learning curve and task mix also change | Over-claimed impact | Medium | Staggered pilot rollout as a comparison group; compare like-for-like task kinds | §3.3 |
| G23 | No discovery, pilot, rollout plan, owners or RACI; doc rules refresh (v1 UC14) has no owner | Stalls after the build | High | Add delivery plan with exit criteria and RACI | §15, §16 |
| G24 | Data gaps not stated: claude.ai/code web sessions, other machines, Windows/WSL paths, non-English prompts | Wrong expectations | Medium | State coverage limits; per-machine snapshots | §14 |
| G25 | Functional requirements lost the use-case column | Weak traceability | Medium | Restore requirement → use case mapping | §9 |
| G26 | No accessibility requirement | Excludes some users | Medium | WCAG 2.1 AA for the report | NFR11 |

## 5. Strategic direction: five pillars

**Positioning.** *For Claude Code users who want to get more done with less back-and-forth, Usage Coach is a private coach that turns their own logs into a ranked list of improvements, with the 3 that matter most marked first, and fixes repeated problems in their setup for good. Unlike docs and training, it is about their own work, shows its evidence, and makes the fix with them.*

| Pillar | Direction | What changes |
| --- | --- | --- |
| 1. Priority before coverage | Coach by priority, not by volume | Every finding ranked by saving × confidence × ease; top 3 marked first; full catalogue behind it |
| 2. Trust by engineering | Every number is exact, labelled and checked | Card source tags, validated heuristics, versioned metrics, deduplicated savings with ranges, accurate privacy wording, secret redaction |
| 3. Fix for good as the core | The differentiator moves to the centre | Fix queue on page one; safe writes (scope, diff, backup, undo, least privilege); recheck that shows New, Watching, Fixed |
| 4. Habit loop | From one look to monthly improvement | Last month's top 3 rechecked first in the next run; optional reminder; quarter view tells the progress story |
| 5. Phase 2 readiness without risk | Design the data now, share nothing now | Versioned, documented, numbers-only snapshot format that a person can later choose to share |

## 6. Metric triage (summary)

Every card is tagged in [requirements-v3.md §11](requirements-v3.md). Summary:

| Release | Cards | Rule |
| --- | --- | --- |
| R1 (pilot) | 26 | Exact from logs or config, or a key heuristic or judgement validated in discovery |
| R2 | 23 | Claude's rubric judgements and secondary heuristics, after validation in the pilot |
| R3 | 5 | Need git history, ground truth or several months: Blind accepts, Undone edits, Rework, Time to result, Learning |

The logs confirm most R1 cards are feasible. A local session file includes token usage with cache reads and writes, model, effort, permission mode, permission decisions, sidechain (subagent) markers, working directory, git branch, entry point, version and timestamps. It also contains more than 15 record types, so the format clearly changes often. That confirms the need for a tolerant parser (FR1).

## 7. Decisions

Recorded on Dec 13, 2026, and applied in [requirements-v3.md §18](requirements-v3.md).

| # | Question | Decision |
| --- | --- | --- |
| 1 | Release 1 scope | 26-card R1 cut accepted, subject to a card-by-card check in [release1-cards-review.md](release1-cards-review.md) |
| 2 | Focus actions | No monthly limit: every finding is shown in priority order, and the top 3 are marked as where to start |
| 3 | Fix scope default | Personal by default; project only when the person chooses it |
| 4 | Savings method | 50% achievability factor, shown as a 25–75% range |
| 5–6 | Owners, InfoSec sign-off, pilot teams | Organisation questions, moved to phase 2. Phase 1 targets individuals; the pilot uses opt-in volunteers from any team |

**Still open:** the final R1 card list, the skill name, whether goals are editable, levels per AI-usage dimension, the run token budget, and who acts as skill maintainer.
