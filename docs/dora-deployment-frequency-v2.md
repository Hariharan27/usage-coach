# DORA 1 of 4: Deployment frequency, v2 requirement

22 Dec 2026. Status: **built 22 Dec 2026**, committed in 5a62d02. Tests: `tests/usage-coach/test_deploy_history.py`. Project A checked at Level 3: 30 releases, 2.33 a week, instead of 92 (7.16).

## Why it changes

v1 counts every commit on the production branch as a release when the person answers "every merge" or when GitHub
can't be read. On one private repo (Project A, 90 days up to 26 Nov 2026) that gave **92 releases, 7.16 a week,
Advanced**, while GitHub shows **30 merged PRs**, and real deploys are run by hand through Jenkins to DEV, so they are
fewer still. v1 also counts a re-tag or redeploy of the same commit as a new release.

## The rule in one line

A release is a **successful deploy of new code to the chosen environment**. The number is releases a week over the
last 90 days, taken from the best evidence the tool can read, and the report always says which evidence it used.

## Evidence levels

The tool checks access first, then uses the highest level it can read, for each project on its own.

| Level | Source | One release is | Label in the report |
|---|---|---|---|
| 1 | CI/CD run history: GitHub Actions or Jenkins | One successful deploy run whose commit differs from the last successful deploy | "From <tool> deploy history" |
| 2 | The pipeline's trigger, read from its config, plus local git | One trigger event in git: a merge, or a push | "From the pipeline trigger (<on push / on PR merge>) and git" |
| 3 | Local git plus the person's setup answers | One event by their answer, counted as below | "Estimated from git and your answers" |

Rules that hold at every level:

- **A release carries every commit since the previous release.** That's all commits in `previousDeployedSha..thisSha`.
  One release can ship many commits.
- **Only new code counts.** A successful run with the same commit as the last successful deploy is not a release.
  Failed and aborted runs never count. A failed run followed by a successful re-run is one release.
- **One environment only.** The person picks which environment counts, with production suggested. If the project
  only deploys to DEV or QA, that environment is measured and the report says so, for example
  "Measured on DEV deploys, not production". Environments are never added together.
- **Fail softly.** If a level can't be read, the project drops to the next level, and the report gives the reason,
  for example "Jenkins refused the token".

### Level 1: CI/CD run history

**GitHub Actions** (new answer `release: githubActions`)
- Setup asks for the deploy workflow (its file name, such as `deploy.yml`) and the environment.
- Read with the person's own `gh` sign-in from
  `repos/{owner}/{repo}/actions/workflows/{workflow}/runs`, filtered to `status=success` and the 90-day window.
- Per run: `head_sha`, `head_branch`, `event` and completion time (`updated_at`). Release time is the completion time.
- The existing answer `githubDeployment` stays, and gets the same new-code and one-environment rules.

**Jenkins** (new answer `release: jenkins`)
- Setup asks for the Jenkins address (`jenkinsUrl`) and the job path (`jenkinsJob`; a job in a folder is written
  `folder/job`). These are saved with the project's answers. Neither is secret.
- Sign-in comes from the environment variables `JENKINS_USER` and `JENKINS_TOKEN`, a Jenkins API token rather than a
  password. They are read at run time and never saved, logged or shown.
- The tool makes one read-only call:
  `{jenkinsUrl}/job/{job}/api/json?tree=allBuilds[number,timestamp,duration,result,actions[lastBuiltRevision[SHA1,branch[name]],parameters[name,value]]]{0,500}`.
  It never starts, stops or changes a build.
- Per build: the commit comes from `lastBuiltRevision.SHA1`. Release time is `timestamp + duration`. A `SUCCESS`
  build is a release. An `UNSTABLE` build where **only steps after the deploy failed** (Project A's case: web and backend
  deployed, then the Android APK step failed) counts as a release, because the code reached the server, and as a failed
  deployment for change failure rate (D3). Stage results come from the job's `wfapi/describe`. This applies to any
  Jenkins job with this pattern. Other UNSTABLE builds, such as one where a deploy stage itself is unstable, are not decided yet.
- A build with no commit recorded counts as a release, with no commits attached, and the report notes it.

### Level 2: pipeline trigger plus git

Used when the run history can't be read but the pipeline config is in the repo. The config is read locally from
`.github/workflows/*.yml` or the `Jenkinsfile`, without the network.

| Trigger found | Meaning | What is counted in git |
|---|---|---|
| `on: push` to the branch, or Jenkins `triggers { pollSCM / githubPush }` | Every push deploys | Push events on the branch |
| `on: pull_request` with `closed` + merged, or push only after PR merges | Every PR merge deploys | Merge events on the branch |
| `workflow_dispatch` only, or Jenkins parameters with no trigger | Deploys are started by hand | Nothing can be inferred, so go to Level 3 |

A **merge or push event** in git is either a merge commit, or a group of first-parent commits sharing one committer time.
When GitHub merges a PR by rebase or squash, every commit from that PR gets the same committer time. On Project A this
gave 30 events, exactly matching the 30 PRs merged in the same window.

### Level 3: local git plus the person's answers

- `release: merge` or `release: branch`: merge events on the branch, as defined in Level 2, not individual commits.
- `release: tag`: tags matching the pattern, applying the new-code rule.
- The report labels the number as an estimate. When the pipeline is known to be manual, it adds
  "Deploys are started by hand, so real deploys are probably fewer than this."

## Spec

| Field | Decision |
|---|---|
| Source | Level 1: GitHub Actions runs or Jenkins builds. Level 2: workflow or Jenkinsfile trigger plus git. Level 3: git plus answers. |
| Method | E (exact count) at Level 1. H (rule in code) at Levels 2 and 3. |
| Unit | One successful deploy of new code to the chosen environment |
| Value | Releases in 90 days ÷ (90 / 7) = releases a week |
| Bands | Kept as they are: Advanced over 7 a week, Practicing 1 to 7, Basic under 1. To revisit later |
| Minimum data | 1 release for now, the same as v1; under 5 releases keeps the "numbers can move a lot" note. 0 releases is a real answer: 0 a week, Basic. To revisit later |
| Evidence shown | The level and source label, the environment, releases counted, and commits shipped |
| Consent notice | Adds: "If you choose Jenkins, it reads that job's build list from your Jenkins server with the token in JENKINS_TOKEN, which it never saves." |
| With/without Claude | Unchanged: a release is "with Claude" when any commit it shipped was made or edited with Claude |

## Changes to the code

- `dora_config.py`: new release answers `githubActions` and `jenkins`, new keys `workflow`, `jenkinsUrl` and
  `jenkinsJob`, and validation (`jenkinsUrl` must be http(s); `jenkinsJob` is limited to job-name characters and `/`).
- New `jenkins.py`: a read-only client using only the standard library, with a timeout, no retries on 401/403,
  and the token never written to logs or errors.
- `github.py`: Actions runs for one workflow.
- New `pipeline.py`: reads the trigger from the workflow YAML and the Jenkinsfile, and returns push, merge, manual or unknown.
- `delivery.py`: the level choice, the new-code rule in `ranged_releases` (a same-commit re-release is dropped),
  merge-event counting for `merge` and `branch`, and `evidence` plus `evidenceNote` in the readings.
- `dora.py`, `report.py`, `assets/dora.html`: show the evidence label and the environment label.
- `skills/dora/SKILL.md`: the new questions, asked one at a time, and the updated consent notice.

## Tests

- Unit: Jenkins JSON with SUCCESS, FAILURE, ABORTED, UNSTABLE, a missing SHA, a re-run of the same SHA, and a failed
  run then a successful re-run; Actions runs on two environments; 401/403/404 and timeouts drop to the next level
  with a note; the token never appears in output; trigger parsing for push, PR-merge, dispatch-only and Jenkins
  parameters-only; merge events for rebase, squash, merge commit and direct commits.
- Regression: v1 tag and deployment tests updated for the new-code rule.
- Real check: Project A. With no Jenkins token, expect Level 3 with the manual-pipeline note and 30 events rather than 92.
  With a token, expect Level 1 with the Jenkins build count, then compare against the Jenkins UI by hand.

## Decided on 22 Dec

1. **Jenkins UNSTABLE builds, for this case only:** when the deploy stages succeeded and only a later step failed,
   the build counts as a release for D1 and as a failure for D3. This applies to any Jenkins job with this pattern.
   Still open: what happens to other UNSTABLE builds.
2. **Bands** stay as they are. To revisit later.
3. **Minimum data** stays at 1 release for now, keeping the note under 5. To revisit later.
4. **Plain http Jenkins** is allowed only for private-network addresses (10/8, 172.16/12, 192.168/16) and localhost.
   Every other address must use https, or the token isn't sent and the project drops to Level 2 with a note.
