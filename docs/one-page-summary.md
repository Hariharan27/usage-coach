# Claude Usage Coach: one-page summary

*As of Dec 13, 2026. Full detail: [requirements-v4.md](requirements-v4.md).*

## What it is

A Claude Code command, `/usage-coach`. It looks at how a person has used Claude Code, finds the habits that waste time or usage, and shows which Claude feature fixes each one. It works for coding, emails, research and any other work done in Claude Code.

**Who it is for:** each employee, to improve themselves. The company sees nothing unless the employee chooses to share a summary.

## How it works

1. The person types `/usage-coach`. The first time, it explains what it reads and waits for a yes.
2. It runs Claude's built-in `/insights`, which gives the goal, outcome and problems of each session.
3. It reads the Claude Code logs on that computer, which give all the numbers.
4. Claude reviews each chat from start to end, the way an experienced colleague would. Code counts what can be counted.
5. It opens an interactive report in the browser.
6. It offers fixes. Nothing changes without a yes.
7. It sets a target for next month for every metric, then checks it in the next run.

If `/insights` can't run, the report still opens, using the logs alone.

## What the report shows

- **Three numbers for every metric:** where you are now → next month's target → final target
- **Top 3 things to fix**, then every other finding in order of importance
- **For each one:** what happened → what it cost → the best Claude feature → how to use it → related features → docs link
- **Where you are today:** Basic, Practicing or Advanced in 8 areas (prompting, steering, context, checking, planning, project memory, features, model choice). There is no overall score
- **Progress** against last month's targets
- **Filters** by project, kind of work and period. Click a number to see the sessions behind it

## The 26 metrics

The final target is in brackets.

| Group | What it checks | Metrics |
| --- | --- | --- |
| **Prompts and corrections** | Was the request clear? How much back and forth? | Clear first prompts (70% or more), Corrections per task (under 1.5), Long loops (under 10%), Early stops (50% or more), Cost of corrections (under 10%), Turns per task (20% below your first report) |
| **Long chats and wasted usage** | Is Claude re-reading too much? | Pasted bulk (0%), Overlong sessions (under 10%), Cold restarts (0%), Cache breaks (0%), Cache efficiency (90% or more), Unused MCP servers (0%) |
| **Planning and checking** | Was big work planned, and the result tested? | Plan before big changes (50% or more), Checked changes (60% or more) |
| **Repeated work** | Is the person saying the same thing again? | Repeated instructions (0%), Repeated mistakes (0%), Pasted procedures (0%), CLAUDE.md coverage (100%), CLAUDE.md health (0%) |
| **Features and model** | Are the right features and model used? | Power features used (67% or more), Subagent use (over 0%), Model fit (under 10%) |
| **Safety** | Is anything risky? These go to the top | Risky allow rules (0%), Secret files touched (0%), Skip-permissions mode (0%) |
| **Result** | How much could be saved? | Potential savings (under 5%) |

**First version (Dec 14, 2026):** 23 of these work. Thirteen are counted exactly. The other ten come from Claude's review, so they show a level or a number of chats, not an exact score. Turns per task is now Messages per chat and only shows a trend ([why](requirements-v4.md#26-how-judged-metrics-work-decided-dec-14-2026)).

**For counted metrics, next month's target goes halfway to the final target.** Example: clear first prompts are at 52% now and the target is 70% or more, so next month's target is **61% or more**. Small gaps and one-time fixes go straight to the final target. A missed target stays the same for another month.

## All commands

| Command | What it does |
| --- | --- |
| `/usage-coach` | Report for the last 30 days |
| `/usage-coach quarter` | This quarter against last quarter |
| `/usage-coach project <name>` | Report for one project |
| `/usage-coach exclude <project>` | Leave a project out of future runs |
| `/usage-coach undo <fix>` | Undo a fix |
| `/usage-coach share` | Make a numbers-only summary to check and send yourself |
| `/usage-coach sample` | Demo report with made-up data |

## Privacy rules

- The report and all saved numbers stay on the person's computer. Claude does read some prompts to judge them, through the same Claude account the person already uses.
- Nothing is sent to the company automatically or secretly.
- A shared summary has numbers only: no prompts, code, project names, levels or monthly targets. It is never for performance review or ranking.

## Where we are

| Done | Not done |
| --- | --- |
| Full requirements, with a target for each of the 26 metrics | The other 3 metrics: Cost of corrections, Repeated mistakes, Potential savings |
| First version of the tool, with 23 metrics and detailed coaching | Proof with real people other than the first tester |
| Sample [user journey page](user-journey.html) (its example numbers are older than the first version) | Two metrics not proven yet: Repeated mistakes, Risky allow rules |
| `/insights` runs from a script on one Mac | Test with many sessions, and with desktop-app-only users |
| | Check that the targets and the halfway steps are realistic |

**Plan:** 2-week test with 5–10 volunteers → 4–6 weeks to build → 2-month pilot. Before the test, name a person to maintain the tool and find the volunteers.

**Later, not in the first release:** 28 more metrics, rewriting prompts inside the chat, claude.ai chats, and a team trend for the company (only with employees' choice and privacy approval).
