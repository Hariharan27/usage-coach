# DORA 4 of 4: Time to restore service, v2 requirement

22 Dec 2026. Status: **built 22 Dec 2026**, committed in 7423b81. Tests: `TimeToRestore`, `RestoreSides` and the restore cases in
`ChangeFailures` and `Failures` in `tests/usage-coach/test_delivery.py`; `TimeToRestore` in
`tests/usage-coach/test_deploy_history.py`; the split and the dropped answer in `tests/usage-coach/test_dora.py`.
Ascend checked at Level 3 (90 days up to 22 Dec): the default rule found nothing, so "no restore time to show"; with
`keywords: fix:`, 8 restores, middle 24 hours (0.01 to 167 hours), none still open, two checked by hand against
`git log` (2 Nov 11:12 → 5 Nov 11:13 = 72.0 h; 19 Nov 12:16 → 26 Nov 11:24 = 167.1 h). Rollbacks, deploy-then-broke and
incidents need a Jenkins token or GitHub incidents to verify on real data.

**Depends on D1, D2 and D3 v2.** D4 finds no releases or failures of its own. It uses:

| D4 needs | Taken from |
|---|---|
| Releases, when each deployed, evidence level, environment, new-code rule | D1 v2 ([dora-deployment-frequency-v2.md](dora-deployment-frequency-v2.md)) |
| The release that first shipped each commit (so: when a fix or revert reached the environment) | D2 v2 ([dora-lead-time-v2.md](dora-lead-time-v2.md)) |
| Which releases failed, and the signal that found each failure | D3 v2 ([dora-change-failure-rate-v2.md](dora-change-failure-rate-v2.md)) |
| Rollback and next-good-deploy times | D1's run history at Level 1 (Jenkins, GitHub Actions) |
| Incident closed time | GitHub issues, already read for D3's incident signal |
| Which commits Claude helped with | The delivery split's attribution (`Attribution.assisted`), as D2 uses it |

D4 reads nothing new: no new network calls, no change to the consent notice.

This replaces the "Restore time (for D4)" column in the D3 v2 signal table: the restore end is now decided here.

## Why it changes

v1 measures from the failed release to its fix, and the person chooses in setup whether the fix ends when it was
committed (`restore: fix`) or when the next release shipped (`restore: nextRelease`). That has five problems:

1. **It inherits v1's blame rule.** The failed release is the one before the fix, not the one that shipped the broken
   change, so the clock can start at the wrong release. D3 v2 fixes the blame; D4 must start from D3 v2's failures.
2. **A committed fix restores nothing.** Service is back when the fix reaches the environment. `restore: fix` measures
   coding time, not restore time. D2 v2 already knows which release first shipped each commit, so the real time is known.
3. **Failures still broken are dropped.** A release that broke 5 days ago and is still not fixed has no restore time, so
   it is left out, and the median looks better than it is. The worst cases disappear first.
4. **One failure gets a band.** With `minimum=1`, one lucky 20-minute revert reads Advanced.
5. **The Claude split asks the wrong question.** v1 puts a restore on the side of the release that failed. For restore
   time the useful question is whether fixes made with Claude brought service back faster.

Quick check on Ascend: D3 v2 finds 0 failures there (no reverts, no rule matches), so D4 reads "nothing to restore".
That is right, but Ascend can't check D4's numbers; the real check needs a project with reverts or a readable Jenkins
history.

## The rule in one line

Time to restore service is the middle time, over the last 90 days, from **a failed release being deployed** to **the
deploy (or incident close) that brought service back**, for the failures D3 found in the chosen environment.

## Where the clock stops

The start is always the failed release's deploy time (DORA's "failed deployment recovery time" starts at the failed
deployment). The end depends on the signal D3 used:

| D3 signal | Levels | Restored at |
|---|---|---|
| Deployed, then broke (Jenkins UNSTABLE, post-deploy steps only) | 1 | The next good deploy, a re-run of the same commit included |
| Rollback (deploy of an ancestor of the last deployed commit) | 1 | The rollback deploy |
| Revert linked to a commit ("This reverts commit <sha>") | 1, 2, 3 | The release that first shipped the revert (D2's mapping) |
| The person's fix rule (hotfix word, hotfix branch, keywords) | 1, 2, 3 | The release that first shipped the fix commit (D2's mapping) |
| Incident issue (`incidentLabel`) | 1, 2, 3 | When the issue closed (the team's own call that service is back) |

Rules:

- **One restore per failure.** If several signals find the same failed release, D3 already counts it once; the
  earliest end among its signals is used.
- **Never below 0.** An end before the start (clock skew, incident closed oddly) counts as 0.
- **A fix not shipped yet** means the failure is not restored yet (below), even if the commit exists.
- **The setup question goes.** The `restore` answer is no longer asked. An old saved `restore` answer is ignored, and
  the report says once: "Restore time now ends when the fix reached <environment>; your earlier answer is no longer used."

## Failures not restored yet

A failure with no end inside the window is not in the median. The report shows it on its own line:
"1 failure is still not restored after 5 days (release of 14 Dec)." When the longest open one is already longer than the
median, it adds: "That is longer than your typical restore, so the middle time looks better than it is."

## Spec

| Field | Decision |
|---|---|
| Source | D1 v2 releases, D2 v2 commit → release mapping, D3 v2 failures and signals, D1 run history, incident issues (all already read) |
| Method | E for rollbacks, deploy-then-broke, linked reverts and incidents; H for the unlinked fix rule (because D3's blame is H there) |
| Unit | One failed release from D3 v2 that has been restored |
| Value | Median hours from the failed deploy to the restore (table above) |
| Bands | Kept: Advanced under 1 hour, Practicing 1–24 hours, Basic over 24 hours (`strict=True`) |
| Minimum data | Times shown from 1 restored failure; the median and band need **3** (`minimum=3`). Under 3: "Restored in 2 h and 30 h. Not enough failures yet for a typical time (needs 3)." |
| Still broken | Counted and shown separately with how long open; not in the median |
| With/without Claude | By **the fix's** side: with Claude if the revert or fix commit that shipped the restore was Claude-assisted, without if not. Rollbacks, deploy-then-broke re-runs and incidents with no fix commit are left out of the split with a count. Each side needs `SPLIT_MINIMUM` (3) restores |
| Evidence shown | D1's level and source, the environment label, how many restores came from each signal, and the open-failures line |
| Consent notice | Unchanged |
| Version | Raise `DORA_VERSION` to 5 (restore now ends at the deploy, not the commit) |

## Wording in the report

- Value: "After a failed release, service was typically back in H hours (the middle of N restores in the last 90 days). <evidence label>."
- How found: "Restored by: 1 rollback, 2 reverts shipped, 1 incident closed."
- Under 3: "Restored in 2 h and 30 h. Not enough failures yet for a typical time (needs 3)."
- No failures: "No release failed in the last 90 days, so there was nothing to restore." When D3 says its rule found
  nothing, D4 says the same and shows no band.
- Open: as in "Failures not restored yet".
- Split: "Your fixes made with Claude brought service back in 3 hours, without Claude in 11 hours."
  Left out: "2 restores had no fix commit (rollbacks or incidents), so they're not in this comparison."

## Changes to the code

- `delivery.py` (as built):
  - `change_failures` (D3) records, for each failure, the end each signal gives: the rollback deploy, the next good
    deploy, the release that first shipped the revert or fix (the same first-shipped mapping D2 uses), or the incident
    close. The `restore` argument is gone. `Failure` gains `restored_by`, `fixed_in` and `fixers`.
  - `Release` gains `fix_commits` (the rule's fix commits it first shipped); `reverts` keep the revert commit itself.
  - `restore_side` puts each restore on the side of the fix that made it; `NO_FIX` for rollbacks, re-deploys, incidents.
  - `measure_project`: `restoredBy`, `openHours`, `openSince`; the old `restore` answer is dropped with a note.
  - `time_to_restore`: the wording, the under-3 case, the open line and the "looks better" warning.
- `cli.py`: after a report, saved setups lose the retired `restore` answer, so the note is shown once.
- `dora_config.py`: remove `restore` from the questions and `RESTORES`; keep reading old files and drop the key with the note.
- `goals.py`: `timeToRestore` description and `minimum=3`; `DORA_VERSION` 5.
- `dora.py`: restore readings, the "you" comparison line by fix side.
- `report.py`, `assets/dora.html`: open-failures line, under-3 wording, signal counts.
- `skills/dora/SKILL.md`: remove question 4 (restore).

## Tests

- Unit: each signal ends at the right time (rollback deploy; next good deploy; the release that shipped the revert;
  the release that shipped the fix; incident close); a fix committed but not shipped leaves the failure open; open
  failures are out of the median and counted with their age; the "longer than typical" note; two signals on one
  failure use the earliest end; never below 0; under 3 restores shows times with no median or band; no failures and
  "rule found nothing" cases; an old `restore` answer is ignored with the note; split by the fix's side; rollbacks and
  incidents left out of the split with a count; each side needs 3.
- Regression: v1 restore tests updated to end at the shipping release.
- Real check: Ascend reads "nothing to restore" (0 failures from D3). A project with linked reverts, checked by hand
  against `git log` and the release list. Level 1 needs a Jenkins token to verify.

## Decisions (all agreed 22 Dec)

1. Drop the `restore` setup question; the end comes from the evidence, incidents end when the issue closes.
2. Failures not restored yet are shown separately with how long they have been open, not in the median.
3. Times show from 1 restore; the median and band need 3.
4. The with/without Claude split goes by who made the fix, not who caused the failure.

## Who this helps

- **New user, solo dev:** failures are rare, so "not enough failures yet" replaces a band earned by one lucky revert.
- **Everyday coder on a team:** reverts end at the deploy that shipped them, exact, with one setup question fewer.
- **Team with Jenkins or GitHub Actions:** rollbacks and deploy-then-broke give exact restore times from the run history.
- **Team using incidents:** unchanged end (issue closed), but the start is now the release that really broke.
- **Anyone with a long outage:** it can no longer hide by being left out of the median.
- **Org comparing with/without Claude:** shows whether fixes made with Claude bring service back faster.
