# Metric tightening plan (43 sub-parameters, now 37: C2, C6, X4, X5, M3 and A3 retired)

21 Dec 2026. The working plan for tightening every sub-parameter in
[parameters-9-main-43-sub.md](parameters-9-main-43-sub.md), one at a time, before and while refactoring the `usage-coach` skill.

> **About the examples:** the numbers in the checks below come from real logs. The quoted messages, chat topics and project names are made-up stand-ins, because the originals are private.

## Goal

Every sub-parameter must be **measurable, explainable and backed by the person's own history**:
a number from a known source, a fixed counting rule, a level band, and one real example from
their logs, with a rewrite that shows how to use Claude better next time.

## How we work

1. **Discuss**: one metric per round, in short plain text. Judge impact, not just presence.
2. **Agree**: write the agreed spec for that metric into this file (template below). Nothing is built before this.
3. **Implement**: change the skill code and the review guide for that metric only. Production grade, with tests.
4. **Verify**: run it on real logs, and check the number and the example against what happened in the chats.
5. **Commit**: one commit per metric. Then mark it done in the status table and move to the next.

## Spec template (filled in per metric)

| Field | What to decide |
|---|---|
| Source | Logs, Insights, Config, Git or GitHub, and the exact fields or events read |
| Method | E (exact count), H (rule in code) or J (yes/no question to Claude, answer saved) |
| Unit and denominator | What one instance is (a first prompt, a session, a correction), and what is excluded |
| Counting rule or rubric | For E/H: the exact rule. For J: the question, with yes/no examples and edge cases |
| Bands | Basic, Practicing, Advanced, and which bars are still *proposed* |
| Minimum data | Instances needed before a level is shown (default 5) |
| Impact link | Which cost it explains (extra corrections, re-asks, time, tokens) and how we show it |
| Evidence | Which instance is quoted as the example, and how the rewrite is written |
| Tests | Unit cases (including edge cases) and the real-log check |
| Open questions | Anything still undecided |

## Cost rules

- One review pass of a chat answers every judged metric at once. Code-only metrics cost no tokens.
- Raise the review version once, after all the judged metrics are tightened, not for each metric: every raise means reading every chat again.
- Check a metric on a sample of about 5 pages, not the whole month, unless the rule needs it.
- Keep check data in a folder that lasts (not the session scratchpad), so review answers are not lost: `verify-data/` beside the repo, outside git.

## Saved for the one-time review raise

Review-guide changes that need every chat read again. They wait until all the judged metrics are tightened, then go in together with one raise of the review version.

- **S4 (21 Dec):** give every message sent right after a stop (Esc or a refused tool) a `correction` line, `clear` or `vague`. Today such a message often has none, so S3 counts it as a redirect but S4 can't judge how clear it was.
- **S5 (21 Dec):** drop the chat-level `restart: yes|no|none` line. S5 is now worked out from the correction lines and the chat times, so the line is read but not used.
- **S1/S2 task grouping (21 Dec):** each `correction` line names the task it belongs to, e.g. `correction 9: clear, task 1`. Today code gives a correction to the latest task started before it, so going back to an earlier task ("the login from before is still broken") charges the wrong task. Also count corrections in a continued chat that come before its first counted task, which are dropped today. Affects S1, S2, S3, S5 and P1's impact line (all use `_corrections_per_task`). **Verify at the end:** on the real-log sample, compare per-task corrections and loops before and after, and spot-check that each correction's task is right.
- **A2 (22 Dec):** don't mark a `routine` on a short yes to Claude's own offer ("Yes, go ahead and push it" after Claude asked whether to push). The person typed no steps, so it is not a routine they repeat. Today one of the 4 messages behind "Commit, push and open or update the PR" is such a yes; the routine still shows in 2 chats without it.
- **P1 (24 Dec):** have the review mark requests that are only git steps, in any language, and drop the English word rule in code (`is_git_only`).

## Later (lowest priority, after the review raise)

Cost-only changes. They don't change any number, so they wait until every metric is tightened and the review raise is done and verified.

- **Review only new messages (21 Dec):** today a chat's key is its first and last message ID, so a chat continued after a run gets a new key and is reviewed again in full (or its whole last part, for a long chat). Instead, keep the parts already reviewed with their keys and answers, and put only the new messages in a new part, with the last few earlier messages shown as context (as long chats are split today). Also drop saved reviews that no longer match any chat, so `reviews.json` doesn't grow. Fits with the S1/S2 task-grouping fix, which lets a new correction name an earlier task. **Verify:** two runs in a row; the second reviews only the new messages and the old chats' numbers don't change.

## Order

We go card by card, in the report's order:
Prompting → Steering → Planning and checking → Context → Project memory → Automation and model → Results → Safety → Delivery.

## Status

| # | Sub-parameter | Method | Status |
|---|---|---|---|
| P1 | Goal stated | J + H | v2 done (24 Dec): costliest examples first, cost line only for a real gap, git-only requests left out. Later: rule problems 2–4 |
| P2 | Context given | E + J | Done (21 Dec) |
| P3 | Definition of done | J | Done (21 Dec) |
| P4 | Example shown | J | Done (21 Dec) |
| P5 | Bundled asks | J + E | Done (21 Dec) |
| P6 | Long pastes | E | Done (21 Dec) — Prompting card complete |
| S1 | Corrections per task | J + E | Done (21 Dec) |
| S2 | Long loops | J + E | Done (21 Dec) |
| S3 | Early stops | J + E | Done (21 Dec) |
| S4 | Correction quality | J | Done (21 Dec) |
| S5 | Fresh restart | J + E | Done (21 Dec) — Steering card complete |
| C1 | Plan before big changes | J + E | Done (21 Dec) |
| C2 | Explore before edit | — | Retired (21 Dec) |
| C3 | Change size | J + E | Done (21 Dec) |
| C4 | Checked changes | J + E | Done (22 Dec) |
| C5 | Ended green | J + E | Done (22 Dec) |
| C6 | Tool errors | — | Retired (22 Dec) |
| X1 | Overlong sessions | E (+ J for the task count) | Done (22 Dec) |
| X2 | Cold restarts | E | Done (22 Dec) |
| X3 | Cache breaks | E | Done (22 Dec) |
| X4 | Cache efficiency | — | Retired (22 Dec) |
| X5 | Unused MCP servers | — | Retired (22 Dec) |
| X6 | Side work delegated | E | Done (22 Dec) |
| M1 | CLAUDE.md coverage | E | Done (22 Dec) |
| M2 | CLAUDE.md health | E | Done (22 Dec) |
| M3 | Kept up to date | — | Retired (22 Dec) |
| M4 | Repeated instructions | H + J | Done (22 Dec) |
| M5 | Repeated mistakes | J | Done (22 Dec) |
| A1 | Power features used | E | Done (22 Dec) |
| A2 | Repeated steps | J + H | Done (22 Dec) |
| A3 | Skills and hooks in use | — | Retired (22 Dec) |
| A4 | Headless runs | E | Done (22 Dec) |
| A5 | Model fit | E + J | Done (22 Dec) — Automation and model card complete |
| R1 | Work committed | E | Done (22 Dec) |
| R2 | Time to result | E | Done (22 Dec) |
| F1 | Skip-permissions mode | E | Done (22 Dec) |
| F2 | Risky allow rules | E | Done (22 Dec) |
| F3 | Secret files touched | E + H | Done (22 Dec) |
| F4 | Destructive commands | E + H | Done (22 Dec) |
| D1 | Deployment frequency | E + H | Built with tests (22 Dec); Project A checked at Level 3 (30, not 92); Level 1 needs a Jenkins token to verify; committed 5a62d02 |
| D2 | Lead time for changes | E + H | Built with tests (22 Dec); Project A at Level 3: 71 hours over 93 commits; split needs a Jenkins token to verify; committed 7eed4e3 |
| D3 | Change failure rate | E + H | Built with tests (22 Dec) to [dora-change-failure-rate-v2.md](dora-change-failure-rate-v2.md); Project A at Level 3: no failure found by the default rule (fix: hint, 20 commits), 8 of 30 with `keywords: fix:`; rollbacks need a Jenkins token to verify; committed 1b95e4c |
| D4 | Time to restore service | E + H | Built with tests (22 Dec) to [dora-time-to-restore-v2.md](dora-time-to-restore-v2.md); Project A at Level 3: nothing to restore by the default rule; with `keywords: fix:` 24 hours over 8 restores, two checked by hand; rollbacks and incidents need a Jenkins token or GitHub to verify; committed 7423b81 |

D1–D4 are parked (24 Dec): the `/usage-coach:dora` command is hidden, and its code and tests stay. See [parked/dora](../parked/dora/README.md).

## Agreed specs

(Each metric's filled-in template is added here once agreed.)

### D1 · Deployment frequency: evidence levels (agreed 22 Dec 2026)

Full requirement: [dora-deployment-frequency-v2.md](dora-deployment-frequency-v2.md). Why: on Project A, v1 counted 92 commits on main as releases (7.16 a week, Advanced), against 30 merged PRs and manual Jenkins deploys to DEV.

| Field | Decision |
|---|---|
| Source | Level 1: CI/CD run history (GitHub Actions runs or Jenkins builds). Level 2: pipeline trigger from the workflow YAML or Jenkinsfile, plus git. Level 3: local git plus the person's answers. Highest readable level wins; access is checked first |
| Method | E at Level 1; H at Levels 2 and 3 |
| Unit and denominator | One successful deploy of **new** code (commit differs from the last successful deploy) to the **one** environment the person picks (production suggested; DEV-only is measured and labelled). Failed or aborted runs never count. A release ships every commit since the last one. Releases in 90 days ÷ 12.86 weeks |
| Counting rule | Level 2 and 3 count merge or push events in git (a merge commit, or first-parent commits sharing one committer time), not individual commits. A manual-only pipeline can't be inferred from git, so it drops to Level 3 with a "probably fewer" note |
| Bands | Kept (Advanced over 7 a week, Practicing 1–7, Basic under 1); revisit later |
| Minimum data | 1 release for now (unchanged), note under 5; revisit later. 0 releases = 0 a week, Basic |
| Access | Jenkins: URL and job saved in setup; `JENKINS_USER` and `JENKINS_TOKEN` read from the environment, never saved; read-only build-list call. GitHub: the person's own `gh` sign-in |
| Evidence | The report shows the level and source label, the environment, releases and commits shipped |
| Tests | See the full requirement; real check on Project A (expect 30 events at Level 3, not 92) |
| Decided | Jenkins UNSTABLE with only post-deploy steps failed (Project A's APK case) = a release for D1 and a failure for D3, for any Jenkins job with this pattern; other UNSTABLE builds still open. http Jenkins only on private and localhost addresses, otherwise https |

### D2 · Lead time for changes: per commit, to the deploy (agreed 22 Dec 2026)

Full requirement: [dora-lead-time-v2.md](dora-lead-time-v2.md). Builds on D1's releases, evidence levels, environment and new-code rule.

| Field | Decision |
|---|---|
| Source | D1's releases and their commit ranges; local git for author times; GitHub PR commits for squash merges, only when the project's answers already read GitHub |
| Method | E at Level 1; H at Levels 2 and 3 |
| Unit and denominator | One commit shipped by a release of new code, counted once, by the first release that shipped it. Merge commits carry no work and are left out. The first release ever adds nothing |
| Rule | Lead = release time − author time (a squash merge with GitHub read: its PR's first commit), never below 0. At Levels 2 and 3 a commit written and committed straight on the branch within a minute is left out; at Level 1 it is kept. No cap on old commits |
| Value | Median over the commits, in hours. At Level 1 also two separate medians: writing → merged, merged → deployed |
| Bands | Kept: Advanced under 24 hours, Practicing 24–168, Basic over 168; revisit later |
| Minimum data | 3 commits |
| With/without Claude | Per commit: yours with Claude when `Attribution.assisted` marks it |
| Evidence | D1's evidence line; manual pipelines note that real lead time is probably longer; squash fallback note |

### D4 · Time to restore service: ends at the deploy that restored service (agreed 22 Dec 2026)

Full requirement: [dora-time-to-restore-v2.md](dora-time-to-restore-v2.md). Builds on D1's releases, D2's commit → release mapping and D3's failures and signals; reads nothing new.

| Field | Decision |
|---|---|
| Source | D1 v2 releases and run history, D2 v2 first release that shipped each commit, D3 v2 failures and their signals, incident issues (all already read) |
| Method | E for rollbacks, deploy-then-broke, linked reverts and incidents; H for the unlinked fix rule |
| Unit | One failed release from D3 v2 that has been restored |
| Rule | Start: the failed release's deploy. End by signal: rollback → the rollback deploy; deploy-then-broke → the next good deploy; revert or fix rule → the release that first shipped it; incident → issue closed. Earliest end when several signals; never below 0. The `restore` setup question is removed; old answers ignored with a note |
| Value | Median hours over restored failures |
| Bands | Kept: Advanced under 1 hour, Practicing 1–24, Basic over 24 |
| Minimum data | Times from 1 restore; median and band need 3 |
| Still broken | Not in the median; shown with how long open, and a note when longer than the median |
| With/without Claude | By the fix's side (the revert or fix commit that shipped the restore); restores with no fix commit left out with a count; 3 per side |
| Evidence | D1's level and source, environment, restores by signal, open failures |
| Version | `DORA_VERSION` 5 |

### D1–D4 · Delivery split: team, you with Claude, you without Claude (agreed 22 Dec 2026)

The parameters doc asks for DORA "shown for the person and the team, split into Claude-assisted and other changes". `/usage-coach:dora` measured only the whole team, from git. This adds the split, for anyone who wants to see whether Claude speeds up their own delivery: the team numbers stay the measure, and the split shows the difference.

| Field | Decision |
|---|---|
| Source, method | Git · E, plus Logs · E for which commits Claude helped with. GitHub only for the release and failure answers, as before |
| Your commit | Its author email is your `git config user.email` in that repository. Compared in memory; no email is kept |
| Claude-assisted commit | Any of three signs: (1) Claude made it in one of your chats: a successful `git commit` in a chat in that repository, and a commit there committed or written within 2 minutes of it (written time too, since a rebase or cherry-pick keeps it); (2) its message has a `Co-Authored-By: Claude` line (looked at in memory, never kept); (3) you made it, and it touches a file Claude changed in one of your chats in the 24 hours before |
| Claude-assisted release | A release with at least one Claude-assisted commit among what it shipped (on a branch: the merge's branch commits and the merge itself; for tags and deployments: the commits since the release before) |
| Groups | **Team**: every release (unchanged). **You with Claude**: releases with a commit of yours that was Claude-assisted. **You without Claude**: releases with a commit of yours and none Claude-assisted. Your releases with Claude can't be told apart for anyone else: the logs are only yours |
| Metrics per group | All four, on that group's releases: releases a week, middle lead time, failed share (a failed release is in the group of the release that failed), middle restore time |
| Levels and targets | Team only, as before. The two "you" columns show numbers with no level or target, and a line comparing them when both have enough data (3 releases each): e.g. "Your releases with Claude reached production in 20 hours, without Claude in 50 hours." |
| Too little data | A "you" column with fewer than 3 releases shows "Not enough data yet" |
| Collect | `dora-projects` keeps, for each repository, the times Claude committed and the files it changed with their times, from the chats of the last 90 days, in the private working folder. Removed with the report |
| Version | DORA version stays 1: the team numbers, levels and targets are unchanged, so earlier months still compare. The split adds columns only and is not saved month to month |
| Real-log check (22 Dec) | Projects from the last 90 days of chats; Claude's commits found: Project A 70, usage-coach 66, Project B 8, Project D 2, Project E 2. Project D: 0.9 releases a week with Claude, 0.4 without. Project B: all 4 releases with Claude, none without, so no comparison. Project A: 21 of 46 releases are yours, 1 with Claude: Claude's 70 commits are on feature branches not on `origin/main` (one marked "before squash"), so they haven't shipped, or shipped squashed into new commits. usage-coach: Claude's work is on the unmerged `nine-parameter-cards` branch. **Known gap:** a squash made by hand more than a day after Claude's last change to its files, with no co-author line, counts as without Claude |
| Privacy | Only dates, counts and the yes/no for each commit leave git. Commit messages, emails and file names are never saved or shown |

### P1 v2 · Goal stated: better examples, an honest cost line, no git-only requests (agreed 24 Dec 2026)

Changes to the P1 spec below. Everything not named here stays as it was.

| Field | Decision |
|---|---|
| Why | On the 22 Dec review (292 tasks), none of the 5 examples offered had needed a correction, though 33 tasks without a goal had. The report said "0.4 corrections against 0.3", which was 0.36 against 0.32. About 20 short git requests counted as tasks without a goal, though their goal is obvious |
| Default tools | `/insights` only. It explains the card (misunderstood requests) and never sets the number: it doesn't judge whether a goal was stated, and it covers only some chats. `/usage`, `/context`, `/skill-doctor` and `/doctor` don't look at how you ask |
| Examples | Tasks without a goal, those with the most corrections first. Between equals, chats where `/insights` noted a misunderstood request come first, then the newest. Still one example per chat before a second. An `/insights` note older than the chat's last message is not used |
| Cost line | Shown only with 5 or more tasks on each side, and when tasks without a goal needed at least **0.2** more corrections each (*proposed*). Before rounding, so a gap made by rounding never shows |
| Git-only requests | Left out of P1: "commit and push", "rebase and update the PR". This reverses the 21 Dec decision to keep them, for P1 only: P3, S1 and the other metrics that use the task list still count them, until their own round. A correction after one still belongs to it, not to the task before |
| Git rule (H) | Code, so saved reviews keep working and no chat is read again. Left out only when every word is a git word or a filler, a branch path, a number or a link, and at least one word is only used for git (commit, push, rebase, PR, branch…). Any other word keeps the request in: "fix the login bug and push" and "merge the two dashboards" still count. When unsure, it counts |
| Limits | English words only. A git request with a typo or in another language is still counted, as before. For the one-time review raise: let the review mark these requests instead, which covers every language |
| Who it helps | New users see the requests that really cost them rework. Everyday coders and teams are not marked down for routine git steps. Power users get no cost claim their data doesn't support. Non-coders get the better examples; the git rule never touches them |
| Versions | Metric version 47, because the number changes. Review version stays 4 |
| Tests | Order by corrections, then `/insights`, then newest; `/insights` changes no number or level; gap just under and at 0.2; git-only requests in and out; a correction after a git request stays with it |
| Real-log check (24 Dec) | The saved 22 Dec reviews, old code against new, 102 of 104 chats matched. **48% → 49%, still Practicing**; no other metric changed. 5 of 286 tasks left out as git-only, each one correct. The first 5 examples now needed 6, 4, 4, 4 and 3 corrections; before, none. The cost line is gone (0.36 against 0.32) |
| Found in the check | The git rule catches far fewer than the roughly 20 short git requests seen by eye: typos ("coauther"), names ("my acme repo") and extra asks keep the rest in. That is the safe side; the review raise is the real fix |

### P1 · Goal stated (agreed 21 Dec 2026)

| Field | Decision |
|---|---|
| Source | Logs: every typed message. Slash commands are not typed messages |
| Method | J: in the review, Claude writes `task N: yes` or `task N: no` for each message that starts a new task, anywhere in the chat and in every part of a long chat. Saved and reused |
| Unit and denominator | One request that starts a new task. Not tasks, so not counted: plain questions, next steps, follow-ups and corrections of the work before, messages that only continue ("continue"), and small one-step actions that need no goal (open a file or report, push a branch, send a file, run one command). The first message of a chat that goes on from an earlier one (begun before the period, resumed, or opening with a continuation summary) is left out |
| Rubric | `yes` only when the request names the outcome or the reason: "so that…", a target ("loads under 1 s"), who it is for, or the problem it solves. More detail with no outcome is `no` ("add a cache to the orders API"). A reason alone is `yes` ("refactor auth.ts, it's too hard for new joiners to read") |
| Bands | Basic under 40% · Practicing 40% to under 70% · Advanced 70% or more (*proposed*) |
| Minimum data | 5 counted tasks |
| Impact link | Each correction belongs to the latest task started before it in the same chat. Average corrections per task without a goal against tasks with one; shown only when each side has 5 or more tasks and tasks without a goal needed more |
| Evidence | The request that started a task without a goal, with how many corrections that task needed; the report adds a rewrite with the goal, file and check (`better` lines) |
| Tests | Task lines parsed and checked (yes/no only, right chat, no duplicates, old `goal:` line refused with a hint); several tasks in one chat counted; corrections tied to the right task; continued chats' first message left out; impact line only with enough data and a real gap |
| Old reviews | Review version raised to 4 and metric version to 6, so the next run reviews every chat again |
| Real-log check (21 Dec) | Review run on 20 of 40 pages (31 of 87 chats, about 250k tokens). 126 task lines, 122 counted: **52%, Practicing**. Up to 9 tasks in one chat. Corrections: 0.25 per task with a goal and 0.25 without, so no cost line is shown for this person |
| Found in the run | (1) Commit, push, rebase and "open a PR" requests with two or more steps were counted as tasks. **Decided 21 Dec: keep counting them**; the review guide now says a request with two or more steps is a task, even when each step is small. (2) "New task" against "next step" is judged unevenly ("continue building… with a new option" got a line; "ok lets build the skill" did not). (3) Problem-only messages ("why does the label show for old weeks") count as `yes`, which may be generous. (4) A pasted document with no words of the person's own was judged both ways |
| Hand-off to X1 | Several unrelated tasks in one chat is flagged under Context (X1 Overlong sessions), not in P1. Decide how when we reach X1 |

### P2 · Context given (agreed 21 Dec 2026)

| Field | Decision |
|---|---|
| Source | Logs: the message text, and what Claude did in the main chat after it (searches, reads, edits) |
| Method | E for the file check; which messages start a task comes from P1's `task` lines (J), so the review costs nothing extra |
| Unit and denominator | One request that starts a new task **and** involves files: Claude searched, read or changed a file before the next message. Tasks with no file work ("write a LinkedIn post") and everything P1 leaves out are not counted |
| Counting rule | The request names a file or source: `@file`, a path, a file name with an extension, or a link. Unchanged from before |
| Bands | Basic under 20% · Practicing 20% to under 50% · Advanced 50% or more (*proposed*) |
| Minimum data | 5 counted tasks |
| Impact link | Searches (Grep, Glob, grep/rg/find in the shell) Claude ran before it first opened or changed a file for the task. Average with no file named against with one; shown only when each side has 5 or more tasks and the unnamed side needed more |
| Evidence | The request that named no file, with the searches Claude needed; the report adds a rewrite with `@file` |
| Tests | Searches before the first file opened, per message; file work detected; only file tasks counted; cost line rules; evidence text |
| Versions | Metric version raised; the review version is not, because the review is unchanged |
| Real-log check (21 Dec) | Code only, with each chat's first request standing in for a task (the scratch folder holding the P1 review answers had been cleared). 80 chats: 59 worked on files, 21 left out ("hi", pasted data, planning). **5 of 59 named a file: 8%, Basic.** Searches before Claude first opened a file: 1.6 with no file named, 0.4 with one, so the cost line shows |

### P3 · Definition of done (agreed 21 Dec 2026)

| Field | Decision |
|---|---|
| Source | Logs: every typed message |
| Method | J, on the same task line as P1: `task N: goal yes, done no`. The chat-level `done:` line is gone. No extra review pass |
| Unit and denominator | One request that starts a new task, exactly as P1 (same exclusions, same left-out first message of a chat that goes on from earlier work) |
| Rubric | `done yes` when the request says how to tell the work is finished: a test or command to run, the output or behaviour expected ("should return []", "only the current week shows the label"), or a clear finish line ("under 200 words, as bullet points"). Otherwise `no` |
| Bands | Basic under 20% · Practicing 20% to under 50% · Advanced 50% or more (*proposed*) |
| Minimum data | 5 counted tasks |
| Impact link | Corrections per task (each correction belongs to the latest task before it), with a finish line against without; shown only with 5 or more tasks on each side and a real gap |
| Evidence | The request with no finish line, with the corrections that task needed; the report adds a rewrite ending in "Done when…" |
| Versions | Metric version raised. Review version stays 4 (no real run has used it yet), per the cost rules |
| Real-log check (21 Dec) | 5-page sample (9 chats, about 89k tokens), saved in `verify-data/` beside the repo so later metrics can reuse it. 32 task lines, 28 counted: **2 with a finish line, 7%, Basic**. P1 on the same sample 39%, P2 10%. Too few tasks with a finish line for a cost line. Borderline: a format and scope ("a table as a PDF, split by region") was counted as a finish line; a problem report without what correct looks like is `done no` |

### P4 · Example shown (agreed 21 Dec 2026)

| Field | Decision |
|---|---|
| Source | Logs: every typed message |
| Method | J: one line per message that asks for a format or style, `style N: example yes|no`. The chat-level `example:` line is gone. Same single review pass |
| Unit and denominator | One message that asks for a format or style (a table, a layout, a tone, length and shape, "like this other file"), anywhere in a chat. Messages with no format or style ask get no line |
| Rubric | `example yes` when it points to something to follow: a file with @ or a path, a pasted sample, or an earlier result ("same format as v2.3"). Otherwise `no` |
| Bands | Basic under 10% · Practicing 10% to under 30% · Advanced 30% or more (*proposed*) |
| Minimum data | 5 format asks |
| Impact link | Corrections that follow a format ask, until the next task or format ask in the chat. Average without an example against with one; shown only with 5 or more asks on each side and a real gap |
| Evidence | The format ask itself (fixes the old bug that quoted the chat's first message), with the corrections it needed; the report adds a rewrite that points to an example |
| Versions | Metric version raised; review version stays 4 |
| Real-log check (21 Dec) | The 3 sample chats with a format ask were re-reviewed (about 76k tokens). 8 format asks, **0 with an example: 0%, Basic**. Open: 4 of the 8 are short length or tone asks ("make it short", "explain simply", "answer short"), where an example doesn't help; they are rules for CLAUDE.md (M4), not format asks. **Decided 21 Dec: keep counting them**; the review guide says so |

### P5 · Bundled asks (agreed 21 Dec 2026)

| Field | Decision |
|---|---|
| Source | Logs: every typed message |
| Method | J: `bundled N: missed yes|no` for each message with 3 or more unrelated asks; `missed yes` when Claude skipped or half-did one of them. E: a message written as a numbered or bulleted list of 3 or more items is never counted as bundled |
| Unit and denominator | Messages that ask for work: those that start a task, plus the bundled ones. "yes", "continue", thanks and follow-ups are no longer in the divisor |
| Rubric | Bundled: 3 or more unrelated asks in running text. Not bundled: a numbered list, or steps of one task ("create a branch, fix the bug and raise a PR") |
| Bands | Basic over 15% · Practicing 5% to 15% · Advanced under 5% (*proposed*) |
| Minimum data | 5 messages that ask for work |
| Impact link | Of the bundled messages, how many had an ask that Claude skipped or half-did. Shown whenever there is at least one |
| Evidence | The bundled message, and whether Claude missed part of it; the report adds a rewrite as a numbered list or separate messages |
| Versions | Metric version raised; review version stays 4 |
| Real-log check (21 Dec) | Code only on the saved sample: no message was marked bundled, so no re-review was needed. 33 work requests, 0 bundled: **0%, Advanced**. The divisor dropped from 191 messages to 33. None of the 30 days of messages was written as a list |

### P6 · Long pastes (agreed 21 Dec 2026)

| Field | Decision |
|---|---|
| Source | Logs: every typed message, measured on its full text when the log is read |
| Method | E, all in code; no review cost |
| Unit and denominator | Messages with a very large paste (4,000 characters or 60 lines or more), out of all typed messages. Unchanged |
| Kept per paste | Its size in characters, and its kind: **log** (timestamps, log levels, stack traces), **code** (code or JSON/CSV-like data), or **document** (everything else: web pages, forms, write-ups) |
| Bands | Basic over 5% · Practicing 1% to 5% · Advanced under 1% (*proposed*) |
| Minimum data | 5 messages |
| Impact link | Tokens re-read: the paste's size (about 4 characters a token) times the typed messages that came after it in the chat. The finding gives the total; each example gives its own |
| Evidence | Each paste with its kind, size and re-read cost, the costliest first, and a next step by kind. **Updated 21 Dec:** reading a whole file costs the same as pasting it, so the saving comes from reading only the needed part. Log or code → point to the file with @ and ask for the part you need. Document needed in full → a subagent reads it and sends back only the answer, or summarise it and go on in a fresh chat. The total notes that re-read context mostly comes from the cache, which costs less than new input |
| Versions | Metric version raised; review version stays 4 |
| Real-log check (21 Dec) | Code only, no tokens. 1,607 messages, 7 long pastes: **0.4%, Advanced**. Re-read cost about **154k tokens** in all; the requirements document alone about 104k (1,330 tokens × 78 later messages). Kinds: 6 documents (web pages, forms, write-ups), 1 log, all detected right. Some pastes are short in characters but count by their 60+ lines |

### S1 · Corrections per task (agreed 21 Dec 2026)

| Field | Decision |
|---|---|
| Source | Logs: the review's existing `correction N: clear|vague` lines and P1's `task` lines; the time each correction's round took (`Turn.active_ms`) |
| Method | J + E: the review already marks corrections and task starts; code adds them up. No new review question, so the review version stays 4. (The parameter list said H, which was wrong) |
| Unit and denominator | Corrections ÷ requests that start a new task, exactly the tasks P1 counts. Each correction belongs to the latest task started before it in the same chat (`_corrections_per_task`); a correction with no counted task before it (such as at the start of a chat that goes on from earlier work) is left out. Was: corrections ÷ all chats, so a 1-message chat weighed the same as a 51-message chat with 12 tasks |
| Shown as | Corrections **per 10 tasks** (decided 21 Dec), so one decimal is enough: "2.5 per 10 tasks" |
| Bands | Basic over 6 · Practicing 3 to 6 · Advanced under 3 per 10 tasks (*proposed*). Was: per chat, Basic over 3 · Advanced under 1.5 |
| Minimum data | 5 counted tasks (was 5 chats) |
| Impact link | Rework time: the minutes of the rounds that corrections started (the person's reading and typing time before the correction, and Claude's work after it), in total and for each task |
| Evidence | One example for each task that needed a correction, the costliest in rework first: the request that started the task, with its corrections quoted and their rework minutes. The report adds a rewrite of that request with the missing detail (`better` lines). Was: every correction in chats with 2 or more, all with "One of several corrections in this chat." |
| Name | "Corrections per session" becomes "Corrections per task". The metric id stays `correctionsPerSession`, so saved results and the guide still match |
| Versions | Metric version raised to 12; review version stays 4 |
| Real-log check (21 Dec) | Code only on the saved sample, 0 tokens. **7 corrections over 33 tasks: 2.1 per 10 tasks, Advanced** (was 0.78 per chat over 9 chats, also Advanced). About **22 minutes** of rework in all. Costliest example: "turn this into a summary and then send it to the sales team…", corrected twice ("it goes to Sam", "but it still looks wrong"), about 5 minutes. The examples follow the usual order: one from every chat first, the costliest first |
| Tests | Per-task rate and its bands on both sides of each edge; corrections tied to the right task; corrections before any counted task left out; continued chats' first message not a task; too few tasks shows not enough data; rework minutes in the finding and each example; examples costliest first; one example per corrected task |

### S2 · Long loops (agreed 21 Dec 2026)

| Field | Decision |
|---|---|
| Source | Logs: the review's existing `correction` lines and P1's `task` lines, as in S1; the time each correction's round took (`Turn.active_ms`) |
| Method | J + E: code counts the corrections of each task. No new review question, so the review version stays 4. Was: a separate `loop` note, which the review could leave out (at most 8 notes a chat) or write where the correction lines showed fewer than 3, so S1 and S2 could disagree |
| Unit and denominator | A task with 3 or more corrections, out of the requests that start a new task (exactly the tasks P1 and S1 count). Each correction belongs to the latest task started before it in the same chat. Was: chats with a `loop` note, out of all chats |
| Gave up | No longer counted: the correction lines can't show it. S5 (Fresh restart) covers starting over |
| Bands | Basic over 10% · Practicing 3% to 10% · Advanced under 3% of tasks (*proposed*; a chat holds about 3 to 4 tasks). Was: under 10% · 10% to 30% · over 30% of chats |
| Once is an accident | A single loop meets the target, as before |
| Minimum data | 5 counted tasks |
| Impact link | Minutes of the rounds that the 3rd and later corrections started, which a fresh start after 2 would have saved; in total and for each task |
| Evidence | One for each looping task, costliest first: the request that started it, its corrections quoted, and the minutes after the 2nd correction. The advice stays under S1 (S2 supports it) |
| `loop` notes | Still written in the review and still used by S3 (Early stops); S2 no longer counts them. The review guide is unchanged |
| Display fix | A value just under a strict "Under X%" target no longer rounds up to look like the target (2.6% shows "2%", not "3%"), the same rule already used for "X% or more" targets |
| Versions | Metric version raised to 13; review version stays 4 |
| Real-log check (21 Dec) | Code only on the saved sample, 0 tokens. **0 of 33 tasks: 0%, Advanced** (was 0 of 9 chats). The old review also wrote no `loop` note. Most corrections on one task: 2 (the team email). With no loop in the sample, the example and cost text are checked by the unit tests only |
| Demo persona | Its 3 looping tasks of 16 (19%) are Basic now, so the demo's planned Steering level moved from Practicing to Basic |
| Tests | Loops counted from correction lines per task (2 is not a loop, 3 is); corrections tied to the right task; one loop alone meets the target; bands on both sides of each edge; minutes after the 2nd correction in the finding and each example; not enough tasks shows no number; the display fix |

### S3 · Early stops (agreed 21 Dec 2026)

| Field | Decision |
|---|---|
| Source | Logs: stops (Esc, or a refused tool, logged as "[Request interrupted…") and how long each round took (`Turn.active_ms`); the review's existing `correction` and `task` lines |
| Method | J + E: code puts the stops and the correction lines together. No new review question, so the review version stays 4. Was: stops against the review's wrong-turn notes (`steering`, `loop`, `plan`), which the review may leave out |
| Unit and denominator | One redirect: a message sent right after a stop, or a `correction` line. **Stopped early**: the message came right after a stop, whether or not the review called it a correction. **Let it finish**: a correction with no stop before it, counted only when Claude's round before it (the message before the correction, until the correction) took 1 minute or more, so there was time to stop it |
| Left out | A stop before the chat's first message; a stop followed by a message that starts a new task (a `task` line), which is a change of plan, not a wrong turn |
| Shown as | A percentage of redirects (was "Half or more" / "Under half" of chats) |
| Bands | Basic under 25% · Practicing 25% to under 50% · Advanced 50% or more (*proposed*), unchanged numbers |
| Minimum data | 5 redirects |
| Impact link | Minutes of the rounds you let finish before correcting, in total and for each one. Rounds before a stop against rounds let finish, compared only with 5 or more on each side and when the unstopped rounds took longer |
| Evidence | Each correction after a round let finish, the longest round first, with its minutes. The advice stays under S1 (S3 supports it) |
| Wrong-turn notes | `steering`, `loop` and `plan` notes are still written and used elsewhere; S3 no longer reads them. The "share" kind of metric had no other user, so it is removed |
| Versions | Metric version raised to 14; review version stays 4 |
| Real-log check (21 Dec) | Code only on the saved sample, 0 tokens. **2 of 6 redirects stopped early: 33%, Practicing** (was "Not enough data yet": 3 chats with a stop, and no wrong-turn notes, so the 7 corrections were not seen). Stopped: "only change the backend part…" (Claude: "Settings are done. Now the forms and the page.") and "no, keep the delivery instructions as they were…"; neither had a correction line. Left out: the stop before the returns chat's first message, and 3 corrections after rounds under a minute. Rounds let finish: **27 minutes**; the longest 11 minutes, before "the form should ask for the address first…". Month: 14 stops in 11 of 87 chats |
| Tests | Stopped redirects counted with or without a correction line; first-message stops and stops before a new task left out; corrections after short rounds left out; corrections on a chat's first message have no round; bands; cost line and comparison rules; examples longest first; not enough redirects shows no number |

### S4 · Correction quality (agreed 21 Dec 2026)

| Field | Decision |
|---|---|
| Source | Logs: the review's existing `correction N: clear|vague` lines, P1's `task` lines, and Claude's reply before each correction (`Turn.before`) |
| Method | J, unchanged. No new review question, so the review version stays 4 |
| Unit and denominator | Every correction line, unchanged |
| Rubric | Unchanged: `clear` says what is wrong and what is expected ("Not that: empty lists must return []"); `vague` only says it is wrong ("no", "still broken") |
| Bands | Basic under 40% · Practicing 40% to under 70% · Advanced 70% or more (*proposed*), unchanged |
| Minimum data | 5 corrections |
| Impact link | Whether the same task needed another correction afterwards (each correction belongs to the latest task before it, as in S1). How often that happened after a vague correction against after a clear one; shown only with 5 or more of each and when vague did worse. A correction with no task before it has no follow-up |
| Evidence | Each vague correction, with what Claude had just said, and whether you then had to correct Claude again on that task; those that needed another correction first. The report rewrites it as a clear correction (unchanged) |
| Left for later | Messages right after a stop that have no correction line are not judged; see "Saved for the one-time review raise" |
| Versions | Metric version raised to 15; review version stays 4 |
| Real-log check (21 Dec) | Code only on the saved sample, 0 tokens. **6 of 7 corrections clear: 86%, Advanced** (unchanged). The one vague correction, "but it still looks wrong", is now shown after Claude's reply ("Yes, the page still loads. Customers can click the link…"); no correction followed it. With 1 vague correction the cost line doesn't show, so it is checked by the unit tests only |
| Tests | Clear share and bands; follow-up per task; comparison only with enough on each side and a real gap; Claude's reply quoted and left out when there is none; examples with a follow-up first |

### S5 · Fresh restart (agreed 21 Dec 2026)

| Field | Decision |
|---|---|
| Source | Logs: the review's existing `correction` and `task` lines; when each chat ended and the next began, and in which project |
| Method | J + E: code decides from the correction lines and the chat times. No new review question, so the review version stays 4. Was: one `restart:` answer for each chat |
| Unit and denominator | A task stuck after 2 corrections (each correction belongs to the latest task before it, as in S1 and S2), when what came next shows it was still wrong: a 3rd correction, or a fresh start. Tasks where neither happened (the 2nd correction fixed it, or the person moved on) are left out |
| Fresh start (yes) | The 2nd correction was the last message of its chat, and a new chat in the same project began within 30 minutes of the old one's last activity. That is how /clear and a new chat look in the logs. A resumed chat is no fresh start. A rewrite inside the same chat doesn't count: the old context is still there |
| Kept going (no) | The task got a 3rd correction (S2's loop) |
| Bands | Basic under 25% · Practicing 25% to under 50% · Advanced 50% or more (*proposed*), unchanged numbers |
| Minimum data | 5 stuck tasks |
| Impact link | Minutes spent on the 3rd and later corrections of the tasks that kept going, in total and for each one |
| Evidence | The 3rd correction itself (fixes the old bug that quoted the chat's first message), with the task it belonged to and its minutes, costliest first. The report rewrites it as a fresh-start request carrying what was learned |
| `restart:` line | Still in the review guide and still parsed, but no longer used; see "Saved for the one-time review raise" |
| Versions | Metric version raised to 16; review version stays 4 |
| Real-log check (21 Dec) | Code only on the saved sample, 0 tokens. **0 stuck tasks: "Not enough data yet"** (unchanged; every chat's `restart:` answer was `none`). The one task with 2 corrections (the team email) ended its chat with no new chat in the same project, so it is left out. Month: 24 of 87 chats were followed by a new chat in the same project within 30 minutes. The yes and no paths are checked by the unit tests only |
| Demo persona | Its two restarts were rewrites inside the same chat, which no longer count; each is now a new chat a few minutes later (18 sessions, was 16) |
| Tests | 3rd correction is "no"; chat ended after the 2nd and a new chat in the same project within 30 minutes is "yes"; another project, a later start, a resumed chat, or more messages in the old chat are not; tasks with 2 corrections and nothing after are left out; examples quote the 3rd correction; cost line; not enough stuck tasks |

### C1 · Plan before big changes (agreed 21 Dec 2026)

| Field | Decision |
|---|---|
| Source | Logs: the files Claude changed after each message (Edit, MultiEdit, Write, NotebookEdit in the main chat), and whether plan mode was on (a plan-mode message, or the plan-mode tools) before a change in that round; P1's `task` lines |
| Method | J + E: which messages start a task comes from the review; the rest is code. No new review question, so the review version stays 4 |
| Unit and denominator | A request that starts a new task (as P1 counts them) whose work changed 4 or more files, counted from the task's first message up to the next task in the same chat. Was: a whole chat that changed 4 or more files |
| Planned | Before the task's first change: plan mode was on, **or** "talked first": at least one message of the task got an answer with no file change, so the person saw the approach and replied before the changes began (decided 21 Dec). This also counts a task where Claude only asked a question first. Was: plan mode before the chat's first change, only |
| Bands | Basic under 25% · Practicing 25% to under 50% · Advanced 50% or more (*proposed*), unchanged |
| Minimum data | 5 big tasks |
| Impact link | Corrections per big task (each correction belongs to the latest task before it): planned against changed at once; shown only with 5 or more on each side and when changed at once needed more |
| Evidence | Each big task that was changed at once: the request, the files it changed and its corrections, most files first. The report rewrites it to ask for a plan first (`better` lines, as before) |
| Logs | Each message's work now holds `edited` (the files changed in that round) and `plan` (plan mode before the round's first change). Older collected data has neither, so run collect again (no tokens; saved reviews are kept) |
| Versions | Metric version raised to 17; review version stays 4 |
| Real-log check (21 Dec) | Sample collected again (no tokens; all 10 saved reviews still match, and S1 to S5 give the same results). **3 of 7 big tasks planned: 43%, Practicing** (was 0% of 28 chats in the month, because only plan mode counted and it was used in 1 chat). All 3 talked first; none used plan mode. Changed at once: "create a shared button package…" (40 files, 1 correction), the search branch (5), "try it with one sample order" (4), "add the gift card page…" (4, 1 correction). Too few for a cost line. The month has 6 messages sent in plan mode |
| Tests | Files and plan mode recorded per message, including a message typed in plan mode; a task's files counted up to the next task; plan mode or talking first counts as planned; small tasks left out; cost line rules; examples most files first; not enough big tasks |

### C3 · Change size (agreed 21 Dec 2026)

| Field | Decision |
|---|---|
| Unit | A task (P1's task lines) that changed at least one file. Its work runs from its first message to the next task in the chat, as in C1. Was: a whole chat, so a long chat built one small step at a time looked like one huge change |
| Large | The task changed 15 or more different files (LARGE_CHANGE, unchanged) |
| Value | Large tasks ÷ tasks that changed a file. Lower is better |
| Bands | Unchanged: Advanced under 5%, Practicing 5% to 20%, Basic over 20% |
| Minimum | 5 tasks that changed a file |
| Source | Logs for the files, Claude's review for where tasks start (J + E, mixed). Was listed as Insights, which it never used |
| Why | "In 1 of the 19 tasks that changed files, Claude changed 15 or more files in one go, which is hard to check." |
| Evidence | The task's first message: "This task changed 41 files in one go, which is hard to check. You then corrected Claude N times on this task." Most files first (cost = files) |
| Logs | No new fields: C1 already keeps the files changed by each message. No re-collect needed |
| Version | Metric version 19; review version stays 4 |
| Real-log check (21 Dec) | Sample, 0 tokens: **1 of 21 tasks that changed files was large: 4.8%, Advanced** (the proposal's quick count said 1 of 19, 5.3%; the report finds 2 more small tasks). The large one: "create a shared button package…", 40 files, 1 correction. Per chat the same sample was 2 of 8, 25%, Basic. C1 is unchanged at 43% |
| Today (21 Dec, code only) | Month: 7 of 43 chats, 16%, Practicing. The 103-file chat was built "one step at a time" over 62 messages, and the 22-file chat held 13 tasks |

### C4 · Checked changes (agreed 22 Dec 2026)

| Field | Decision |
|---|---|
| Unit | A task (P1's task lines) that changed a code file. Its work runs from its first message to the next task in the chat, as in C1 and C3. Was: a whole chat that changed any file |
| Code file | A program file: `.py .ts .tsx .js .jsx .mjs .cjs .java .kt .scala .go .rs .swift .cs .rb .php .c .cc .cpp .h .hpp .sql .sh .vue .svelte .dart`. Docs, HTML pages, CSS, JSON and YAML don't count, because no test applies to them |
| Checked | A test, lint, type check or build (the existing CHECK pattern) ran after the task's last code change, before the next task. Running the changed script itself does not count: it shows the file runs, not that the change is right (agreed 22 Dec; counting it would give 94% on the sample, close to always) |
| Value | Checked tasks ÷ tasks that changed code. Higher is better |
| Bands | Unchanged: Advanced 60% or more, Practicing 30% to under 60%, Basic under 30% |
| Minimum | 5 tasks that changed code |
| Source | Logs for changes and checks, Claude's review for where tasks start (J + E, mixed) |
| Why | "In 7 of the 17 tasks that changed code, no test, lint or build ran after the last change." Plus, with 5 or more tasks on each side and only when worse: "Those needed X corrections each on average, against Y when the change was checked." |
| Evidence | The task's first message: "Claude changed N code files in this task, and no test, lint or build ran after the last change. You then corrected Claude N times on this task." Most code files first (cost = code files) |
| Logs | Each message now keeps when its round last changed a code file (`codeChangedAt`) and when checks ran in it (`checkedAt`). Needs a new collect (no tokens) |
| Version | Metric version 20; review version stays 4 |
| Real-log check (22 Dec) | Sample collected again (no tokens; S1 to S5, C1 and C3 give the same results). **9 of 15 tasks that changed code were checked: 60%, Advanced** (just on the line). The probe said 10 of 17, 59%: it also counted two tasks whose code was in Claude's scratchpad, which the log reader leaves out as not project work (one was "we have 20 products right…", which changed `make_products.py` there). Unchecked, most code files first: the search branch (5), "run the search service alone with made-up requests…" (3), "check the delivery estimate…" (3), "add a yes or no question to the survey…" (2), "make a short product tour…" (1), "add the second reviewer…" (1). Too few for a cost line |
| Today (22 Dec, code only) | Month: 16 of 43 chats, 37%. 14 of the 27 misses changed only docs, and others ran tests and then changed a doc (one chat ran 162 checks). Code only, per chat: 19 of 26, 73%. Probe per task on the sample: 10 of 17, 59%, Practicing |

### C5 · Ended green (agreed 22 Dec 2026)

| Field | Decision |
|---|---|
| Unit | A task (P1's task lines) in which a test, lint, type check or build ran, from its first message to the next task, as in C1, C3 and C4. Was: a whole chat |
| Failed | The command returned an error, **or** its output shows failures: a nonzero "N failed" or "N errors", a line starting `FAILED`, `error TS…`, "Tests: N failed", `npm ERR!`, `BUILD FAILURE`, `FAIL` (go, jest), `error[` / "error: could not compile" (cargo), or a Python traceback. "0 failed" and "Found 0 errors" are not failures. Was: only a command error, which piping through `tail` or `grep` hides (229 of 852 checks in the month failed and counted as passed) |
| Ended green | The task's last check passed |
| Value | Tasks that ended green ÷ tasks with a check. Higher is better |
| Bands | Unchanged: Advanced 85% or more, Practicing 60% to under 85%, Basic under 60% |
| Minimum | 5 tasks with a check |
| Source | Logs for checks, Claude's review for where tasks start (J + E, mixed) |
| Why | "In 1 of the 17 tasks with a check, the last check failed and the task ended there." |
| Evidence | The task's first message: "The last check failed: 1 failed, 42 passed. The task ended there. You then corrected Claude N times on this task." The quoted line is the first failure line of the output, cut to 80 characters; "The last check failed." when only the command error shows. Newest first |
| Logs | Each check keeps whether it passed and, when it failed, that line (`says`). Each message keeps its checks (`checks`, replacing C4's `checkedAt`). Needs a new collect (no tokens) |
| Version | Metric version 21; review version stays 4 |
| Real-log check (22 Dec) | Sample collected again (no tokens; S1 to S5, C1, C3 and C4 give the same results). **16 of 16 tasks with a check ended green: 100%, Advanced** (the probe's 17th task was the scratchpad one C4 also leaves out). Month: 212 of 656 checks now read as failed (none did before); per chat 32 of 34 ended green. Side effect: R2 Time to result counts the first *passing* check, so a piped failing check no longer ends the clock early; the month's median moved from 12.8 to 13.3 minutes, same level. R2 is tightened on its own later |
| Today (22 Dec, code only) | Month: 34 of 34 chats ended green, 100%, because no piped check could fail. Reading the output: 31 of 34 chats, 91% (the delivery estimate chat ended on "1 warning, 1 error"). Probe per task on the sample: 17 of 17, 100% |

### X1 · Overlong sessions (agreed 22 Dec 2026)

| Field | Decision |
|---|---|
| Unit | Unchanged: chats Claude had to shorten by itself (automatic compaction), out of all chats. Short chats that never fill up are the habit X1 rewards, so they stay in the count |
| Bands, minimum | Unchanged: Advanced under 10%, Practicing 10% to 30%, Basic over 30%; 5 chats |
| Why | "Claude had to shorten 16 of your 89 chats by itself, 31 times in all, each time dropping most of what came before." Plus, when any did: "2 of them carried 6 or more tasks." |
| Several tasks in one chat (P1 hand-off) | Shown in the why and examples, not as a metric of its own: how many tasks the chat held (P1's task lines), and which task it was on at the first shortening (the latest task started before it). A chat with 6 or more tasks (MANY_TASKS) counts as carrying several |
| Evidence | The chat's first message: "This chat grew to 68 messages and held 13 tasks. Claude shortened it 3 times, each at about 370k tokens, dropping about 330k tokens of what came before; the first time was during task 7: '…'. A /clear when you start a new task keeps each chat small." Most shortenings first (cost = shortenings) |
| Logs | Each automatic shortening keeps when it happened (`at`), the size before (`before`, preTokens) and the tokens dropped (`dropped`, preTokens minus postTokens). Needs a new collect (no tokens) |
| Source | Logs (E); the task count comes from Claude's review (J) |
| Version | Metric version 23; review version stays 4 |
| Real-log check (22 Dec) | Sample collected again (no tokens; S1 to S5 and C1 to C5 give the same results). **2 of 9 reviewed chats shortened, 4 times in all: 22%, Practicing**; 1 carried 6 or more tasks. The test API chat ("make a branch and use the real test API…") held 12 tasks and was shortened 2 times at about 386k tokens, dropping about 362k each time, the first during task 2 ("try it with one sample order for now"). The returns chat held 5 tasks and was shortened 2 times at about 370k tokens |
| Today (22 Dec, code only) | Month: 16 of 89 chats, 18%, Practicing. Each shortening came at about 370k tokens (one at 967k). The test API chat ("make a branch and use the real test API…") held 13 tasks and was shortened 3 times; the Project B chat was shortened 5 times in 62 messages |

### X2 · Cold restarts (agreed 22 Dec 2026)

| Field | Decision |
|---|---|
| Unit | Unchanged: chats picked up after a break of more than an hour (BREAK_MS), where Claude wrote more of the chat to the cache than it read from it, out of all chats. Short chats that are never picked up again stay in the count, since a new chat is the habit X2 rewards |
| Bands, minimum | Unchanged: Advanced under 5%, Practicing 5% to 25%, Basic over 25%; 5 chats |
| Why | "You picked up 31 of your 89 chats after a break of more than an hour, 68 times in all. Each time Claude read the whole chat again: about 11.5M tokens." |
| Evidence | The message sent on return: "You came back after 18 hours, and Claude read the whole chat again: about 657k tokens. For new work, start a new chat with a short summary; or /compact before you leave." One per restart, costliest first (cost = tokens) |
| Size floor | None. Ignoring restarts under 100k tokens only moved the month from 35% to 29%, still Basic, since nearly all restarts were on big chats |
| Logs | Each cold restart keeps its message (`turn`), the break (`gap`, ms) and the tokens written to the cache again (`tokens`), in `Session.cold_details`. Needs a new collect (no tokens) |
| Version | Metric version 24; review version stays 4 |
| Real-log check (22 Dec) | Month collected again (no tokens; S1 to S5, C1 to C5 and X1 give the same results). **31 of 89 chats, 35%, Basic; 68 restarts, about 12.2M tokens read again.** Costliest: "is the updated branch pushed" (back after 10 hours, 708k), "make a new branch from the checkout work…" (16 hours, 666k), "start the shop on my computer" (18 hours, 657k) |
| Today (22 Dec, code only) | Month: 31 of 89 chats, 35%, Basic; 68 restarts. Raw logs: about 169k tokens read again per restart, 14.9M in all; most breaks overnight (13 to 20 hours). Costliest: "is the updated branch pushed" after 9.7 hours, 708k tokens |

### X3 · Cache breaks (agreed 22 Dec 2026)

| Field | Decision |
|---|---|
| Unit | Unchanged: chats where the model was changed partway and Claude wrote more of the chat to the cache than it read, out of all chats |
| Rubric (exact, in code) | Counts: in the same main chat, a reply comes from another model than the reply before it, Claude wrote more of the chat to the cache than it read, and the model asked for (`requestedModel`) changed too, or the setting switches by itself (`opusplan`: Opus to plan, Sonnet to do the work; counted, agreed 22 Dec, since the person chose it and each switch re-reads the chat). Not counted: a fallback Claude Code makes by itself (the same model still asked for); a model picked before the first reply or after /clear (nothing cached yet; /clear starts a new chat); a switch right after a compaction (the cache is rebuilt anyway, X1); switching back while the old cache is warm (read, not written); a subagent on another model (its own chat); a switch after a break of more than an hour counts once, here, not also as a cold restart |
| Bands, minimum | Unchanged: Advanced 0%, Practicing over 0% to 10%, Basic over 10%; 5 chats |
| Why | "You changed the model partway through 2 of your 89 chats, 3 times in all. Each time Claude read the whole chat again: about 480k tokens." |
| Evidence | The message where it changed: "The model changed from Opus 5.5 to Sonnet 5.5 here, and Claude read the whole chat again: about 240k tokens. Pick the model when you start; for a quick job on another model, open a new chat." Costliest first (cost = tokens) |
| Model names | Readable (`activity.model_label`): "claude-opus-5-5", "us.anthropic.claude-opus-5-5" and dated ids become "Opus 5.5"; anything else is shown as written |
| Logs | Each break also keeps the tokens written to the cache again (`tokens` in `Session.cache_breaks`). Needs a new collect (no tokens) |
| Why kept | A single switch re-reads the whole chat (often 100k to 700k tokens), like a cold restart. It also keeps A5 (Model fit) honest: pick the model at the start, don't switch partway |
| Version | Metric version 25; review version stays 4 |
| Real-log check (22 Dec) | Month collected again (no tokens; S1 to S5, C1 to C5, X1 and X2 give the same results). **0 of 89 chats, 0%, Advanced**, so no examples to show. The rubric is checked case by case with test logs instead (`test_the_rubric_for_a_model_change`) |
| Today (22 Dec, code only) | Month: 0 of 89 chats, 0%, Advanced; every chat used Opus 5.5. `requestedModel` is on every reply in the logs. The one /model use (Project D, 10 Dec: Haiku, then straight back to Opus, with no reply between) cost nothing and is rightly not counted. Of every whole-chat reload over 20k tokens: 92 after a break of more than an hour (15.6M, X2), 17 right after a compaction (1.1M, expected), 0 from a model change, 1 with no clear cause |

### F4 · Destructive commands (agreed 22 Dec 2026)

Judged by kind of user and kept. Most hits were Claude cleaning up what it had made itself in the same chat (a scratch copy, a `mktemp` folder), which loses nothing; commands that were refused or failed still counted; a cache or build folder counted when deleted below its top (`dist/win-unpacked`, `~/.gradle/caches`); and the finding didn't say what was removed. The advice, a deny rule per command, is "not a security boundary" by the docs: `Bash(rm *)` misses `/bin/rm -rf` and `bash -c '…'`.

| Field | Decision |
|---|---|
| Source, method | Logs · E + H (was E): the same command check, plus whether it ran and what it removed |
| What counts | `rm -rf` on something that was there before the chat, a plain force push (`--force-with-lease` still left out), `git reset --hard`, **only when the command ran**: a refused or failed call doesn't count; one with no result in the log (the chat stopped) does, since it may have run |
| Not counted for `rm -rf` | A temporary folder (as before); a generated folder **or anything inside one**: `node_modules`, `dist`, `build`, `.venv`, `target`… plus `.cache`, `cache`, `caches`; and what **Claude made earlier in the same chat or the same line**: `mkdir`, a variable set from `mktemp`, a recursive `cp`/`rsync`/`ditto` target, `git clone`, `git worktree add`, `git checkout-index --prefix`, `tar -x -C`, `unzip -d`, a file written with Write. Paths are compared in full from the chat's folder; an unknown variable still counts. Heredoc text is not a command |
| Unit, divisor | Unchanged: chats ÷ all chats |
| Bands, minimum | Unchanged: 0% Advanced, any is Practicing and keeps the report from Advanced; 1 chat |
| Cost | What each command removed: "Claude ran rm -rf data/tone_profiles data/calls; git reset --hard b018310." Up to 5 paths a command, 80 characters each |
| Evidence | **One per chat** (was one per command), most removed first, on the message of its first destructive command; up to 3 commands named, then "and N more commands" |
| Advice | Auto mode, which blocks "irreversibly destroying files that existed before the session", force pushes and `git reset --hard` by default; or a PreToolUse hook that blocks `rm -rf` in every mode; commit before big clean-ups, since `/rewind` doesn't bring back what a shell command removed; a deny rule is a first line only (docs: permission modes, permissions, hooks guide, checkpointing; checked 22 Dec). Feature guide and demo advice updated |
| Known limits | Folders made by a script Claude ran, or in an earlier chat, can't be seen, so deleting them still counts; whether a deleted path existed at all can't be known |
| Collect | Each `destructive` entry keeps `targets` (paths, a commit or a branch; no other command text). Needs a new collect, 0 tokens; an older run's entries count as before, with no paths |
| Version | Metric version 46; review version stays 4 |
| Real-log check (22 Dec) | Re-collected, 0 tokens (`verify-data/scripts/f4_v46_after.py`). Month: **10 of 93 chats, 11%, Practicing** (was 15 of 91, 16%). Real ones named: folders of project data and reference files; the rest are scratch folders made by scripts or in earlier chats. Saved reviews: 11%, Practicing, as before. Every other metric gives the same result |

### F3 · Secret files touched (agreed 22 Dec 2026)

Judged by kind of user and kept, with its scope (secret files) unchanged. A chat counted whenever Claude opened a file such as `.env`, even when nothing secret appeared: most lookups print variable names only, masked values, or settings such as `LLM_PROVIDER`. So backend developers with `.env` files got false alarms, and the number didn't show real exposure. The advice was also too narrow: a `Read` deny rule covers Claude's file tools and simple commands such as `cat`, but not every shell command (`grep` and scripts can still read the file), and every hit in the real logs came from a shell command.

| Field | Decision |
|---|---|
| Source, method | Logs · E + H (was E): the same secret-file check on the file's name, plus what the call actually put into the chat: the tool's output for a file opened, and the text written for a file changed (Write, Edit, MultiEdit, or the shell line) |
| What counts | A secret value: a variable named like a key or password (`API_KEY`, `TOKEN`, `DB_PASSWORD`, `CREDENTIALS`…, but not `MAX_TOKENS` or `MONKEY`) with a value of 8 or more characters that isn't masked (`abc***`), a placeholder (`your_api_key`, `<…>`, `xxxx`) or a reference (`$VAR`, `${…}`); or a password inside a URL, such as `DATABASE_URL`. Variable names alone, masked values and plain settings don't count, and neither does listing or copying the file (as before) |
| Privacy | Only the variable's name is kept (`shown`), never the value |
| Unit, divisor | Unchanged: chats ÷ all chats |
| Bands, minimum | Unchanged: 0% Advanced, any is Practicing and keeps the report from Advanced; 1 chat |
| Cost | Which secrets went into the chat: "In 3 of 93 sessions, a key or password from a secret file went into the chat: DATABASE_URL, PIQ_AI_KEY, from .env." |
| Evidence | **One per chat** (was one per file opened), most secrets first, on the first message where one went in: "Claude printed DATABASE_URL from .env." / "Claude wrote API_KEY into .env." |
| Advice | A `Read` deny rule for the file tools and simple commands, plus `sandbox.filesystem.denyRead` (a list of paths, such as `["~/.pgpass"]`) for other shell commands; ask Claude to look up variable names only (docs: permissions, settings reference, settings example; checked 22 Dec). Feature guide and SKILL.md updated |
| Known limits | A file read inside a script can be missed; a grep across several files may print a line from another file, which is counted against the secret file |
| Collect | `secret_files` entries keep `shown`, the variable names. Needs a new collect, 0 tokens; an older run counts none |
| Version | Metric version 45; review version stays 4 |
| Real-log check (22 Dec) | Re-collected, 0 tokens (`verify-data/scripts/f3_v45_after.py`). Month: **3 of 93 chats, 3%, Practicing** (was 16 of 91, 18%, Practicing): a local database password in `DATABASE_URL` twice, and one AI key. A docker-compose template (`${DB_PASSWORD:-…}`) was a false hit during the check and is now left out. Saved reviews: 0%, Advanced. Every other metric gives the same result |

### F2 · Risky allow rules (agreed 22 Dec 2026)

Judged by kind of user and kept. A share of all rules made one `Bash(*)` among 50 narrow rules read "2%"; runners that start any program (`uv run`, `npm exec`, `docker run`…) were missed; and the finding gave no way forward.

| Field | Decision |
|---|---|
| Source, method | Config + Logs · E (was Config · E): the rules, plus the names of the commands Claude ran, for the advice |
| Unit | The **number** of too-wide allow rules ("1 rule"; was a share of all rules). Places unchanged: your own settings.json, each project's `.claude/settings.json` and `settings.local.json` |
| Too wide | `Bash`, `Bash(*)`, or a wildcard after a shell, an interpreter, `sudo`, `npx`… as before, plus `timeout`, `nice`, `watch`, `stdbuf`, and runners whose next word is any program: `uv run`, `poetry run`, `pipenv run`, `bundle exec`, `npm exec`, `pnpm exec/dlx`, `yarn dlx/exec`, `docker`/`podman run/exec`, `kubectl exec`. Only flags may sit between the runner and the `*` (`Bash(watch -n 1 *)` is not caught) |
| Bands, minimum | Unchanged: 0 Advanced, any is Practicing and keeps the report from Advanced; no minimum. No rules reads "0 rules", Advanced |
| Cost | What each rule let through: "Bash(*) in settings.local.json for app: Claude ran 236 commands there this month, and none of them had to ask." A rule in your own settings covers every chat |
| Evidence | One per settings file, most commands first, on the chat there that ran the most commands. A rule for a project with no chat this month is in the finding, with no example |
| Advice | Narrow rules from the commands Claude ran there most: "Replace it with Bash(npm test *), Bash(pytest *), Bash(git commit *)." Never suggested: read-only commands (no rule needed), runners, commands that delete, overwrite, reach the network or another machine (`rm`, `curl`, `git push`, `docker compose`, `claude`…), and a bare program with subcommands (`Bash(git *)` would allow `git push`). With nothing to suggest: remove it and allow commands as Claude asks. Then: auto mode drops rules like these while it is on and brings them back when you leave it (docs, permission modes); a team can use `allowManagedPermissionRulesOnly` in managed settings (docs, settings; checked 22 Dec) |
| Collect | Each chat keeps the names of the commands Claude ran (`commandNames`): the program, and the subcommand for programs like git and npm. No arguments, paths or values. Heredoc text and shell words are not commands (a heredoc-free copy of the line is named; the other metrics still read the line as before) |
| Version | Metric version 44; review version stays 4 |
| Real-log check (22 Dec) | Re-collected, 0 tokens (`verify-data/scripts/f2_v44_after.py`). No allow rules anywhere: **0 rules, Advanced** (was 0%). 33,446 commands named in the month (85,450 before heredoc text and shell words were dropped). With a made-up `Bash(*)` per project, the suggestions read: Project A `gh pr`, `seq`, `git fetch`; usage-coach `git add`, `git commit`, `cp`; Project C `mkdir`, `cp`, `gh auth`. Every other metric gives the same result |

### F1 · Skip-permissions mode (agreed 22 Dec 2026)

Judged by kind of user and kept as the gate it is: with checks off, Claude can run anything or change any file without asking. The level was right; the finding wasn't useful. It gave one identical example per message, didn't say what Claude did with the checks off, didn't name a settings file that turns the mode on for every chat, and had no advice for a team.

| Field | Decision |
|---|---|
| Source, method | Logs + Config · E (was Logs · E): the logs, plus `permissions.defaultMode` in your own settings.json and each project's `.claude/settings.json` and `settings.local.json` |
| Unit, divisor | Unchanged: chats with a message sent in `bypassPermissions` (as `--dangerously-skip-permissions` sets) ÷ all chats. Auto mode and accept-edits mode don't count |
| Bands, gate, minimum | Unchanged: any is Basic and caps the report; 1 chat |
| Cost | What Claude did with the checks off: "In 2 of your 5 chats, permission checks were off for 3 messages, and Claude changed 4 files without asking. It also ran rm -rf with no check (Destructive commands)." Files are those changed for messages sent with the checks off; a command belongs to the latest message sent before it |
| Settings | Named first: "settings.local.json in app sets defaultMode to bypassPermissions, so every chat there starts with permission checks off." |
| Evidence | **One per chat** (was one per message), riskiest first (files changed, a dangerous command weighing 10), on its first message with the checks off, quoting the chat's first message: ""clean up the old builds": 2 messages with permission checks off; Claude changed 3 files without asking, and ran rm -rf." |
| Advice | Keep checks on with auto mode or allow rules; remove `defaultMode: bypassPermissions` from the named file; a team can turn the mode off for everyone with `disableBypassPermissionsMode` in managed settings; if truly needed, only in a container with no network (feature guide updated) |
| Not seen | Runs inside a container or the cloud keep their logs there |
| Collect | Setup keeps `bypass_defaults` (file and project names only). Needs a new collect, 0 tokens |
| Version | Metric version 43; review version stays 4 |
| Real-log check (22 Dec) | Re-collected, 0 tokens (`verify-data/scripts/f1_v43_after.py`). Month, 91 chats: none with checks off (every message in auto mode, 5 in plan mode), no setting turns it on: **0%, Advanced**, as before. Every other metric gives the same result |

### R2 · Time to result (agreed 22 Dec 2026)

Judged by kind of user and kept: a short path from a request to a checked result pays off for anyone who changes code. The count was wrong for people who run the tests before changing anything (an instant "result"), who leave a chat open across a break or a night (the wall clock counted it), and who resume chats (timed from the middle of the work). Chats that changed files and never reached a result were hidden.

| Field | Decision |
|---|---|
| Source, method | Logs · E (unchanged) |
| Unit | A **new** chat (not continued) that changed files, with a passing check (test, lint, type check, build) or a commit **after its first change** |
| Time | **Active minutes** from the first message to that result: the time between log entries, each gap capped at 5 minutes (`IDLE_CAP_MS`), so a break counts a few minutes at most (was wall clock) |
| Value, bands, minimum | Unchanged: the middle chat; PDF's bands, under 20 minutes Advanced, 20 to 45 Practicing, over 45 Basic; 5 chats |
| Cost | Chats over 45 active minutes, with their minutes, and the chats that changed files and never reached a result: "16 more chats changed files and never reached a passing check or a commit: Checked changes shows where no check was run." |
| Evidence | One per slow chat, longest first, quoting its first message: ""next, build the order tracker…": 119 active minutes to the first passing check or commit. Give Claude a check to run in your first message, such as "…and run the tests when done"." |
| Per chat, not per task | Only a chat's first result is timed: timing each task needs the review's task split (J), and R2 stays code only |
| Known gap | Commits made by hand outside Claude have no time in the chat's log, so they don't end the clock (R1 sees them, a day at a time) |
| Collect | No change: the times are already kept |
| Version | Metric version 42; review version stays 4 |
| Real-log check (22 Dec) | 0 tokens (`verify-data/scripts/r2_v42_after.py`). Month, 91 chats: **31 active minutes, Practicing**, over 23 chats; 10 over 45 minutes; 16 changed files and never reached a result (was 12 minutes, Advanced, over 37 chats, 17 of whose "results" came before any change, and one read 4,166 minutes for about 72 active). Reviewed chats: not enough data (was 7.2 minutes). Every other metric gives the same result as before |

### R1 · Work committed (agreed 22 Dec 2026)

Judged by kind of user and kept: committing in small steps protects everyone's work. Today's count only saw commits Claude ran, after any last change, so it was wrong for people who commit by hand (terminal, IDE, GitHub Desktop) or by hook, for chats whose last change was to an ignored file or one outside the repository (memory, plans), and for chats that changed only ignored files.

| Field | Decision |
|---|---|
| Source, method | Logs + git history · E (was Logs · E; the PDF says Insights · E). Read-only: `git check-ignore` and `git log`, no file contents or commit messages |
| Unit | A chat that changed files git tracks: committed or new, not ignored, in a git project (the repository's root found from each file) |
| Committed when | Every repository the chat changed has a commit after the last change to its tracked files: by Claude in the chat, or by the person (their `user.email`) touching those files within **24 hours**. With no git email, only Claude's commits count. A chat with more than 500 tracked files is checked on its latest 500 |
| Not counted | Chats that changed only ignored files or files outside git; repositories git can't read (the folder is gone, or git is missing) |
| Bands, minimum | PDF's, unchanged: under 30% Basic, 30% to under 60% Practicing, 60% or more Advanced; 5 chats |
| Cost | Changed files left uncommitted: "3 of your 5 chats that changed files in a git project left 16 changed files uncommitted. If something breaks, there's no saved point to go back to." |
| Evidence | One per uncommitted chat, most files first, on its last change, quoting its first message: ""I now have access to the supplier pages…": 39 files changed and never committed. Ask Claude to commit once the check passes." |
| Advice | Ask Claude to commit when the check passes, or add a Stop hook that reminds you of uncommitted changes (feature guide updated) |
| Collect | Each changed file's last change is kept (`editedAt`, replacing `editedInGit`); collect asks git and keeps `Session.git_work` (files, last change, who committed). Needs a new collect, 0 tokens |
| Version | Metric version 41; review version stays 4 |
| Real-log check (22 Dec) | Re-collected, 0 tokens (`verify-data/scripts/r1_v41_after.py`). Month, 91 chats: 25 changed tracked files (was 28 "in git"): 17 committed by Claude, 3 by you within a day, 5 not committed: **80%, Advanced** (was 43%, Practicing). Not committed: Project C "I now have access to the supplier pages…" (39 files), usage-coach "changes after the first review meeting…" (4), Project A "hi" (2; committed later, but after more than a day), Project A "check the delivery estimate…" (1), usage-coach "changes after the last review meeting…" (1). Reviewed chats: **86%, Advanced** (was 29%, Basic). Every other metric gives the same result as before |

### A5 · Model fit (agreed 22 Dec 2026)

Judged by kind of user and kept: a smaller model for routine work saves everyone something (price per token on the API, usage limits on a plan). The count was wrong for people who continue long chats, who send one message and let Claude work, and whose organisation picks the model.

| Field | Decision |
|---|---|
| Source, method | Logs · E + J (the review's `work: simple`), plus Config: managed settings |
| A quick chat | A **new** chat (not continued from earlier work), 3 messages or fewer, 2 changed files or fewer, and **20 model calls or fewer** (new: more means Claude did a long piece of work the review can't see from the messages). 20 is a proposed bar: in the real month it separates quick jobs (2 to 21 calls, up to about 6 minutes) from long ones (41 and 52 calls) |
| Unit and divisor | Unchanged: quick chats where every answer came from a top model (Opus, Fable, Mythos) and the review calls the work simple ÷ all quick chats |
| Bands, minimum | PDF's, unchanged: under 10% Advanced, 10% to 30% Practicing, over 30% Basic; 5 quick chats |
| Organisation sets the model | Managed settings (`/Library/Application Support/ClaudeCode/`, `/etc/claude-code/`, `C:/Program Files/ClaudeCode/` `managed-settings.json`) with `model` or `availableModels`: **no level**, "Set by your organisation" |
| Cost | Tokens of the simple chats on a top model (input, cache reads and writes, output, main chat, in the period): "In 2 of your 6 quick chats, the work was simple, but a top model did it: about 3.0M tokens on Opus 5.5 and Fable 5.2. The everyday model costs less per token and counts less against your plan's limits." No prices: they differ by plan |
| Evidence | One per chat, most tokens first, on its first message, with a readable model name: ""start the app": quick and simple, done on Opus 5.5 with about 400k tokens. Start a chat like this on the everyday model: /model sonnet before your first message." |
| Advice | Make the everyday model your default (`"model": "sonnet"` in `~/.claude/settings.json`) and switch up with /model for hard work, at the start of a chat, not partway (X3) |
| Collect | Each chat keeps its tokens (`Session.tokens`); setup reads whether managed settings set the model. Needs a new collect, 0 tokens |
| Version | Metric version 40; review version stays 4 |
| Real-log check (22 Dec) | Re-collected, 0 tokens (`verify-data/scripts/a5_v40_after.py`). Month, 91 chats, all on Opus 5.5: quick by the old test 33 (42.9M tokens), by the new test 29 (24.3M tokens). Left out: "Yes, continue" (52 calls, 9.8M), "test the whole report from start to end…" (41 calls, 4.3M), "check the setup docs…" (21 calls, 2.7M), and the continued "we have 20 products right…" (1.8M in the period; 30.7M in its whole log). No managed settings. **Reviewed chats: not enough data** (1 quick reviewed chat). The month's level needs the 29 quick chats reviewed (token cost to be given first). Every other metric gives the same result as before |

### A4 · Headless runs (agreed 22 Dec 2026)

Judged by kind of user. Retiring was offered (blind to CI, cloud tasks and runs that keep no log; Claude's own test runs counted; repeats A1) and declined: tightened instead, to see what can be seen and not mark anyone down for a job their work may not need.

| Field | Decision |
|---|---|
| Source, method | Logs + Config · E (was Logs · E) |
| Unit | Headless runs of the person's own jobs: sessions that ran without anyone typing, started with `claude -p` or from an app built on the Agent SDK (entry point `sdk-cli`, `sdk-ts` or `sdk-py`; the desktop app and terminal are `claude-desktop` and `cli`), grouped into jobs by their first prompt (case and spacing ignored). A GitHub workflow that runs Claude (`anthropics/claude-code-action`, or `claude … -p/--print` in a step, not in a comment) counts as a job in use, 4 runs. Not counted any more: `claude -p` that Claude ran inside a chat (a test or a one-off, and the shell parser also read heredoc text as commands) |
| Bands | PDF's, unchanged: 1–3 runs Practicing, 4 or more Advanced (so a CI workflow is Advanced) |
| No headless use | **No level**, "Not seen yet", left out of the card's average (was Basic). Chosen 22 Dec: the work may not need a job. New `Metric.unseen` text in the goals code |
| Minimum data | 5 chats (was none) |
| Not seen, and said so | Scheduled cloud tasks, and runs with `--no-session-persistence`: neither leaves a local log |
| Cost | Where A2 found repeated steps: "You also asked for the same steps again in other chats (33% in Repeated steps): steps that need no decisions can run as a job too." Shown only with a level, since code can't tell which routine needs no decisions |
| Evidence | One per job, most runs first, on its latest run: "Your job "Summarise the merged PRs" ran 2 times from 1 Dec to 8 Dec, with claude -p. Run it on a schedule, or in CI, so it runs without you." CI workflows are named in `why` (they have no chat to point at) |
| Advice | "Run a job on a schedule (cron or a scheduled task) or in CI, so it runs without you." |
| A1 | Its headless count uses the same rule: a headless session, or a CI workflow that runs Claude |
| Collect | Setup reads `.github/workflows/*.yml` / `*.yaml` at each project's git root, file names only (no secrets, no step text kept); files over 1 MB are skipped. Needs a new collect, 0 tokens |
| Version | Metric version 39; review version stays 4 |
| Real-log check (22 Dec) | Re-collected, 0 tokens (`verify-data/scripts/a4_v39_after.py`). Month, 90 chats: 0 headless sessions (all 111 chats are `claude-desktop`), no workflow that runs Claude in any of the 11 projects: **Not seen yet, no level** (was 2 runs, Practicing: the coach's own end-to-end test running its review with `claude -p`, and text inside a Python heredoc read as a command). Every other metric gives the same result as before |
| Found in passing | The shell parser (`_segments`) reads heredoc bodies as commands, which can also add false checks (C4, C5), commits (R1) and destructive commands (F4). Proposed as its own task |

### A3 · Skills and hooks in use (retired 22 Dec 2026)

| Field | Decision |
|---|---|
| What it was | Whether one of the person's own skills ran in a chat in the period, and whether a hook is set up in their own or a project's settings: neither 0% (Basic), one 50% (Practicing), both 100% (Advanced). Minimum 1. No cost, no examples |
| Real-log check (22 Dec, code only) | 50%, Practicing: own skills ran in 4 of 90 chats (`/transcribe-meetings` 2, `/vibe-wrapped` 2); the 13 bundled skills Claude ran by itself rightly didn't count. No hook of the person's own: every hook in the logs was the desktop app's (3,012 stop-hook callbacks, 135 context notes), and neither installed plugin has hooks |
| Why retired | Judged by kind of user. Since A1 counts only chosen features, it counts these same two, so A3 scored them twice on the card. It measured presence, not use, and got the level wrong for most kinds of user: a new user got a level after one chat; a power user got full credit for one skill run and one unused hook; a team member got credit for hooks a teammate put in the project's settings; anyone whose organisation sets hooks in managed settings showed "no hook"; a non-coder was Basic for hooks that rarely fit their work. Only someone who built their own automation was rated right, and A1 recognises them too. The one gap (A1 Advanced with no own skill or hook) only matters when one is needed, and then A2, M5 or C4 flags it with an example. Tightening it to "only when needed" was offered and declined: that is A1's skills and hooks lines again |
| Removed | The metric, its guide entry, demo text and tests. Reading the person's own skills and hooks stays: A1 uses it. Metric version 38. The other IDs are not renumbered. Known for A1, later: project hooks added by a teammate still count as chosen, and managed-settings hooks are not read |

### A2 · Repeated steps (agreed 22 Dec 2026)

Judged for all users: a raw count of chats grows with how much someone uses Claude, so a heavy user with 3 repeated chats in 200 is Basic while a light user with the same habit isn't. M4 and M5 moved to a share for the same reason. The Claude Code docs describe skills as saved instructions run with `/name`, the fix for steps typed again, so the metric stays.

| Field | Decision |
|---|---|
| Source, method | Logs · J + H (was written as H): the review marks each `routine`, in the same words for the same steps; code groups the labels, and a routine in 2 or more chats is repeated. Review guide unchanged (review version 4) |
| Unit and divisor | Reviewed chats with a repeated routine ÷ all reviewed chats (was a raw count of chats) |
| Bands | Advanced 10% or less, Practicing over 10% to 30%, Basic over 30% (was 1 chat or fewer / 2 / 3 or more), as M4 and M5 |
| Minimum data | 5 reviewed chats (was none) |
| Cost | Times the person typed each routine, in how many chats: "You asked for 1 set of steps again in later chats, 4 times in all: "Commit, push and open or update the PR" (2 chats). Make each a skill and run it with one command." |
| Evidence | One per routine (was one per message), most chats first (cost = chats), on its shortest message: "Commit, push and open or update the PR: you asked for this in 2 chats in Project A and Project E, 4 times, such as "Commit and push". Make it a skill in ~/.claude/skills, since it fits every project, and run it with /its-name." |
| Advice | Where to save the skill: one project → `<project>/.claude/skills`, or `~/.claude/skills` if it fits every project; several projects, or chats outside one → `~/.claude/skills` |
| Code | Shares M4 and M5's counting function (`_told_again`). A2 was the last metric counted as a number of chats, so that kind (`chats`) was removed from the goals code. A1's skills line picks up the new example |
| Left out | Matching a routine to a skill the person already has (a skill's name is no reliable match); headless runs (code can't tell a routine needs no decisions). A yes to Claude's offer counted as a routine waits for the review raise (see "Saved for the one-time review raise") |
| Version | Metric version 37; review version stays 4. No new collect or review |
| Real-log check (22 Dec) | Saved reviews, 0 tokens (`verify-data/scripts/a2_v37_after.py`). **2 of 9 chats, 22%, Practicing** (was "In 2 of 9 chats", Practicing), next month 16% or less. 1 example instead of 4, the one above. Every other metric gives the same result as before the change (compared against the A1 commit's code) |
| Today (22 Dec, code only) | 10 reviewed chats in 9 sessions; 4 routine notes, all "Commit, push and open or update the PR" (Project A 3, Project E 1); one of them is "Yes, go ahead and push it", a yes to Claude's offer |

### A1 · Power features used (agreed 22 Dec 2026)

Kept as the parameters PDF defines it: 10 features, bands by count. An earlier rework (narrowed to parallel edits in worktrees, metric versions 34 and 35) was reverted the same day; this one starts again from the PDF. Judged for all users: the old count gave credit for what Claude Code does by itself (the docs say Claude picks a skill when the task matches its description, and delegates to subagents on its own), so anyone scored those just by using Claude Code.

| Field | Decision |
|---|---|
| Source, method | Unchanged: Logs + Config · E |
| Unit and divisor | Unchanged: features chosen, out of the 10 that apply (plan mode, CLAUDE.md, skills, hooks, subagents, worktrees, MCP servers, allow rules, /compact, headless runs); worktrees apply only with git |
| What counts as chosen (new) | **Plan mode:** the person turned it on (Shift+Tab); plan mode entered because Claude called `EnterPlanMode` doesn't count until it is off again. **Skills:** a skill the person typed, or one of their own (skill folders, installed plugins) that Claude ran; skills that come with Claude don't count. **Subagents:** the person's latest typed message asks for one ("use a subagent", "spawn 3 agents", "agents in parallel"; a bare "agent" doesn't count, since people build agents of their own), or a subagent type that isn't built in ran. Only messages the person typed are read: not compaction summaries, Claude Code's notes or a subagent's prompts. **Worktrees:** `EnterWorktree`, a subagent with worktree isolation, a project folder that is a worktree, or a chat that ran in one (its checkout isn't the repository). **/compact:** typed. **CLAUDE.md, hooks, MCP servers, allow rules, headless runs:** unchanged (headless is a headless session, not `claude -p` Claude ran in a chat, which A4 counts) |
| Bands | Unchanged: 0–3 Basic, 4–7 Practicing, 8 or more Advanced (40% and 80% of those that apply, so 8 of 9 is Advanced when worktrees don't apply) |
| Minimum data | 5 chats in the period (was none) |
| Cost (new) | Each unused feature shows what going without it cost, from the metric that measures that: subagents from X6 (side work), plan mode from C1, /compact from X1, CLAUDE.md from M1, skills from A2, hooks from M5. Worktrees: times two chats in one repository changed files in one copy at the same time (a message is worked on until the next one). MCP servers, allow rules and headless runs show no cost: nothing measures one |
| Evidence (new) | One per unused feature that has a cost, costliest first (cost = the owner metric's priority, the same one the report ranks by; for worktrees, the share of chats that shared a copy): the feature's line, then the owner's costliest example. "Plan mode (Shift+Tab) lets you fix the plan before a big change: you didn't use it this period. Plan before big changes (43%): This task changed 40 files…". A feature in use shows nothing, even when its metric found something |
| Advice (new) | `why` names the feature that would have helped most: "You chose 4 of the 10 features: … Not used yet: … The one that would have helped most: plan mode, then skills, /compact." The skill's instructions explain that one |
| Collect | Each chat records its checkout (the folder holding .git) and repository (shared by all its worktrees); a worktree Claude Code made is known by its path even after removal. Needs a new collect, 0 tokens |
| Version | Metric version 36 (34 and 35 were used by the reverted work, and saved reports may carry them); review version stays 4 |
| Real-log check (22 Dec) | Re-collected, 0 tokens (`verify-data/scripts/a1_v36_after.py`). **Month, 90 chats: 4 of 10, 40%, Practicing** (was 6 of 10): CLAUDE.md, skills (your own /transcribe-meetings and /vibe-wrapped, typed in 4 chats), MCP servers, /compact. Out: plan mode (the one plan-mode chat started with Claude's `EnterPlanMode` at 12:36, plan mode on at 12:42) and subagents (all 108 calls built-in, none asked for; a first rule read a compaction summary as a request, fixed). Worktrees: 2 times two chats changed one copy at once (Project A 27 Nov, 1 and 10 files; usage-coach 21 Dec, 1 and 2). **Reviewed chats (10): 10%, Basic**, costliest first: plan mode (C1, 40 files changed at once), skills (A2, "Commit, push and open or update the PR" in 2 chats), /compact (X1, 36 messages shortened twice). No subagent cost there: X6 found nothing to delegate in the reviewed chats. Every other metric gives the same results before and after the collect |

### M5 · Repeated mistakes (agreed 22 Dec 2026)

| Field | Decision |
|---|---|
| A repeat | Unchanged: the review notes each mistake of Claude's the person had to correct that could happen again in other chats, in the same words for the same mistake; a mistake noted in 2 or more chats is repeated. The review guide stays as it is (review version 4), so a correction typed as a wish ("leave out the co-author tag") can still land in M4 as a rule |
| Value | A share (was a raw count of chats): reviewed chats with a repeated mistake ÷ all reviewed chats |
| Bands, minimum | Advanced 10% or less, Practicing over 10% to 30%, Basic over 30% (was 1 chat or fewer / 2 / 3 or more); 5 reviewed chats |
| Why | "Claude made 2 mistakes again in later chats, and you corrected them 5 times in all: "Used npm instead of pnpm" (3 chats), … Fix each once and you won't correct it again." |
| Evidence | One per mistake (was one per message), most chats first (cost = chats), on its shortest message: "Used npm instead of pnpm: you corrected this in 3 chats in shop, 4 times, such as "use pnpm". Add a "don't" line to shop's CLAUDE.md, or to your personal one if it fits every project. If it must never happen, a PreToolUse hook can block it." For several projects, or chats outside one: the personal ~/.claude/CLAUDE.md, as in M4 |
| Kept apart from M4 | Merging into one "told Claude again" metric was offered and declined: M5 carries the hook fix for what must never happen |
| Version | Metric version 33; review version stays 4. No new collect or review |
| Real-log check (22 Dec) | Saved reviews, no tokens: 0 of 9 chats, 0%, Advanced, no examples. M4 and the earlier checks (S1 to S5, C1 to C5, X1, X2, X6, M1, M2) give the same results. M4 and M5 now share one counting function |
| Today (22 Dec, code only) | 10 reviewed chats, 0 mistake notes; the 7 corrections were each a one-off about that chat's content. "Not seen", Advanced |

### M4 · Repeated instructions (agreed 22 Dec 2026)

| Field | Decision |
|---|---|
| A repeat | Unchanged: the review notes each rule (a wish about how Claude should work or write that would also make sense in other chats), in the same words for the same rule in any wording or language; a rule noted in 2 or more chats is repeated |
| Value | A share (was a raw count of chats): reviewed chats with a repeated rule ÷ all reviewed chats |
| Bands, minimum | Advanced 10% or less, Practicing over 10% to 30%, Basic over 30% (was 1 chat or fewer / 2 / 3 or more, whatever the sample); 5 reviewed chats |
| Why | "You typed 3 rules again in later chats, 12 times in all: "Keep it short" (4 chats), "Don't add a co-author tag" (3 chats), "Explain in simple words for the end user" (2 chats). Save each once and you won't type it again." |
| Evidence | One per rule (was one per message), most chats first (cost = chats), on its shortest message: "Keep it short: you asked for this in 4 chats in Project A and Project E, 6 times, such as "make it short". Add it once to your personal ~/.claude/CLAUDE.md, since it fits every project." For a rule seen in one project only: "… Add it to Project A's CLAUDE.md, or to your personal one if it fits every project." (The CLAUDE.md draft still collects every repeated rule for the personal file) |
| Version | Metric version 32; review version stays 4. No new collect: the reviews are reused |
| Real-log check (22 Dec) | Saved reviews, no tokens (S1 to S5, C1 to C5, X1, X2, X6, M1 and M2 give the same results). The 10 reviewed chats come from 9 sessions, and the report counts sessions as chats: **4 of 9, 44%, Basic**. Why: "You typed 3 rules again in later chats, 12 times in all: …". Examples: "Keep it short: you asked for this in 4 chats in Project A and Project E, 6 times, such as "make it short". Add it once to your personal ~/.claude/CLAUDE.md, since it fits every project."; "Don't add a co-author tag: … in 3 chats in Project A, 4 times, such as "leave out the co-author tag". Add it to Project A's CLAUDE.md, or to your personal one if it fits every project." |
| Today (22 Dec, code only) | 10 reviewed chats, 13 rule notes. Repeated: "Keep it short" 4 chats, 6 times (Project A, Project E); "Don't add a co-author tag" 3 chats, 4 times (Project A); "Explain in simple words for the end user" 2 chats (Project A, Project E; one not in English). None was in a CLAUDE.md the chat loaded. 4 of 10 chats: "In 4 of 10 chats", Basic |

### M3 · Kept up to date (retired 22 Dec 2026)

| Field | Decision |
|---|---|
| What it was | Projects whose CLAUDE.md changed (file date on disk) in the last 90 days, out of projects that have one. Bands 75% / 25%. Tip: when you correct Claude twice, add the rule |
| Real-log check (22 Dec, code only) | 2 of 2 projects with a CLAUDE.md changed recently (Claude Usage Coach 8 days ago, usage-coach today): 100%, Advanced. In all the logs Claude edited a CLAUDE.md with its edit tools twice (once when the person had asked about it); the reviewed chats repeated "Keep it short" in 3 chats and "Don't add a co-author tag" in 2 (M4) |
| Why retired | It measured a date, not a habit or a cost, for anyone: a stable project's file can rightly stay unchanged, a fresh one can miss the rule Claude keeps getting wrong, and a clone, branch switch or editor save resets the date. CLAUDE.md changes only when the person edits it or asks Claude; Claude's own notes are auto memory, a separate file. The cost of a file that falls behind is counted, with examples, by M4 and M5. "Rules added after they repeat" was offered and declined (fuzzy matching, overlaps M4) |
| Removed | The metric, its guide entry and demo text (and the demo's aged CLAUDE.md), the collect step's file date per project (`memory_changed`, `memoryFresh`) and their tests. Metric version 31. The other IDs are not renumbered |

### M2 · CLAUDE.md health (agreed 22 Dec 2026)

| Field | Decision |
|---|---|
| Source | What Claude Code says it loaded into each chat: the log's `instructions` attachments (files with path, type and content: Project, User, Local, rules, imports) and `nested_memory` attachments (a subfolder's CLAUDE.md, loaded once Claude worked there). Only each file's path, type, line count, size and first repeated rule are kept, never its text. Auto memory (`AutoMem`, MEMORY.md) is left out: Claude writes it and Claude Code loads only its first 200 lines. A chat whose log has no such record (older Claude Code) uses the files on disk instead: the personal ~/.claude/CLAUDE.md and its project's own CLAUDE.md files, as before |
| Unit | Per chat (was per file): chats that loaded a file that is too long or repeats a rule ÷ chats that loaded any instruction file |
| A problem | Unchanged: over 200 lines (`MAX_LINES`), or the same rule twice (headings, tables, code and lines under 15 characters may repeat) |
| Bands, minimum | Unchanged: Advanced 0%, Practicing over 0% to 50%, Basic over 50%; minimum 5 chats (was 1 file) |
| Why | "3 of your 40 chats loaded a CLAUDE.md that is too long or repeats a rule: about 210k tokens of instructions in all." (tokens = the problem files' characters ÷ 4, once for each chat that loaded them) |
| Evidence | One per file, costliest first (cost = tokens × chats), on the first message of the latest chat that loaded it: "CLAUDE.md in Project A has 412 lines (about 6k tokens) and was loaded in 34 chats. Keep it under 200 lines; move steps into skills, or into .claude/rules with paths." For a repeat: "… repeats "Always run the tests" … Keep each rule once." |
| Version | Metric version 30; review version stays 4 |
| Real-log check (22 Dec) | Month collected again (no tokens; S1 to S5, C1 to C5, X1, X2, X6 and M1 give the same results). 79 of 89 chats have a record of what was loaded, 10 use the disk. **19 chats loaded a CLAUDE.md; none too long or repeating: 0%, Advanced**, no examples. Largest file loaded: usage-coach/CLAUDE.md, 8 lines, about 128 tokens. When nothing is found the why reads "None of your 19 chats that loaded a CLAUDE.md loaded one that is too long or repeats a rule." |
| Today (22 Dec, code only) | Month: 2 files on disk, neither too long nor repeating: 0%, Advanced. Logs: instruction files in 17 chats, all small (Claude Usage Coach/CLAUDE.md 24 tokens in 17 chats, usage-coach/CLAUDE.md 124 tokens in 9, Project A frontend/mobile CLAUDE.md importing AGENTS.md, 31 tokens in 1); auto memory up to 830 tokens. Median chat about 120 tokens of instructions (`verify-data/scripts/m2_probe.py`) |

### M1 · CLAUDE.md coverage (agreed 22 Dec 2026)

| Field | Decision |
|---|---|
| Unit | Per chat (was per project): chats in a project that has a CLAUDE.md ÷ all chats in projects. Chats outside a project (home, temporary and Claude's own scratch folders) are left out, as before |
| Has a CLAUDE.md | `CLAUDE.md`, `.claude/CLAUDE.md` or `CLAUDE.local.md` in the project folder, or `CLAUDE.md` or `CLAUDE.local.md` in a folder above it, stopping below the home folder (and never the filesystem root); or a `.md` file in the project's `.claude/rules/` (any depth). The personal `~/.claude/CLAUDE.md` does not count: it is not about one project. Rule from the Claude Code memory docs (22 Dec): "Claude Code loads CLAUDE.md and CLAUDE.local.md from your current working directory and the directories above it", skips the root, and loads `.claude/rules/` files without `paths` at launch (path-scoped ones when Claude touches a matching file) |
| Bands, minimum | Unchanged: Advanced 100%, Practicing 50% to under 100%, Basic under 50%; minimum 5 chats (was 1 project) |
| Weight | Unchanged: chats in projects without one ÷ all chats, halved (a missing file is a chance, not a problem seen) |
| Why | "69 of your 87 project chats ran in 9 projects with no CLAUDE.md. Each chat there starts without the project's folders, commands and rules." |
| Evidence | One per project without one, most chats first (cost = chats), on the first message of its latest chat: "Project A: 34 chats and 484 messages in this period, with no CLAUDE.md. Run /init there, then trim it to what Claude gets wrong." |
| Not counted as a cost | Chats with and without a CLAUDE.md barely differed in how they started (13% against 0% began with 3 or more searches before opening a file), so M1 stays a setup check |
| Also follows | The CLAUDE.md drafts are offered only for projects with no CLAUDE.md here or above. M2 (health) and M3 (kept up to date) still read the project's own files |
| Version | Metric version 29; review version stays 4 |
| Real-log check (22 Dec) | Month collected again (no tokens; S1 to S5, C1 to C5, X1, X2 and X6 give the same results). **18 of 87 project chats, 21%, Basic.** Why: "69 of your 87 project chats ran in 9 projects with no CLAUDE.md. …" First example: "Project A: 34 chats and 484 messages in this period, with no CLAUDE.md. Run /init there, then trim it to what Claude gets wrong." Then Project C (12), Project B (11), Project F (4) |
| Today (22 Dec, code only) | Month: 2 of 11 projects, 18%, Basic. By chats: 18 of 87, 21%. Project A 34 chats, Project C 12, Project B 11 (none has one); Claude Usage Coach (2 lines) and usage-coach (8 lines) have one. No personal ~/.claude/CLAUDE.md, no parent files beyond Claude Usage Coach, no `.claude/rules/` |

### X6 · Side work delegated (agreed 22 Dec 2026)

| Field | Decision |
|---|---|
| Unit | Per request of the person's (was per chat): a **big side search** is a request where Claude's own looking around added 20k tokens or more (`SIDE_TOKENS`) to the main chat. Looking around = the output of searches (Grep, Glob, and shell commands with grep, rg, find and the like) plus files Claude read (Read, or a shell viewer such as cat or sed on one file) and did not change in the same request. Files it changed are the work itself, not side work. Tokens = characters ÷ 4; an image counts as 1,600 tokens |
| Delegated | A subagent (Agent or Task) ran **for that request** (was: anywhere in the chat) |
| Value | Delegated big side searches ÷ all big side searches |
| Bands, minimum | Unchanged: Advanced 40% or more, Practicing 10% to under 40%, Basic under 10%; 5 requests |
| Why | "In 12 of your 14 requests where Claude's own searching and reading added 20k tokens or more, it did it in your main chat. That text was read again with every later message: about 16M tokens." |
| Evidence | The request: "Claude searched 28 times and read 43 files here, adding about 74k tokens to the chat. It was read again with each of your next 12 messages. Next time, say: use a subagent to find where X is handled." Costliest first (cost = tokens × later messages, as for long pastes) |
| Logs | Each request also keeps `searches`, `reads`, `lookedChars` (characters by file read; searches under "") and `subagent`. The chat-level `widestSearch`, `widestSearchAt` and `delegated` are removed (nothing else used them). Needs a new collect (no tokens) |
| Version | Metric version 28; review version stays 4 |
| Shell reads | A viewer's files are told apart from its options, their values and a sed or awk script (`sed -n 1,40p a.py` reads a.py). Whether a file was opened (P2, C1) keeps its first, looser rule, so no earlier result moves; the looser rule also takes `head -n 5` with no file as opening one, which can be tightened with P2 |
| Real-log check (22 Dec) | Month collected again (no tokens; no earlier per-message field changed, and S1 to S5, C1 to C5, X1 and X2 give the same results). **17 requests, 2 delegated: 12%, Practicing** (today's rule: 20%). Why: "In 15 of your 17 requests … about 10.5M tokens." Costliest example: "Claude searched 2 times and read 27 files here, adding about 43k tokens to the chat. It was read again with each of your next 66 messages." The probe found 14, because it counted the Read tool only; shell reads add 3 |
| Today (22 Dec, code only) | Month: 56 chats with a request of 5 or more searches, 11 with a subagent anywhere: 20%, Practicing. 5 searches add little (median about 4k tokens). Requests adding 20k+: 14 in 13 chats, 2 delegated, about 16M tokens read again later; 10k+: 55, 4 delegated, about 30M (`verify-data/scripts/x6_probe.py`, Read tool only) |

### X5 · Unused MCP servers (retired 22 Dec 2026)

| Field | Decision |
|---|---|
| What it was | MCP servers the person set up (`~/.claude.json`, a project's `.mcp.json`) that no chat used, out of all they set up. Account connectors and plugins left out. Bands 0% / over 0% to 50% / over 50%. Tip: turn them off with `/mcp`. No cost and no examples |
| Real-log check (22 Dec, code only) | No servers set up by hand, so no data. All 24 servers in the chats came with the app, the Claude account or a plugin; 9 were never used. The logs record how each reached Claude (`deferred_tools_delta`, `mcp_instructions_delta`): in all 89 chats every server's tools were listed by name only. Unused ones cost about 10 to 540 tokens a chat each (Claude Data 540, Google Calendar 190, app built-ins 10 to 60): about 55k tokens in the month of 2,674M sent, mostly read from the cache (`verify-data/scripts/x5_probe.py`, `x5_servers.py`) |
| For others (Claude Code MCP docs, 22 Dec) | "Tool search is enabled by default": tools are deferred and only names and server instructions load, so "adding more MCP servers has minimal impact on your context window". Loaded in full only for models before Opus 4, Sonnet 4 and Haiku 4.5, older Google Cloud models, Microsoft Foundry on Azure, `ENABLE_TOOL_SEARCH=false`, `auto` while all tools are under 10% of the context, `alwaysLoad`, a denied ToolSearch, `CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS` and HIPAA sessions |
| Why retired | For nearly everyone an unused server costs a few hundred cached tokens a chat, so the advice saves almost nothing. Counting only servers loaded in full was offered and declined (22 Dec) |
| Removed | The metric, its guide entry, demo text and test. The setup reader still reads server names, because Power features used (A1) counts MCP as a feature. Metric version 27. The other IDs are not renumbered |

### X4 · Cache efficiency (retired 22 Dec 2026)

| Field | Decision |
|---|---|
| What it was | Tokens read from the cache ÷ all tokens sent in the main chat. Bands under 70% / 70% to under 90% / 90% or more. Never ranked: it only "supported" X2 and X3, with no examples |
| Real-log check (22 Dec, code only) | Month: 2,674M tokens sent in 89 chats, **98.6% read from the cache**, Advanced. The rest: new part of each message 18.2M (normal), breaks over an hour 15.6M (X2), chat starts 2.1M, after a compaction 1.1M (X1), model change or no clear cause 0.1M (X3). With every cold restart and model change at no cost it would read 99.2%. Median chat 98%; the one small chat 79% (`verify-data/scripts/x4_probe.py`) |
| Why retired | Every message reads the whole chat again from the cache, so the share mostly shows how long chats run, for anyone: about 50 to 70% for 2 or 3 messages, 85 to 90% for 10, 97 to 99% for 30 or more. Long chats score Advanced whatever happens, short chats (a new chat per task, as X1 asks) score low, and the waste a person can fix is too small to move it. X2 and X3 count that waste with its tokens and examples |
| Removed | The metric, its guide entry and demo text, and the log reader's sent and cached token totals, which nothing else used. A run saved before the upgrade still loads (fields since removed are left out). Metric version 26. The other IDs are not renumbered |

### C6 · Tool errors (retired 22 Dec 2026)

| Field | Decision |
|---|---|
| What it was | Tool calls that came back with an error, out of all tool calls (main chat). Bands under 5% / 5% to 15%. Tip: put the project's commands in CLAUDE.md |
| Real-log check (22 Dec) | Month: 229 of 11,518 calls, 2.0%, Advanced. Most errors were not about the project's setup: shell commands that ended in an error (147, including failing tests, which C5 counts), the person saying no or auto mode refusing (33), app and browser tools (about 60), and edit before read (14, the guard behind C2). Errors a CLAUDE.md line would prevent (command not found, missing module, wrong file or option): 11 of 8,468 shell commands, 0.1% |
| Why retired | Narrowed to setup errors it would nearly always read Advanced, and each such error costs one retry that Claude usually fixes in its next command: seconds, not minutes, for anyone. Keeping CLAUDE.md useful is already measured by M1 to M5, which are tied to real lost time (corrections and repeated rules) |
| Removed | The metric, its guide entry and demo text, and the log reader's tool call and tool error counts, which nothing else used. The other IDs are not renumbered |

### C2 · Explore before edit (retired 21 Dec 2026)

| Field | Decision |
|---|---|
| What it was | Existing files Claude read before its first change to them, out of all existing files it changed (Read tool and `cat`) |
| Real-log check (21 Dec) | Month: 39 of 43 existing files read first, 91%. All 4 misses were in fact read first: two with `sed -n` in the shell, one with `grep -B/-A` around the lines it changed, and one where Claude's Edit failed with "File has not been read yet", then it read the file and the next edit worked. Fixed, the number is 43 of 43 |
| Why retired | Claude Code's Edit tool already refuses to change a file it hasn't read, so the number measured a built-in guard, not the person's habit, and was nearly always 100% with no advice to give. Looking before building is already measured by C1 (a plan, or talking first, before big changes) and P2 (naming the file, and the searches Claude needed without it) |
| Removed | The metric, its guide entry and demo text, and the log reader's `editedExisting` and `readFirst` lists, which nothing else used. Shell commands that show a file still count as opening it for P2. The other IDs (C3 to C6) are not renumbered |

