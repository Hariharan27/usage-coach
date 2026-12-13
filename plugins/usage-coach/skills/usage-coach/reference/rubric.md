# How to judge each message

Version 1. Judge by meaning, in any language or mix of languages, and for any kind of work. When a case is close, pick the reading that is kinder to the person.

Write one line for each message:

```text
<number> | start | <kind> | <clear, unclear or open> | <goal>
<number> | same
<number> | correction
```

Add ` | rule: <instruction>` to the end of any line that needs it.

## `start`: does this message begin a new task?

A task is a run of messages working toward one goal.

- **start:** the person moves to a different goal or a different piece of work. The first message in a session is always a start.
- **same** or **correction:** they continue, correct, approve, answer a question, ask about the result, or ask for the next step of the same goal.
- Committing, pushing, testing or sending what was just made is part of the same task.
- "Next, do X" is a start only when X has its own goal.

For a start, also give:

- goal: what they wanted, in 3 to 8 plain words. No names of people, no secrets.
- kind: `code`, `writing` (email or document), `research` (analysis or questions), `setup` (tools, accounts, operations), or `other`.
- `clear`, `unclear` or `open`: see below.

## `clear`, `unclear` or `open`: was the first message of the task clear?

It is clear when all three parts are there. What each part means depends on the work:

| Kind | What they want | The context | What a good result looks like |
| --- | --- | --- | --- |
| code | The problem or change | The file, screen or pattern | The test, build or behaviour that proves it |
| writing | Who it is for and why | The key points or source | Length, tone or format |
| research | The question | The data or sources | The decision it supports, or the format |
| setup | The end state | The machine, app or account | How to confirm it works |

- **clear:** all three are there, or are obvious from the session so far, such as "now do the same for the second file".
- **unclear:** Claude had to guess at least one that matters.
- **open:** an open question, a quick question, or exploring. These are not marked down.

## `same` or `correction`: for messages that are not a start

- **correction:** the person rejects or redirects what Claude just did or said: "no, the other one", "too long", "that's not what I asked", "still broken".
- **same:** new information Claude asked for, an approval, a follow-up question, or the next step.
- A message sent after stopping Claude is usually a correction, but not when it only adds something new.

## `rule`: a standing instruction

Add this only when the message tells Claude how to work in general, so that it would be worth saving as a rule: "keep it short", "use pnpm", "show me before you send". Write it as a short English rule of 2 to 8 words. Leave it out for anything that only applies to the task at hand.
