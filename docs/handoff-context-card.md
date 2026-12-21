# Hand-off: tightening the metrics — next is X2 (Context card)

Written 22 Dec 2026 at the end of the session that finished Steering (S1–S5), Planning and checking (C1–C6) and X1. To continue, from any Claude account, start a new chat in this project with:

> Read @docs/handoff-context-card.md and @docs/metric-tightening-plan.md, then start X2.

## What we are doing

Tightening every sub-parameter in [parameters-9-main-43-sub.md](parameters-9-main-43-sub.md) so that each is measurable, explainable and backed by the person's own history: a number from a known source, a fixed rule, a level band, a cost ("what it cost you"), and a real example. The plan, the spec of every finished metric and the status table are in [metric-tightening-plan.md](metric-tightening-plan.md). Two metrics were retired (C2, C6), so the list is now **41**; the other IDs are not renumbered.

## The product

**Usage Coach** is a Claude Code plugin (in `plugins/usage-coach/`). It reads a person's own Claude Code logs on their computer (`~/.claude/projects/*/*.jsonl`), has Claude review their chats against a short guide, and opens a private HTML report. The report groups the metrics into 9 cards (Prompting, Steering, Planning and checking, Context, Project memory, Automation and model, Results, Safety, Delivery). Each metric shows a level (Basic, Practicing, Advanced), a target, why it matters for this person, their own examples, and a tip. See [the plugin README](../plugins/usage-coach/README.md).

The user runs it on their own logs, and we tighten each metric so that its number, its "why" and its examples are true to what happened in their chats.

**Methods** (see the plan's spec template): **E** is an exact count from the logs, in code, with no token cost. **H** is a rule in code. **J** is a question Claude answers while reviewing a chat; the answer is saved and reused.

## Where the code is

Run everything from `usage-coach/` (the git repo, inside `/Users/ideas2it/Documents/Claude Usage Coach/`).

| Part | File |
|---|---|
| Metric definitions: name, card, counted text, bands, `mixed`, `METRIC_VERSION` | `plugins/usage-coach/scripts/usage_coach/goals.py` (`METRICS`) |
| Numbers, why text and examples | `plugins/usage-coach/scripts/usage_coach/metrics.py`: `_from_reviews` (anything per task or using the review), `_from_work` (per chat, from what Claude did), `_count` (simple per-chat counts) |
| Reading the logs | `logs.py` (chats, messages, compactions, cache), `work.py` (files, plan mode, checks, commits per message), `safety.py`, `setup.py` (CLAUDE.md, MCP servers, skills, hooks), `delivery.py` (git) |
| Chat review: pages, review lines, `REVIEW_VERSION` (4) | `review.py`, and the guide Claude reads in `plugins/usage-coach/skills/usage-coach/` (`SKILL.md`, `reference/review-guide.md`) |
| Report page | `report.py` (`REWRITE` lists the metrics whose examples get a "better" rewrite) |
| Feature guide text for each metric | `plugins/usage-coach/data/feature-guide.json` |
| Demo person used by the tests | `tools/demo_persona.py` (`test_demo.py` checks each card's planned level) |
| Tests | `tests/usage-coach/` (`test_units.py` for metrics, `test_work.py` for the log reader, `test_flow.py` checks the docs and README match `METRICS`) |
| Docs kept in step | `docs/parameters-9-main-43-sub.md` (one row per metric; the file name still says 43), `plugins/usage-coach/README.md` (card list), `CLAUDE.md` |

**Changing a metric usually touches:** its entry in `goals.py`, its code in `metrics.py` (and `work.py`/`logs.py` when it needs new log fields, which means a re-collect), its tests, its row in the parameters doc, its spec in the plan, and `METRIC_VERSION`. **Retiring a metric** also touches `feature-guide.json`, the demo persona, the README card list, the counts in the parameters doc and `CLAUDE.md`, and the count tests in `test_units.py`.

Instructions that apply: `usage-coach/CLAUDE.md` ("production grade with tests", follow the plan) and `/Users/ideas2it/Documents/Claude Usage Coach/CLAUDE.md`, which is outside the repo ("Always write production grade files. when you write something ask questions if you are not sure.").

## How we work (agreed with the user)

1. **One metric at a time.** First show how it is counted today and what the user's real logs say, using code only (no review run). Then propose the change as a short "today vs after the change" table with examples from the user's own chats. Judge by impact, not presence.
2. **Build nothing until the user says "go".** Then write the agreed spec into the plan (a "### Xn · Name (agreed date)" table, and set the status row to "In progress").
3. **Build it to production grade, with tests.** Run `python3 -m pytest tests -q` from `usage-coach/` (250 tests pass at `87c4923`).
4. **Check it on the saved sample** (0 tokens for code-only metrics), and record the result as a "Real-log check" row in the spec. Set the status to "Done".
5. **Commit that metric's files only**, with a message that says what changed and why. End it with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Leave the untracked docs in `docs/` alone. Push only when the user asks.
6. When a rule is unclear, ask one question with buttons. Don't guess. If a metric turns out to measure nothing the person can change, offer to retire it (as C2 and C6 were), with the evidence.
7. Raise `METRIC_VERSION` in `goals.py` for each metric whose definition changes (it is **23** now), with a note in its comment.

## Cost rules (the user cares about tokens)

- Code-only (E) metrics cost nothing to check. One review pass of a chat answers every judged (J) metric at once.
- The review version stays **4**. Raise it only once, after all judged metrics are tightened (each raise re-reads every chat, about 500k tokens a month). Changes saved for that raise are in the plan under "Saved for the one-time review raise".
- Say the token cost before any review run, and check on a small sample, not the whole month.
- Keep check data in `/Users/ideas2it/Documents/Claude Usage Coach/verify-data/`, outside git. Never in the session scratchpad.

## Where things stand

| Card | Status |
|---|---|
| 1 Prompting (P1–P6) | Done |
| 2 Steering (S1–S5) | Done (`df8ccef` … `87c15c9`) |
| 3 Planning and checking | Done: C1, C3, C4, C5 tightened; C2 and C6 retired (`98f69cd` … `cd193f4`) |
| 4 Context | X1 done (`87c4923`). **Next: X2 Cold restarts**, then X3 Cache breaks, X4 Cache efficiency, X5 Unused MCP servers, X6 Side work delegated |
| 5 Project memory (M1–M5) | Not started. M4 and M5 are judged (J): they need review tokens |
| 6 Automation and model (A1–A5) | Not started. A2 is judged (H) |
| 7 Results (R1–R2) | Not started. R2 Time to result now counts the first *passing* check (side effect of C5) |
| 8 Safety (F1–F4) | Not started |
| 9 Delivery (D1–D4) | Not started |

All work is on branch `nine-parameter-cards`, pushed to the `work` remote (`github.com/Hariharan27/usage-coach`).

## Shared building blocks (reuse them)

- **Tasks:** P1's `task N:` review lines mark the messages that start a task. A task runs from its first message to the next task in the same chat. C1, C3, C4, C5 and X1 count per task this way (see `task_turns` and `next_start` in `metrics._from_reviews`).
- **Per-message work** (`Turn.work`, from `work.new_request`): `files`, `opened`, `searchesFirst`, `edited` (files changed in that round), `plan` (plan mode before its first change), `codeChangedAt` (last code-file change), `checks` (each test/lint/build with `at`, `passed`, and `says`, the failure line).
- **Code files:** `work.CODE_FILES` and `is_code()`. Docs, HTML, CSS, JSON and YAML are not code.
- **Check failures:** `work.FAILURE` and `failure_in()` read the output, since piping through `tail` or `grep` hides the command's error.
- **Compactions:** `Session.compactions`: `at`, `before` (tokens) and `dropped` for each automatic shortening.
- **Corrections:** `_correction_owners` gives each correction to the latest task before it; `corrected_on[task]` counts them. "You then corrected Claude N times on this task." is the usual cost line.
- **`COMPARE_MINIMUM = 5`:** a cost comparison shows only with 5 or more on each side, and only when the side without the habit did worse.
- **Evidence:** `Evidence(item, happened, cost)`; examples are shown costliest first, then newest. The why and examples show only when the metric needs work.
- **Files skipped:** edits in Claude's scratchpad or temp folders are not project work and are left out.

## The saved sample (in `verify-data/`)

9 reviewed chats (5 pages). Their reviews are saved, so code-only checks cost nothing.

- **Re-collect** after a log-reader change (keeps the reviews; 0 tokens), from `usage-coach/plugins/usage-coach/scripts`:
  `python3 cli.py collect --data "/Users/ideas2it/Documents/Claude Usage Coach/verify-data" --no-insights --no-open`
  Back up `verify-data/work/run.json` first (as `run.before-<metric>.json`).
- **Check a metric:** `verify-data/scripts/<metric>_after.py` (for example `x1_after.py`), run as `python3 "<script>" "$PWD" "/Users/ideas2it/Documents/Claude Usage Coach/verify-data"` from the same folder. Copy one and change the metric id for a new metric. Probes that read the raw logs in `~/.claude/projects/` are there too (`c4_probe.py`, `c5_probe.py`, `c6_probe.py`).
- After each change, run all the `*_after.py` scripts to confirm the finished metrics give the same results.

**On another computer:** `verify-data/` and the logs are not in git. Copy the whole `verify-data/` folder across, or build a new sample there: `collect` is free, but reviewing chats costs tokens (say how many before running it).

## Results so far (user's sample)

| Metric | Result |
|---|---|
| S1 Corrections per task | 2.1 per 10 tasks, Advanced |
| S2 Long loops | 0%, Advanced |
| S3 Early stops | 33%, Practicing |
| S4 Correction quality | 86%, Advanced |
| S5 Fresh restart | Not enough data (0 stuck tasks) |
| C1 Plan before big changes | 43%, Practicing (3 of 7 big tasks) |
| C3 Change size | 4.8%, Advanced (1 of 21 tasks) |
| C4 Checked changes | 60%, Advanced (9 of 15 tasks) |
| C5 Ended green | 100%, Advanced (16 tasks) |
| X1 Overlong sessions | 22% of the sample, Practicing; month 18% (16 of 89 chats) |

## Open items

- **P1, later:** rule problems 2–4 in the plan (new task vs next step, problem-only messages counted as "goal yes", pasted documents with no words of the person's own).
- **Review raise:** S4 (a correction line for every message after a stop) and S5 (drop the unused `restart:` line) are saved for the one-time raise.
- **Old docs:** `docs/requirements-v4.md`, `docs/claude-usage-parameters*.md` and `docs/user-journey.*` still list C2 and C6. They are older documents and were left as they are.
- **Possible speed-up:** let `chats`/`review` hand out several pages at once, so reviews can run in parallel.

## User preferences

- Short, plain answers. A short "yes or no" when asked for one.
- Show "today vs after" with the user's real examples before building, and paste the full spec in the chat, not just a file link.
- One parameter at a time; impact over presence.
- Be open about token cost before spending it, and keep it low.
- Ask when unsure (project CLAUDE.md: "Always write production grade files. when you write something ask questions if you are not sure").
