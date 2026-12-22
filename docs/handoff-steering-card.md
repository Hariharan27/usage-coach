# Hand-off: tightening the 43 metrics — next is the Steering card

Written 21 Dec 2026 at the end of the session that finished the Prompting card (P1–P6). Start a new chat with:

> Read @docs/handoff-steering-card.md and @docs/metric-tightening-plan.md, then start S1.

**Earlier chat:** session `6125ae7b-819e-487c-b533-d3d2d79e6e99`. In the desktop app it is in the sidebar of this project. In a terminal, run `claude --resume 6125ae7b-819e-487c-b533-d3d2d79e6e99` from `/Users/ideas2it/Documents/Claude Usage Coach`.

## What we are doing

Tightening each of the 43 sub-parameters in [parameters-9-main-43-sub.md](parameters-9-main-43-sub.md) so that every one is measurable, explainable, and backed by the person's own history. That means a number from a known source, a fixed rule, a level band, a cost ("what it cost you"), and a real example with a rewrite. The full plan, the spec of every finished metric, and the status table are in [metric-tightening-plan.md](metric-tightening-plan.md).

## How we work (agreed with the user)

1. **One metric at a time.** Explain it in short, plain text: a "today vs after the change" table, with examples from the user's own logs. Judge it by its impact, not just whether something is present.
2. **Wait for "go".** Then write the agreed spec into the plan before building anything.
3. **Build it to production grade, with tests.** The project CLAUDE.md requires this. Run `python3 -m pytest tests -q` from `usage-coach/`.
4. **Check it on real logs** (see the cost rules below), and record the result in the plan.
5. **Commit that metric's files only.** End the message with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Leave the other untracked docs in `docs/` alone, then move to the next metric.
6. When a rule is unclear, ask one question with buttons. Don't guess.

## Cost rules (the user cares about tokens)

- One review pass of a chat answers every judged (J) metric at once. Code-only (E) metrics cost no tokens.
- The review version is **4**. Raise it only once, after all the judged metrics are tightened, because every raise makes the next run re-read every chat (~500k tokens for a month).
- Check a metric on a **5-page sample**, not the whole month. Look at how long the chats are before you estimate the cost: one 3-chat re-review cost about 76k tokens, not the "few thousand" I had guessed.
- Keep check data in `/Users/ideas2it/Documents/Claude Usage Coach/verify-data/`, which is outside git and lasts. Never use the session scratchpad: the P1 review answers (~250k tokens) were lost there once.

## Where things stand

| Card | Status |
|---|---|
| 1 Prompting (P1–P6) | **Done**: commits `33c4d81` … `c063ee7` |
| 2 Steering (S1–S5) | **Next**: start with S1 Corrections per session |
| 3–9 | Not started |

**Shared building blocks made during Prompting** (reuse them):
- **Review lines** (review version 4): `task N: goal yes|no, done yes|no` for each message that starts a new task; `style N: example yes|no` for each format ask; `bundled N: missed yes|no`; `correction N: clear|vague`. The old chat-level `goal:`, `done:` and `example:` lines are gone.
- `metrics._corrections_per_task(starts, corrections)`: each correction belongs to the latest task (or format ask) started before it in the same chat. Use it for "what it cost" lines.
- `COMPARE_MINIMUM = 5`: a cost comparison shows only with 5 or more on each side, and only when the side without the habit really did worse.
- `Session.continued`: the chat goes on from earlier work (begun before the period, resumed, or opened with a continuation summary). Its first message is not a new task.
- `Turn.work`: for each message, `files` (Claude searched, read or changed files) and `searchesFirst` (searches before it first opened a file).
- `Turn.paste_chars` and `Turn.paste_kind` (log, code or document).
- `Evidence.cost`: examples are shown costliest first, then newest.
- The metric version is **11**. Raise it for each metric whose definition changes.

**Saved sample** in `verify-data/` (9 chats, 5 pages, already reviewed with the new task, style and bundled lines):
- Work out the judged metrics on it with `python3 "../../../verify-data/scripts/judged_result.py" "$PWD" "/Users/ideas2it/Documents/Claude Usage Coach/verify-data"`, run from `usage-coach/plugins/usage-coach/scripts`. Edit the metric ids in the script for the Steering metrics.
- The skill's own commands, with `--data "/Users/ideas2it/Documents/Claude Usage Coach/verify-data" --no-insights --no-open`, are `collect`, `guide`, `chats` and `review`. A re-collect keeps the saved reviews.

## Results so far (user's last 30 days)

| Metric | Result | Note |
|---|---|---|
| P1 Goal stated | 52% Practicing (122 tasks) | Same corrections with and without a goal, so no cost line |
| P2 Context given | 8% Basic | 1.6 searches before starting without a file, 0.4 with one |
| P3 Definition of done | 7% Basic (sample) | Too few tasks with a finish line for a cost line |
| P4 Example shown | 0% Basic (sample, 8 asks) | Short "make it short" asks are counted (user's decision) |
| P5 Bundled asks | 0% Advanced (sample) | Divided by work requests, not by every message |
| P6 Long pastes | 0.4% Advanced | ~154k tokens re-read; one requirements doc alone ~104k |

## Open items carried forward

- **P1, later:** rule problems 2–4 are in the plan: new task vs next step, problem-only messages counted as "goal yes", and pasted documents with no words of the person's own.
- **X1:** flag several unrelated tasks in one chat under Context, not under P1.
- **S5:** its examples quote the chat's first message, not the message where the user should have restarted. This is the same bug fixed in P4; fix it when we reach S5.
- **Possible speed-up:** let `chats`/`review` hand out several pages at once, so reviews can run in parallel.

## User preferences seen in this session

- Short answers, and a short "yes or no" when asked for one. Show "today vs after" with real examples before building.
- Paste the full updated spec in the chat, not just a file link.
- Be open about token cost before spending it, and keep it low.
