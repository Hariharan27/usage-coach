# Claude Usage Coach: Claude usage + DORA metrics (v2 draft)

Working note, 17 Dec 2026. Draft to discuss; not yet in the requirements.
Replaces the "6 + 4" list in [key-metrics-and-dora.md](key-metrics-and-dora.md).

**The ask:** metrics that cover both Claude usage and DORA, and that **help the team use Claude better**, not just report on it.

**What changes from v1:** in v1 the 6 usage metrics and the 4 DORA metrics sat side by side and the DORA rows had no action. In v2 every metric is joined into one chain, so a bad delivery number always leads to a Claude habit to fix and a feature that fixes it.

```
Claude habits  ──►  Bridge metrics  ──►  DORA outcomes
(how people use       (what Claude-made      (does the team ship
 Claude, per person)   changes look like)     faster and safer?)
      ▲                                              │
      └──────────── action: fix this habit ◄─────────┘
```

---

## The 12 at a glance

| # | Metric | Layer | Target | Seen by |
|---|---|---|---|---|
| 1 | Deployment frequency | DORA outcome | Rising trend | Team |
| 2 | Lead time for changes, **split into stages** | DORA outcome | Falling trend; elite under 1 day | Team |
| 3 | Change failure rate | DORA outcome | 15% or less | Team |
| 4 | Time to restore service | DORA outcome | Falling trend; elite under 1 hour | Team |
| 5 | Claude-assisted change share | Bridge | Rising trend | Team |
| 6 | Size of Claude-assisted PRs | Bridge | Median under 400 changed lines | Team |
| 7 | Churn on Claude-assisted code | Bridge | Under 10% rewritten within 21 days | Team |
| 8 | Clear first prompts | Claude habit | 70% or more | Person (team total if shared) |
| 9 | Corrections per task | Claude habit | Under 1.5 | Person |
| 10 | Plan before big changes | Claude habit | 50% or more | Person |
| 11 | Checked changes | Claude habit | 60% or more | Person |
| 12 | Repeated work (instructions and procedures) | Claude habit | 0 repeats | Person |

**Why 4 + 3 + 5:** DORA says *whether* delivery is getting better. The bridge metrics say *whether Claude is part of the reason*. The habits say *what each person changes on Monday*.

---

## Layer 1: DORA outcomes (team)

Every DORA number is shown **twice**: for Claude-assisted changes and for all other changes. That split shows whether Claude is helping, and on which metric.

| # | Metric | How we count it | Why the split matters |
|---|---|---|---|
| 1 | **Deployment frequency** | Production deployments per week | Shows whether faster coding turns into more releases |
| 2 | **Lead time for changes** | Median hours from first commit to production, **in 4 stages: coding → waiting for review → in review → merge to deploy** | Claude shortens *coding*. If *waiting for review* grows, Claude has only moved the bottleneck. The stage view shows that |
| 3 | **Change failure rate** | Deployments followed by a rollback, hotfix or incident ÷ all deployments | The main quality risk of AI-written code. Claude-assisted should be **no higher** than the rest |
| 4 | **Time to restore service** | Median hours from an incident opening to resolving | Claude helps with debugging and log reading. Shows whether people use it during incidents |

A change counts as **Claude-assisted** when a commit in its PR has the `Co-Authored-By: Claude` line, or was made on the branch of a Claude session. This is labelled an estimate, because people can edit that line.

## Layer 2: bridge metrics (team)

These join Claude use to delivery. Without them, DORA can't tell whether Claude helped.

| # | Metric | How we count it | What it tells the team |
|---|---|---|---|
| 5 | **Claude-assisted change share** | Merged PRs with a Claude commit ÷ all merged PRs | Real adoption in delivered work, not just chat activity |
| 6 | **Size of Claude-assisted PRs** | Median changed lines per Claude-assisted PR | Big AI PRs are slow to review and fail more often. This is the most common link between Claude use and worse lead time and failure rate |
| 7 | **Churn on Claude-assisted code** | Lines from Claude-assisted PRs changed or deleted again within 21 days ÷ lines added | Code accepted without being understood. An early warning: it shows up before failures do |

## Layer 3: Claude habits (person)

These are the levers. They come from each person's own logs, and all 5 already have counting rules in requirements v4.

| # | Metric | What it measures | Target | Must-have feature | Example |
|---|---|---|---|---|---|
| 8 | **Clear first prompts** | First prompt gives the file, the goal and how to check | 70% or more | `@` file references + a definition of done | "Fix the 401 after refresh in @auth/session.ts. Done when `npm test -- auth` passes." |
| 9 | **Corrections per task** | "No, not that" messages per task | Under 1.5 | Esc, `/rewind`, `/clear` | After 2 corrections, `/rewind` and ask again with a better prompt |
| 10 | **Plan before big changes** | Plan mode before changes to 4+ files | 50% or more | Plan mode (Shift+Tab) | "Plan it, then do step 1 only" keeps each PR small |
| 11 | **Checked changes** | Edits proved by a test, lint or build in the same task | 60% or more | Ask for proof, then a hook | A hook runs the tests after every edit, so the check is never skipped |
| 12 | **Repeated work** | Same instruction, correction or pasted procedure in 3+ sessions | 0 | CLAUDE.md for rules, skills for procedures | "money is never a float" in CLAUDE.md; release steps become `/release-notes` |

---

## The lever map: which habit moves which DORA metric

This is the part that makes the metrics useful. When a DORA number is off, the team reads across the row.

| If this is off… | Look at this bridge metric | Then these habits | Action for the team |
|---|---|---|---|
| **Lead time**, *coding* stage | Claude-assisted share (5) | Clear first prompts (8), Corrections per task (9) | Prompt training; team CLAUDE.md so Claude knows the codebase from turn 1 |
| **Lead time**, *review* stages | PR size (6) | Plan before big changes (10) | Plan mode + "one step per PR"; ask Claude to summarise the PR and its risks for the reviewer |
| **Change failure rate** | Churn (7), PR size (6) | Checked changes (11), Plan before big changes (10) | A test hook on the shared repo; a "done when tests pass" rule in CLAUDE.md |
| **Time to restore** | — | Clear first prompts (8) | A team `/incident` skill: read the logs with `@`, find the recent deploys, propose a rollback |
| **Deployment frequency** | Claude-assisted share (5), PR size (6) | Repeated work (12) | Automate release steps as skills or headless `claude -p` jobs in CI |
| **Churn** rising | — | Checked changes (11), Corrections per task (9) | Code review of Claude PRs focuses on "does the author understand it"; ask Claude to explain before accepting |

### Three example readings

1. *Lead time fell from 3.1 to 2.4 days, but the waiting-for-review stage rose from 6 to 14 hours, and Claude PRs average 900 lines.*
   → Claude made coding faster, but the PRs are too big to review. Action: plan mode and smaller PRs. Watch metric 6 next month.
2. *Change failure rate is 22% for Claude-assisted changes and 11% for the rest. Checked changes are at 35%.*
   → AI code is reaching production untested. Action: a test hook in the repo and a CLAUDE.md rule. Watch metric 3 next month.
3. *Claude-assisted share is 15%, while individual reports show heavy Claude use.*
   → People use Claude for exploring but not for delivered work, often because they don't trust it. Action: a session on checked changes and plan mode.

---

## How the team uses it: a monthly 30-minute review

1. **Look at DORA** (1–4), split by Claude-assisted vs other. Pick the **one** metric that is worst or getting worse.
2. **Follow the lever map** to the bridge metric and habits behind it.
3. **Agree on one team fix**: a shared CLAUDE.md rule, a hook, a skill, or a training topic.
4. **Each person** checks their own `/usage-coach` report for the matching habit. That stays private.
5. **Next month:** did the chosen DORA metric move? Keep the fix, or try the next lever.

One metric and one fix a month. The aim is a change in behaviour, not a bigger dashboard.

---

## Data sources

| Data | Source | Metrics |
|---|---|---|
| Claude Code logs | Each person's machine (already built) | 8–12 |
| Commits and the Claude line | Git history | 5, 7 |
| PRs: size, open, review and merge times | GitHub or GitLab | 2, 5, 6 |
| Deployments | CI/CD pipeline | 1, 2, 3 |
| Incidents, rollbacks, hotfixes | Incident tool or issue tracker | 3, 4 |

Layer 3 works today. Layers 1 and 2 need git, PR and CI/CD data, which is phase 2 in requirements v4 §11.

## Guardrails

- **DORA and bridge metrics are team-level only.** Never per person, never for ranking or performance review.
- **Habits stay private** to each person unless they choose to share a numbers-only summary (v4 privacy rules).
- **Groups of 5 or more** for any team view.
- **Compare a team with itself over time**, not with other teams that have different release processes.
- **Don't push Claude-assisted share for its own sake.** It is only good if failure rate and churn hold steady. This is why share is never shown without them.
- **Correlation, not proof:** the split shows where Claude helps or hurts, but other changes happen at the same time. Labelled as such.

## What stayed out, and why

| Metric | Why |
|---|---|
| Cost per task, model fit, cache efficiency | About cost, not about using Claude better. They stay in the full report |
| DORA "rework rate" (2024) | No agreed levels yet. Churn (7) covers the same risk for Claude code |
| Safety (risky allow rules, secret files) | Always shown as an alert when above 0, so it needs no place in the 12 |
| Long loops, early stops, pasted bulk | They feed corrections per task (9) and stay in the full report |

---

## Open questions

1. **Is 12 the right number,** or does she want a shorter headline set? A possible 5-metric headline: lead time by stage, change failure rate (split), Claude PR size, checked changes, corrections per task.
2. **Which tools does the team use:** GitHub or GitLab, which CI/CD, which incident tracker?
3. **What counts as a deployment:** a production deploy job, a release tag, or a merge to main?
4. **Pilot team:** which team's repos and pipeline should prove this first?
5. **Is the `Co-Authored-By` line kept** in the team's commits, or do squash merges remove it? If it's removed, we need the session-branch method.
6. **Timing:** a one-off manual report for the pilot now, or wait for phase 2?
