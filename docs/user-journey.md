# Claude Usage Coach: user journey

Dec 13, 2026 · @Hari · Supports [requirements-v4.md](requirements-v4.md)

This document follows one monthly run of `/usage-coach` for three example users. To see what each one sees on screen, open [user-journey.html](user-journey.html) in a browser. It is a single file and works offline, apart from the links to the Claude docs.

All people and numbers here are made up. "Mostly Basic", "Mostly Practicing" and "Mostly Advanced" are labels for these examples only: the report gives a level for each area and never an overall level (§3.3 of the requirements).

## 1. The journey

Everyone goes through the same seven steps. The last one is optional.

| Step | The person does | The person sees | Requirements |
| --- | --- | --- | --- |
| 1. Run the coach | Types `/usage-coach`; on the first run, accepts a short notice | First run only: what is read, and that sampled prompts go to the Claude model they already use. The coach runs `/insights` internally and joins it with the logs, then the report opens in the default browser | UC1, FR10, FR29, FR35 |
| 2. Where you are today | Reads one row for each area | The number now, next month's target, the final target and the level | UC14, FR28 |
| 3. Progress | Checks last month's priorities | Before and after for each habit, the target that was set and a status; hidden on the first run | FR20, FR40 |
| 4. Top 3 | Picks where to start, and opens a card for the evidence | 3 priority actions. Each shows what they did, their goal (now → next month → target), the best Claude feature, how to use it, related features and a docs link, with time saved, usage saved, "Setup" or "Safety". Then every other finding in order | UC3, UC15, FR19, FR31 |
| 5. All 26 metrics | Clicks any metric | Now, next month's target and the final target. A click opens the examples behind it and advice from both coaches (below) | UC2, UC3, UC15, UC17, FR12, FR39 |
| 6. Fix and recheck | Says yes or no to each fix in the chat | The exact change before it is written; its status in the next run | UC4, FR14, FR15 |
| 7. Share, if they want to | Types `/usage-coach share`, checks the summary and sends it themselves | A numbers-only file with no prompts, code, names, levels or targets. Nothing is sent automatically | UC16, FR34 |

### What opens when they click a metric

Every metric opens in the page, and each top 3 action links to the same view. Example: Ravi clicks **Clear first prompts**.

| Part | What Ravi sees |
| --- | --- |
| **Examples from the logs** | Dec 10, payments-api: "Refunds are failing, please fix". Claude asked which refunds. 2 corrections followed |
| **Why, and what it cost** | 29 of 60 first prompts missed the file, the goal or the check. |
| **Prompt and loop coach** | Better: "Partial refunds return a 500 in @src/refunds.ts since Monday. Find the cause, fix it, and run the refund tests." |
| **Feature coach** | Best feature: A specific prompt. Say what you want, the context and what a good result looks like. Use @ to include a file. Related: Plan mode, CLAUDE.md. Then a docs link |

- **Target met:** it says there is nothing to fix, and shows the feature that keeps it there.
- **Too little evidence:** it says so, and shows the feature only.
- **The two totals** (Turns per task and Potential savings) show what makes up the number, with no feature of their own.
- In the real report, the examples come from the person's own logs, with secrets removed. The ones in the page are made up.

## 2. The three example users

| | Asha: mostly Basic | Ravi: mostly Practicing | Meera: mostly Advanced |
| --- | --- | --- | --- |
| **Run** | First run, 14 sessions | Third run, 46 sessions | Sixth run, 88 sessions |
| **Progress** | Hidden until the second run | Corrections improved but missed the target; checking has not changed | Planning met its target; one repeated problem fixed |
| **Top 3** | 1. Say the file, the problem and how to check<br>2. Check changes before moving on<br>3. Create a CLAUDE.md | 1. Stop retyping "use pnpm"<br>2. Plan before big changes<br>3. Use the everyday model for quick tasks | 1. Narrow a risky permission rule<br>2. Turn a pasted checklist into a skill<br>3. Plan before big changes |
| **Best features** | A specific prompt; a check Claude can run; `/init` | CLAUDE.md; plan mode; `/model` | Permission rules; a skill; plan mode |
| **Fix offered** | A "run the tests after every change" rule | A "use pnpm" rule | Exact commands in place of `Bash(*)` |
| **Example next run** | Prompting beats its monthly target and moves to Practicing | The pnpm fix shows as Watching | Planning moves to Advanced |
| **On screen** | [Open Asha's report](user-journey.html#asha) | [Open Ravi's report](user-journey.html#ravi) | [Open Meera's report](user-journey.html#meera) |

### Levels each user sees

| Area | Asha | Ravi | Meera |
| --- | --- | --- | --- |
| Prompting | Basic | Practicing | Advanced |
| Steering | Basic | Practicing | Advanced |
| Context | Practicing, close to Advanced | Practicing | Advanced |
| Checking | Basic | Practicing | Advanced |
| Planning | Not enough data yet | Practicing | Practicing |
| Project memory | Basic | Practicing | Advanced |
| Features | Basic | Practicing | Advanced |
| Model choice | Basic | Basic, close to Practicing | Advanced |

### All 26 metrics: now → next month, and the final target

Next month's target follows the halfway rule (§4.1). "Keep" means the target is already met.

| Metric | Asha | Ravi | Meera | Target |
| --- | --- | --- | --- | --- |
| Clear first prompts | 19% → 45% or more | 52% → 61% or more | 78% → keep | 70% or more |
| Corrections per task | 3.6 → 2.5 or less | 2.3 → 1.9 or less | 1.2 → keep | Under 1.5 |
| Long loops | 56% → 33% or less | 32% → 21% or less | 8% → keep | Under 10% |
| Early stops | 14% → 32% or more | 36% → 43% or more | 58% → keep | 50% or more |
| Cost of corrections | 38% → 24% or less | 21% → 15% or less | 9% → keep | Under 10% |
| Turns per task | 6.2 → 5.6 or less | 5.1 → 4.8 or less | 3.4 → 3.2 or less | 20% below first report |
| Pasted bulk | 6% → 0% | 3% → 0% | 1% → 0% | 0% |
| Overlong sessions | 14% → Under 10% | 22% → 16% or less | 3% → keep | Under 10% |
| Cold restarts | 21% → 10% or less | 13% → 6% or less | 5% → 0% | 0% |
| Cache breaks | 14% → 7% or less | 9% → 0% | 2% → 0% | 0% |
| Cache efficiency | 92% → keep | 95% → keep | 97% → keep | 90% or more |
| Unused MCP servers | 50% → 0% | 25% → 0% | 0% → keep | 0% |
| Plan before big changes | Not enough data yet | 31% → 41% or more | 44% → 50% or more | 50% or more |
| Checked changes | 13% → 37% or more | 46% → 53% or more | 71% → keep | 60% or more |
| Repeated instructions | 21% → 10% or less | 13% → 6% or less | 0% → keep | 0% |
| Repeated mistakes | 5% → 0% | 4% → 0% | 0% → keep | 0% |
| Pasted procedures | 0% → keep | 0% → keep | 4% → 0% | 0% |
| CLAUDE.md coverage | 33% → 100% | 75% → 100% | 100% → keep | 100% |
| CLAUDE.md health | 0% → keep | 33% → 0% | 0% → keep | 0% |
| Power features used | 17% → 42% or more | 50% → 58% or more | 75% → keep | 67% or more |
| Subagent use | 0% → Over 0% | 7% → keep | 31% → keep | Over 0% |
| Model fit | 50% → 30% or less | 34% → 22% or less | 4% → keep | Under 10% |
| Risky allow rules | 0% → keep | 0% → keep | 8% → 0% | 0% |
| Secret files touched | 0% → keep | 0% → keep | 0% → keep | 0% |
| Skip-permissions mode | 0% → keep | 0% → keep | 0% → keep | 0% |
| Potential savings | 22% → 13% or less | 14% → Under 5% | 6% → Under 5% | Under 5% |

## 3. How the advice changes

- **Mostly Basic:** core habits that help every task, such as clearer prompts, checking changes and adding a CLAUDE.md.
- **Mostly Practicing:** repeated problems that can be fixed once in the setup, and habits that are only half in place.
- **Mostly Advanced:** fine-tuning, such as permissions and new skills. Safety findings still come first, however strong the other areas are.

## 4. Other paths

| Situation | What happens | Requirements |
| --- | --- | --- |
| Fewer than 10 sessions | A starter report with setup health and features worth trying; no levels or trends | UC9, FR23 |
| Too little evidence in one area | That area shows "Not enough data yet" instead of Basic | §3.3 |
| Non-developer | Cards that don't apply, such as Checking, are hidden rather than shown as failures | FR22 |
| The person says no to the first-run notice | Nothing is read and no report is made | FR29 |
| The person says no to a fix | Nothing is written | NFR3 |
| The person regrets a fix | `/usage-coach undo <fix>` restores the file | UC5, FR25 |
| The work isn't coding, such as an email | The prompt check looks for who it is for, the key points, and the length or tone. If they keep asking for shorter answers, it suggests an output style | §2.5, FR32 |
| They don't want to share | Nothing happens, and nobody is told | §7 |
| `/insights` can't run, for example because `claude` isn't signed in | The report still opens from the logs alone, and the About page says so | FR36 |
| They miss next month's target | The same target stays for another month. There is no penalty, and nobody else sees it | §4.1, FR40 |
| A finding looks wrong | "This is wrong" hides the card for that period and counts the flag | UC11, FR26 |

## 5. Keeping this up to date

The page works out each level from the §3.3 thresholds, and each monthly target from the §4.1 rule and the §4.2 targets. If those change, update the `AREAS` and `METRICS` lists in `user-journey.html` and the two tables above, then run the tests from this folder (Node 20 or later, nothing to install):

```bash
node --test tests/user-journey.test.mjs
```
