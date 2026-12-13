# Claude Usage Coach: user journey

Dec 13, 2026 · @Hari · Supports [requirements-v3.md](requirements-v3.md)

This document follows one monthly run of `/usage-coach` for three example users. To see what each one sees on screen, open [user-journey.html](user-journey.html) in a browser. It is a single file and works offline.

All people and numbers here are made up. "Mostly Basic", "Mostly Practicing" and "Mostly Advanced" are labels for these examples only: the report gives a level for each area and never an overall level (§2.7 of the requirements).

## 1. The journey

Everyone goes through the same five steps.

| Step | The person does | The person sees | Requirements |
| --- | --- | --- | --- |
| 1. Run the coach | Types `/usage-coach` | The report opens in the default browser | UC1, FR10 |
| 2. Where you are today | Reads one row for each area | Level, the number behind it and what reaches the next level | UC14, FR28 |
| 3. Progress | Checks last month's priorities | Before and after for each habit; hidden on the first run | FR20 |
| 4. Top 3 | Picks where to start, and opens a card for the evidence | 3 priority actions, then every other finding in order | UC3, FR19 |
| 5. Fix and recheck | Says yes or no to each fix in the chat | The exact change before it is written; its status in the next run | UC4, FR14, FR15 |

## 2. The three example users

| | Asha: mostly Basic | Ravi: mostly Practicing | Meera: mostly Advanced |
| --- | --- | --- | --- |
| **Run** | First run, 14 sessions | Third run, 46 sessions | Sixth run, 88 sessions |
| **Progress** | Hidden until the second run | Corrections improved; checking has not changed | Planning improved; one repeated problem fixed |
| **Top 3** | 1. Say the file, the problem and how to check<br>2. Check changes before moving on<br>3. Create a CLAUDE.md | 1. Stop retyping "use pnpm"<br>2. Plan before big changes<br>3. Use the everyday model for quick tasks | 1. Narrow a risky permission rule<br>2. Turn a pasted checklist into a skill<br>3. Plan before big changes |
| **Fix offered** | A "run the tests after every change" rule | A "use pnpm" rule | Exact commands in place of `Bash(*)` |
| **Example next run** | Prompting moves to Practicing | The pnpm fix shows as Watching | Planning moves to Advanced |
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

## 3. How the advice changes

- **Mostly Basic:** core habits that help every task, such as clearer prompts, checking changes and adding a CLAUDE.md.
- **Mostly Practicing:** repeated problems that can be fixed once in the setup, and habits that are only half in place.
- **Mostly Advanced:** fine-tuning, such as permissions and new skills. Safety findings still come first, however strong the other areas are.

## 4. Other paths

| Situation | What happens | Requirements |
| --- | --- | --- |
| Fewer than 10 sessions | A starter report with setup health and features worth trying; no levels or trends | UC9, FR23 |
| Too little evidence in one area | That area shows "Not enough data yet" instead of Basic | §2.7 |
| Non-developer | Cards that don't apply, such as Checking, are hidden rather than shown as failures | FR22 |
| The person says no to a fix | Nothing is written | NFR3 |
| The person regrets a fix | `/usage-coach undo <fix>` restores the file | UC5, FR25 |
| A finding looks wrong | "This is wrong" hides the card for that period and counts the flag | UC11, FR26 |

## 5. Keeping this up to date

The page works out each level from the §2.7 thresholds. If those change, update the `AREAS` list in `user-journey.html` and the levels table above, then run the tests from this folder (Node 20 or later, nothing to install):

```bash
node --test tests/user-journey.test.mjs
```
