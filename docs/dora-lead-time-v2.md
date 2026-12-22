# DORA 2 of 4: Lead time for changes, v2 requirement

22 Dec 2026. Status: **built 22 Dec 2026**, committed in 7eed4e3. Tests: `LeadTime` and `SquashMerges` in `tests/usage-coach/test_deploy_history.py`. Project A checked at Level 3: 93 commits in 30 releases, median 71 hours (middle half 24 to 275), with the manual-deploy note.

**Depends on D1 v2** ([dora-deployment-frequency-v2.md](dora-deployment-frequency-v2.md)). D2 uses D1's releases,
evidence levels, environment and new-code rule as they are. Build D2 only after D1 v2 is built, tested and committed.

## Why it changes

v1 measures from when the oldest commit in a release was written to when that release happened, and takes the median
over releases. That has four problems:

1. **It stops at the production branch, not at the deploy.** Under v1 a release is usually a commit landing on main, so
   the wait between "merged" and "deployed" is never measured. On Project A, deploys to DEV are run by hand through
   Jenkins, so this wait is likely the largest part of the real lead time, and it is invisible.
2. **One number per release, from its oldest commit.** A release that ships ten commits counts once, timed from the
   oldest of them, so the value leans toward the slowest work. DORA measures each change: the time from a commit to
   that commit running in production.
3. **It inherits v1's release overcount.** Every commit on main is its own release, so the same work is measured many
   times over.
4. **The with/without Claude split is per release.** A release with one Claude commit and nine others counts as wholly
   "with Claude".

Quick check on Project A (main, 90 days up to 26 Nov 2026, a scratch script, not the tool; its window found 125 releases
where D1's review found 92, so treat these as rough):

| Way of counting | Units | Median |
|---|---|---|
| v1 rule: each commit on main is a release, timed from its oldest commit | 123 releases | 71 hours |
| Merge events (D1 v2 Level 3) | 46 events | 48 hours |
| Each commit, from written to landed on main | 133 commits | 67 hours (middle half 17 to 212) |

All three end at main. None includes the time waiting for the deploy.

## The rule in one line

Lead time is the time from **when a commit was written** to **when the release that first shipped it** reached the
chosen environment. The value is the median over every commit shipped in the last 90 days, from the same evidence D1
used, and the report always says which evidence that was.

## How it is counted

- **Releases come from D1.** The same evidence level, the same environment, and the same new-code rule. A same-commit
  re-deploy ships no commits, so it adds nothing to D2. Failed and aborted runs ship nothing.
- **Each release carries the commits since the previous release**, all commits in `previousDeployedSha..thisSha`
  (D1's rule). The release just before the 90-day window marks where the first release in the window begins.
- **One reading per commit.** `lead = release time − commit author time`, never below 0. A commit is counted once,
  by the first release that shipped it.
- **The start is the author time.** A rebase or cherry-pick changes a commit's commit time but keeps its author time,
  so the author time is the closest record of when the work was written. A squash-merged commit starts at its PR's
  first commit when GitHub can be read (decision 2 below).
- **Value:** the median of all commit readings in the window, in hours.

### By evidence level

| D1 level | Release time (the end) | Notes |
|---|---|---|
| 1: CI/CD run history | The deploy run's completion time | The real end point. Includes the wait for the deploy |
| 2: pipeline trigger + git | The merge or push event's commit time | The deploy follows the push or merge by the trigger, so this is close |
| 3: git + answers | The merge or push event, or the tag | An estimate. When D1 knows the pipeline is manual, the report adds "Deploys are started by hand, so real lead time is probably longer than this." |

### Two parts of the wait (Level 1 only)

At Level 1 the report splits the median into two parts, so the person can see where the time goes:

- **Writing to merged:** commit author time → the time it landed on the production branch (the committer time of the
  first-parent commit that brought it in: the merge commit, or the rebased or squashed commit itself).
- **Merged to deployed:** landed on the production branch → the deploy that shipped it.

Each part is its own median over the same commits, so the two parts need not add up to the total. The report says so
in one line. At Levels 2 and 3 the deploy is taken to be the merge or push, so there is no second part and the split is
not shown.

### Commits left out

- **Written and released at once.** At Levels 2 and 3, a commit written and committed straight on the production
  branch within a minute (`SAME_TIME_SECONDS`, as in v1) has its release time equal to its commit time, so it shows
  nothing about when the work began. It is left out, as in v1. At Level 1 it is kept, because a real deploy follows.
- **A release with no commit recorded** (D1: a Jenkins build with no SHA) ships no known commits and adds nothing.
- **The first release ever** has no previous release, so its commits can't be told apart from all earlier history.
  It adds nothing, as in v1.

## Spec

| Field | Decision |
|---|---|
| Source | D1 v2's releases and their commit ranges, plus local git for each commit's author time, and GitHub PR commits for squash merges when `gh` can be read |
| Method | E (exact) at Level 1, H (rule in code) at Levels 2 and 3, following D1 |
| Unit | One commit shipped by a release of new code to the chosen environment |
| Value | Median of (release time − commit author time) over the commits, in hours |
| Bands | Kept as they are: Advanced under 24 hours, Practicing 24 to 168 hours, Basic over 168 hours. To revisit later, as with D1 |
| Minimum data | 3 commits, as in v1 (`minimum=3`). Under 3, "Not enough data" |
| Evidence shown | D1's level and source label, the environment label, commits counted, releases they came in, and at Level 1 the two-part split |
| With/without Claude | Per commit: a commit of yours counts "with Claude" when `Attribution.assisted` marks it, otherwise "without Claude". Others' commits count only in the team number |
| Consent notice | Unchanged. D2 reads nothing D1 doesn't already read |

## Wording in the report

- Total: "Your changes typically reached <environment> **N hours** after they were written (the middle of C commits in R
  releases, last 90 days). <evidence label>."
- Split (Level 1): "Writing to merged: **A hours**. Merged to deployed: **B hours**. These are separate middles, so they
  need not add up to the total."
- With/without Claude: "Your commits with Claude reached <environment> in X, without Claude in Y: <better with Claude /
  better without Claude / the same>."
- No readings: "No commit in the last 90 days shows when its work began: each was written and committed straight on the
  branch at once." (as in v1)

## Changes to the code

- `delivery.py`:
  - `Release` carries the commits it shipped as `(authored, landed, mine, assisted)` instead of the single `started`.
    `landed` is the committer time of the first-parent commit on the production branch that brought the commit in.
  - `ranged_releases`, `branch_releases` and D1's new Level 1 and Level 2 paths fill these in from
    `previousDeployedSha..thisSha`, counting each commit only in the first release that shipped it.
  - `_group` returns `leadHours` per commit, plus `toMergeHours` and `toDeployHours` at Level 1.
    The with/without Claude groups pick commits, not releases.
  - `project_metrics` builds the new lead wording and the manual-deploy note.
- `github.py`: the merged PR of a commit, and the earliest author time of that PR's commits, read-only, with the
  same failure handling as D1 (on 401/403/404 or a timeout, fall back to the author time with the note).
- `goals.py`: the `leadTime` description text says "each commit" and "reached the chosen environment".
- `dora.py`: `_compare` wording per commit; the readings show commits counted and the split.
- `report.py`, `assets/dora.html`: show the split at Level 1 and the evidence label.
- `skills/dora/SKILL.md`: no new questions; the D2 description follows the rule above.

## Tests

- Unit: a release shipping several commits gives one reading per commit; a commit is not counted again by a later
  release; a same-commit re-deploy adds nothing; a Level 1 release with no SHA adds nothing; the first release ever
  adds nothing; a rebased commit keeps its author time; a squash merge, a merge commit and a direct commit on the
  branch each get the right `landed`; the one-minute rule drops a commit at Levels 2 and 3 but keeps it at Level 1;
  negative times are clamped to 0; a squash merge with GitHub readable starts at its PR's first commit, and without
  GitHub falls back to its own author time with the note; a very old commit is kept; the split appears only at Level 1; with/without Claude is per commit in a release
  mixing both; under 3 commits shows "Not enough data".
- Regression: v1 lead time tests updated to the per-commit rule.
- Real check: Project A. Without a Jenkins token, expect Level 3 with merge events and the manual-deploy note, near the
  scratch check above. With a token, expect Level 1 with a merged-to-deployed part above zero. Check a few commits
  against the Jenkins UI by hand.

## Decided on 22 Dec

1. **Per commit, as DORA defines it.** Each commit shipped is one reading, so a 30-commit PR weighs 30 times a
   one-commit PR. The with/without Claude split uses the same per-commit rule.
2. **Squash merges use the PR's first commit when GitHub can be read.** A squashed commit's author time may be when
   it was squashed, not when the work began. When the project is on GitHub and `gh` can be read, the start of a
   squashed commit is the author time of the first commit in its PR, read with the person's own `gh` sign-in from
   `repos/{owner}/{repo}/commits/{sha}/pulls` (the merged PR into the production branch) and then
   `repos/{owner}/{repo}/pulls/{number}/commits` (the earliest author time). One reading is still one commit: the
   squashed commit. When `gh` can't be read, or the commit has no PR, the squashed commit's author time is used, and
   the report notes "Squash-merged changes may read shorter than they were, since GitHub couldn't be read."
   A commit is treated as squashed when it is a single-parent commit on the production branch whose merged PR had
   more than one commit, and it is the only commit from that PR on the branch. A rebase-merged PR lands each of its
   commits with its own author time, so it needs no lookup. Lookups are made only for single-parent commits shipped
   by releases in the window, once per commit, and stop with the fallback note if GitHub limits the calls.
4. **The squash lookup only runs for projects that already use GitHub** (decided 22 Dec, resolving a clash between
   decision 2 and the unchanged consent notice). The PR lookup is made only when the project's answers already read
   GitHub (GitHub releases, deployments, Actions or an incident label) and `gh` can read it. Every other project,
   Jenkins and merge projects included, uses each commit's own author time and makes no GitHub call, so the consent
   notice stays true as it is. The fallback note is shown when a commit that could be a squash merge was counted
   without its PR start.
3. **No cap on old commits.** Commits written long before they shipped, such as from a long-lived branch or a
   cherry-pick of old work, are kept. The median limits their pull.
