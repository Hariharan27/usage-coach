# Claude Usage Coach: the first 10 metrics

Working note, 17 Dec 2026. This follows the last review meeting, which asked for a **short first list of 10 metrics**: metrics that help people use Claude better, each with the must-have feature or skill that fixes it, plus the **DORA metrics**. It is a draft to discuss and is not yet in the requirements. Once agreed, it becomes a section in requirements v5.

Related: [requirements-v4.md](requirements-v4.md) (all 26 metrics, §4) and [one-page-summary.md](one-page-summary.md).

---

## The 10 at a glance

| # | Metric | Group | Target | Must-have feature or skill |
|---|---|---|---|---|
| 1 | Clear first prompts | Claude usage | 70% or more | `@` file references and a definition of done |
| 2 | Corrections per task | Claude usage | Under 1.5 | Esc, `/rewind` and `/clear` |
| 3 | Plan before big changes | Claude usage | 50% or more | Plan mode |
| 4 | Checked changes | Claude usage | 60% or more | Ask for proof, then a hook |
| 5 | Repeated instructions | Claude usage | 0 | CLAUDE.md |
| 6 | Pasted procedures | Claude usage | 0 | Skills |
| 7 | Deployment frequency | DORA | Rising trend | — |
| 8 | Lead time for changes | DORA | Falling trend | — |
| 9 | Change failure rate | DORA | 15% or less | — |
| 10 | Time to restore service | DORA | Falling trend | — |

**Why this split:** the 6 usage metrics are the habits that most change how well someone uses Claude. The 4 DORA metrics show whether the team delivers faster and more safely as a result.

---

## Part A: 6 Claude usage metrics

Each one is a habit the person can change in their next session. Each has one must-have feature, and the report teaches it using the person's own example. All 6 are already among the 26 metrics in requirements v4, so their counting rules exist.

| # | Metric | What it measures | Target | Must-have feature or skill | How to use it |
|---|---|---|---|---|---|
| 1 | **Clear first prompts** | Tasks whose first prompt gives the file, the goal and how to check the result | 70% or more | **`@` file references and a definition of done** | "Fix the 401 after refresh in @auth/session.ts. Done when `npm test -- auth` passes." |
| 2 | **Corrections per task** | "No, not that" messages per task | Under 1.5 | **Esc, `/rewind` and `/clear`** | Press Esc as soon as Claude goes the wrong way. After 2 corrections, `/rewind` or `/clear` and ask again with a better prompt |
| 3 | **Plan before big changes** | Plan mode used before changes to 4 or more files | 50% or more | **Plan mode** (Shift+Tab) | Ask for a plan, read and correct it, then let Claude edit |
| 4 | **Checked changes** | Edits proved by a test, lint or build in the same task | 60% or more | **Ask for proof, then automate it with a hook** | "…then run the tests and show me the result." A hook runs lint or tests after every edit, so the check is never skipped |
| 5 | **Repeated instructions** | The same instruction or correction given in 3 or more sessions | 0 | **CLAUDE.md** (`/init`, `#` to add a rule) | Write the rule once ("use pnpm", "money is never a float") and Claude follows it in every session |
| 6 | **Pasted procedures** | The same steps pasted 3 or more times | 0 | **Skills** (custom slash commands) | Turn the release-notes steps into `/release-notes` and run them with one line |

---

## Part B: 4 DORA metrics

DORA (DevOps Research and Assessment) is the industry standard for measuring how well a team delivers software. These are its four core metrics.

| # | Metric | What it measures | How we would count it | Elite level (DORA) |
|---|---|---|---|---|
| 7 | **Deployment frequency** | How often the team ships to production | Production deployments per week | On demand, several times a day |
| 8 | **Lead time for changes** | Time from the first commit to running in production | Median hours from a pull request's first commit to its deployment | Under 1 day |
| 9 | **Change failure rate** | Share of deployments that cause a failure in production | Deployments followed by a rollback, hotfix or incident, divided by all deployments | 0–15% |
| 10 | **Time to restore service** | Time to recover from a production failure | Median hours from an incident being opened to being resolved | Under 1 hour |

### How DORA links to Claude usage

Each DORA number is shown twice: **for changes made with Claude** and **for all other changes**.

- A change counts as made with Claude when a commit in its pull request has the `Co-Authored-By: Claude` line that Claude Code adds, or was made on the git branch of a Claude session. This is labelled an estimate, because people can edit or remove that line.
- This is how the 6 habits are tied to delivery. For example, if checked changes rise, the change failure rate for work done with Claude should fall.

### Where the DORA data comes from

The current tool reads only Claude Code logs. Requirements v4 §11 leaves git history out of phase 1.

| Data | Source | Needed for |
|---|---|---|
| Commits and the Claude line | Git history | 8, and the split by Claude use |
| Pull requests and merge times | GitHub or GitLab | 8 |
| Deployments | CI/CD pipeline | 7, 8, 9 |
| Incidents, rollbacks and hotfixes | Incident tool or issue tracker | 9, 10 |

### Rules for DORA

- **Team level only:** never shown per person, and never used for ranking or performance review.
- **Groups of 5 or more people**, the same rule as the org view.
- **Compared over time** within the same team, not between teams with different release processes.
- **Release:** phase 2 (R3), alongside the org view and git history.

---

## Left out of the first 10, and why

These stay in the full report or come later. They are not dropped.

| Metric | Why it waits |
|---|---|
| Overlong sessions, Subagent use, Model fit | Mainly about cost. They matter less than the 6 habits for using Claude better |
| Safety: risky allow rules, secret files, skip-permissions | Always shown as an alert at the top of the report when above 0, so they don't need a place in the 10 |
| Rework rate (the fifth DORA metric, added in 2024) | New, with no agreed levels yet. Add it once the 4 core metrics work |
| Task completion rate, Cost per finished task | Results rather than habits, and no counting rule yet |

---

## Open questions

1. **Is 6 + 4 the right split,** or should the 10 be all Claude usage metrics, with DORA shown separately?
2. **Who sees what?** The 6 usage metrics in each person's report and DORA only on the team view, or both on the team view?
3. **Which tools does the team use:** GitHub or GitLab, which CI/CD pipeline, and which incident tracker?
4. **What counts as a deployment:** a production deploy job, a release tag, or a merge to the main branch?
5. **Pilot team:** which team's repositories and pipeline should prove the DORA numbers first?
6. **Timing:** is phase 2 fine for DORA, or is a one-off report needed sooner for the pilot team?
