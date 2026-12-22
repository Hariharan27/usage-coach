# DORA 3 of 4: Change failure rate, v2 requirement

22 Dec 2026. Status: **built 22 Dec 2026**, committed in 1b95e4c. Tests: `ChangeFailures` and `FailureSides` in `tests/usage-coach/test_delivery.py`, `ChangeFailure` in `tests/usage-coach/test_deploy_history.py`. Project A checked at Level 3 (90 days up to 22 Dec): 30 releases, the default rule matched nothing, so "No failure found by your rule" with the fix: hint (20 commits); with `keywords: fix:`, 8 of 30 (27%).

**Depends on D1 v2** ([dora-deployment-frequency-v2.md](dora-deployment-frequency-v2.md)). D3 uses D1's releases,
evidence levels, environment and new-code rule as they are, and the commits each release carries (as D2 does,
[dora-lead-time-v2.md](dora-lead-time-v2.md)). Build D3 only after D1 v2 is built, tested and committed.

## Why it changes

v1 calls a release failed when a later release within 7 days ships a fix (by default a commit whose subject starts with
"revert" or says "hotfix"), and blames the most recent earlier release that shipped no fix. That has five problems:

1. **It guesses which release failed.** The fix is pinned on the release just before it, not on the release that
   shipped the broken change. A revert names the exact commit it undoes ("This reverts commit <sha>"), and v1 ignores it.
2. **A release that ships a fix can never fail.** Under D1 v2 one release carries many commits. If it carries one fix
   among ten new changes, v1 skips it as a "fix release", so its own new changes are never judged.
3. **A fix made before the deploy still counts.** If a bad commit and its revert ship in the same release, nothing
   broken ever reached the environment, yet the release before is marked failed.
4. **0% reads as Elite even when the rule found nothing to look at.** Teams that don't write "revert" or "hotfix" get
   0% and the best band, with no hint that the rule may not fit them.
5. **It ignores what the deploy tool already knows.** At Level 1 the run history shows a deploy that broke after it
   went out (D1 decision on Jenkins UNSTABLE builds) and a rollback (a deploy of an older commit). v1 only adds the
   first, and only for Jenkins.

Quick check on Project A (main, 90 days up to 26 Nov 2026, shell commands, not the tool):

| What | Count |
|---|---|
| Releases (D1 v2, Level 3) | 30 |
| Commits on main whose subject starts with "revert" or says "hotfix" (v1 default rule) | 0, so v1 reads **0%, Elite** |
| Commits with "This reverts commit" in all history | 0 |
| Commits starting "fix:" (conventional commits) | 21 of 133 |
| Merged PRs with "fix" in the title | 15 of 48 |
| Issues labelled `bug` opened in the window | 2 |

So on Project A v1 says nothing broke, while about a third of the PRs are fixes. Most of those look like fixes to work
still being built for DEV, not to something broken in a release, so counting every "fix:" would overstate it too.
The honest answer is "your rule found no failures", with a pointer to a rule that fits.

## The rule in one line

Change failure rate is the share of **releases (from D1) that caused a failure needing a fix, a rollback or an
incident** in the chosen environment, over the last 90 days. A release is blamed when the change it shipped is what
was fixed, and the report always says how failures were found.

## How a failure is found

Signals, strongest first. A release counts as failed once, whichever signal finds it.

| Signal | Levels | Which release failed | Restore time (for D4) |
|---|---|---|---|
| **Deployed, then broke** (Jenkins UNSTABLE where only post-deploy steps failed; decided in D1) | 1 | That release | The next good deploy |
| **Rollback**: a successful deploy whose commit is an ancestor of the commit deployed before it | 1 | The release it rolled back | The rollback deploy |
| **Revert linked to a commit**: "This reverts commit <sha>" | 1, 2, 3 | The release that first shipped <sha> | When the revert shipped or was committed, by the restore answer |
| **Incident issue** (answer `incidentLabel`) | 1, 2, 3 | The last release before the issue opened | The issue closed, or the next release |
| **The person's fix rule** with no link (hotfix word, hotfix branch, keywords) | 1, 2, 3 | The last release before the fix that shipped at least one non-fix commit | As in v1 |

Rules for every signal:

- **Within 7 days.** A signal counts only if it came within 7 days of the release it blames (`FAILURE_WINDOW_DAYS`, as
  in v1), linked reverts included (decision 2).
- **Fixed before it shipped is not a failure.** When a fix (or revert) ships in the same release as the change it
  fixes, nothing broken reached the environment, and no release is blamed.
- **A release that carries a fix can still fail.** Being a fix release no longer protects it: its other commits are
  judged like any others.
- **Failed and aborted runs are not failures.** They never deployed, so they are neither releases (D1) nor failures.
  This follows DORA: change failure rate counts deployments that caused a problem, not broken builds.
- **The release before the window** can be blamed only if it is a release in the window; a fix in the window for a
  release before it is left out (it belongs to the earlier period).

### When the rule finds nothing

If no failure is found **and** the person's fix rule matched no commit at all in 90 days, the value is still 0%, but
the band is not shown and the report says: "Your rule (<rule>) found no failures. Nothing in the last 90 days matched
it, so it may not fit how this project marks fixes." When many commits start with "fix:" or "fix(", it adds:
"<N> commits start with fix:. If some of them fixed a problem in a release, add `keywords: fix:` in setup."

## Spec

| Field | Decision |
|---|---|
| Source | D1 v2's releases and their commit ranges; local git for commit subjects and revert links; Jenkins or GitHub run history at Level 1; GitHub issues for `incidentLabel` (all already read for D1 or v1) |
| Method | E (exact) for deploy-then-broke, rollbacks and linked reverts; H (rule in code) for unlinked fix rules and incidents |
| Unit | One release of new code to the chosen environment (D1) |
| Value | Failed releases ÷ releases, as a percent |
| Bands | Kept: Advanced 15% or less, Basic over 30%. Not shown when the rule found nothing (above) |
| Minimum data | 5 releases (`minimum=5`). Under 5: the counts, no percent and no band, "Not enough releases yet for a rate (needs 5)" |
| Evidence shown | D1's level and source, the environment label, and how many failures came from each signal |
| With/without Claude | Per release; the broken commit's side when a revert or rollback names it; mixed releases with no link left out of the split, with a count (decision 4) |
| Consent notice | One addition (built 22 Dec): the message of each commit whose subject starts with "revert" is read for the commit it names (one `git show` per revert, at most 200), and only that name is kept |

## Wording in the report

- Value: "F of R releases (P%) caused a failure in the last 90 days. <evidence label>."
- How found: "Found by: 1 rollback, 2 reverts, 1 deploy that broke after it went out."
- Under 5 releases: "F of R releases caused a failure. Not enough releases yet for a rate (needs 5)."
- Nothing found, rule fits: "No release caused a failure your rule could see in the last 90 days."
- Nothing found, rule matched nothing: as in "When the rule finds nothing".

## Changes to the code

- `delivery.py`:
  - `Release` carries its commits (shared with D2) and the commit it deployed, so rollbacks and revert links can be
    traced.
  - New `reverted_sha(message)`; `failed_releases` rewritten around the signals above; the "fix release" skip removed.
  - Rollback detection in `jenkins_releases` and the GitHub Actions and deployments paths: a deploy of an ancestor of
    the last deployed commit marks the release it rolled back. (D1's new-code rule already keeps it from counting as a
    release.)
  - `project_metrics`: new wording, signal counts, and the "rule found nothing" note.
- `goals.py`: `changeFailure` description; raise `DORA_VERSION` to 3.
- `dora.py`: `_compare` wording; readings show the signal counts.
- `report.py`, `assets/dora.html`: no change needed (built 22 Dec): the signal counts are in the metric's "why" line, and the no-band case uses the metric's `unseen` label, "No failure found by your rule".
- `skills/dora/SKILL.md`: setup offers `keywords: fix:` when the project uses conventional commits; no new question.

## Tests

- Unit: a revert links to the release that shipped its commit, not the one before; a revert in the same release as its
  commit blames nothing; a release that ships a fix and new work can fail; a rollback deploy blames the release it
  rolled back and is not itself a release; Jenkins deploy-then-broke counts once even if a revert also points at it;
  failed and aborted runs are not failures; signals older than 7 days are left out; a fix for a release before the window
  is left out; the "rule found nothing" note and missing band; under 5 releases shows counts with no rate or band; the fix: hint; incidents unchanged; a linked revert puts the failure on its commit's side; a mixed release with no link is left out of the split and counted in the note.
- Regression: v1 failure tests updated to the new blame rule.
- Real check: Project A at Level 3 should read 0 failures with the "rule found nothing" note and the fix: hint (21).
  With `keywords: fix:` it should read a number that can be checked by hand against the PR list.

## Decisions (all agreed 22 Dec)

1. **Decided 22 Dec: plain "fix:" commits are not failures.** They are never counted by default, since a "fix:" commit
   often fixes work not yet released. When the rule finds nothing, the report says so (no band, the "rule found
   nothing" note) and, when many commits start with fix:, gives the hint to add `keywords: fix:`. Counting them is
   the person's own choice.
2. **Decided 22 Dec: linked reverts use the same 7 days** as every other signal. One limit is simple to explain,
   and a revert of old work (a change of plan, not a failure) isn't counted. DORA sets no fixed window; 7 days is ours.
3. **Decided 22 Dec: minimum 5 releases.** Below 5 the report shows the counts with no percent and no band:
   "F of R releases caused a failure. Not enough releases yet for a rate (needs 5)."
4. **Decided 22 Dec: with/without Claude.** When a revert or rollback names the broken commit, the failure goes to
   that commit's side. Otherwise a release is "with Claude" only if all your commits in it had Claude's help, and
   "without Claude" only if none did. Mixed releases with no link are left out of the split (still in the overall
   rate), and the report says how many: "N of your releases mixed commits with and without Claude, so they are not in
   the change failure comparison." A revert naming a teammate's commit leaves that release out of your split too. Each
   side needs 5 releases, the metric's own minimum (built 22 Dec: the 3 of `SPLIT_MINIMUM` would show a rate under
   the team's own minimum).

## Who this helps

- **New user, solo dev deploying from main:** reverts and hotfix words are rare, so the "rule found nothing" note
  stops a false Elite and points to a rule that fits.
- **Everyday coder on a team using conventional commits:** the fix: hint turns an empty metric into a real one.
- **Team with Jenkins or GitHub Actions:** rollbacks and deploy-then-broke are read from the tool, exact, no setup.
- **Team using incidents:** incidents work as before, and a revert that names its commit now counts too.
- **Org comparing with/without Claude:** a linked revert blames the exact commit, so Claude-written changes that had to
  be undone show on the right side.
