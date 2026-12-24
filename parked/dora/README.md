# Delivery (DORA): parked

The `/usage-coach:dora` command is hidden since 24 December 2026, while the work focuses on the 8 main parameters. This folder is outside the plugin, so the command is not installed. The code that measures it stays in `plugins/usage-coach/scripts`, and its tests still run.

## Bring it back

1. From the repository root, run `git mv parked/dora plugins/usage-coach/skills/dora`.
2. Move the sections below back into the two READMEs, and delete this file.
3. Update `test_only_the_coach_command_is_offered` in `tests/usage-coach/test_flow.py`.
4. Run the tests, and release a new version.

The metric definitions are in the [DORA parameters PDF](../../docs/claude-usage-coach-parameters-dora.pdf).

## Levels

| Metric | What it measures | Basic | Practicing | Advanced (target) |
| --- | --- | --- | --- | --- |
| Deployment frequency | Releases of new code a week | Under 1 | 1 to 7 | Over 7 |
| Lead time for changes | Median time from writing a commit to its release | Over 7 days | 1 to 7 days | Under 24 hours |
| Change failure rate | Releases that caused a failure | Over 30% | Over 15% to 30% | 15% or less |
| Time to restore service | Median time from a failed release until service is back | Over 24 hours | 1 to 24 hours | Under 1 hour |

## How it works

```text
/usage-coach:dora
/usage-coach:dora project <name>[, <name>]
/usage-coach:dora setup <name>
```

The four DORA metrics for each git project you worked in with Claude Code, over the last 90 days. The first time, Claude asks for each project, one question at a time:

1. **How does the project reach its users?** A Jenkins job, a GitHub Actions workflow or GitHub deployments (each to the environment you name, production suggested), every merge to main, a version tag (such as `v*`), a push to a deploy branch, a GitHub release, or "not deployed" (the project is skipped). A deploy tool is offered first when the project has one, since its deploy history is the best evidence.
2. **Which branch is production?**
3. **How do you spot a failed release?** A revert or hotfix commit within 7 days, a merge of a hotfix branch, your own keywords, or a GitHub issue with an incident label. Whatever the answer, a revert blames the release that shipped the commit it names, and a deploy tool's rollbacks and deploys that broke after they went out count too. Commits starting with `fix:` count only if you add them as a keyword. Change failure rate needs 5 releases, and shows no level when your rule matched nothing at all.

When service was restored isn't asked: it is read from the evidence. **Time to restore** runs from the failed release's deploy to the deploy that brought service back (the rollback, the next good deploy, or the release that shipped the revert or fix), or to the incident issue closing. A fix committed but not yet shipped restores nothing. Failures still broken aren't in the middle time; the report lists them with how long they have been open. It needs 3 restores for a middle time and a level, and your own column with and without Claude goes by who made the fix.

Releases are counted from the best evidence that can be read, and the report names it:

- **Level 1, deploy history:** successful runs of the Jenkins job or the GitHub Actions workflow, or successful GitHub deployments. Each deploy ships every commit since the one before it.
- **Level 2, pipeline trigger and git:** when the deploy history can't be read but the workflow file or Jenkinsfile shows that every push or PR merge deploys, those events in git stand for the deploys.
- **Level 3, git and your answers:** otherwise, with a note when the pipeline is started by hand or on a schedule.

**Lead time** is read for each commit: from when it was written (its author time, which a rebase keeps) to when the release that first shipped it reached the chosen environment, as a median. Merge commits carry no work and are left out. With a deploy history it is also told in two parts, written to merged and merged to deployed. A squash merge starts at its PR's first commit only when the project's answers already read GitHub; otherwise the report notes that squash-merged changes may read shorter.

Only new code counts: a re-run, re-tag or redeploy of a commit already released isn't a release, and failed or aborted runs never are. Commits that land together (a merge, or a PR merged by rebase or squash, which gives its commits one commit time) count once. A Jenkins build marked UNSTABLE because a step after the deploy failed is a release and a failed deployment; other UNSTABLE builds are left out, and the report says how many.

The answers are saved, so later runs only ask whether the setup is still the same. The report, `dora-YYYY-MM-DD.html`, has one section for each project: its level, and each metric with now → next month → target. Projects are never added together, since their rules differ.

Under each project, **your releases with and without Claude** sit next to the team's numbers. A release is yours when it shipped a commit with your git email, and with Claude when Claude made one of those commits in your chats (matched by time, so rebases still count), the commit has Claude's `Co-Authored-By` line, or it touched a file Claude changed in the day before. These columns show numbers only (the level and targets are the team's), need 3 releases each, and get a line saying which did better. Work that hasn't reached the production branch yet doesn't count, and a squash made by hand more than a day after Claude's last change, with no co-author line, counts as without Claude. A month is only compared with an earlier one measured by the same rules.

| | What |
| --- | --- |
| **Reads** | The folders of your Claude Code chats of the last 90 days, to find the git projects. For each chosen project: commit, branch and tag dates with read-only `git` (`log`, `for-each-ref`, `rev-list`, `rev-parse`, `remote get-url`). Commit subjects are checked for a revert, a hotfix or your keywords, and a revert's message for the commit it names, commit authors are compared with your git email, and Claude's co-author line is looked for; none of these is saved. From your chats: when Claude committed and which files it changed, kept only until the report is made |
| **GitHub** | Only for the GitHub answers: releases, deployments and their status, and the open and close dates of issues with your incident label, read with `gh api` (GET only) under your own sign-in. Issue titles are never asked for. If `gh` is missing, not signed in or fails, the project is measured from git instead, and the report says so |
| **Jenkins** | Only for the Jenkins answer: the job's build list (number, time, result, built commit) and, for UNSTABLE builds, its stage names and results, with GET calls to the address you gave. The sign-in comes from `JENKINS_USER` and `JENKINS_TOKEN` (an API token) in the environment Claude Code runs in, and is never saved, logged or shown. It is only sent over https, or over plain http to localhost or a private-network address, and redirects are never followed. Without them, or when Jenkins fails, the project is measured from git, and the report says why. The Jenkinsfile or workflow file is read from the production branch only for its trigger |
| **Saves** | Your answers (`dora.json`), the monthly numbers (`dora-snapshots/`) and the reports, in the plugin's data folder, readable only by you |
| **Changes** | Nothing. It never fetches, pushes or writes to a repository |

Fetch a repository first if you want releases made on another computer to count: the check reads only what is in your copy.
