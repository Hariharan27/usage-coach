# How to review a chat

Read each chat from start to end, the way an experienced colleague would. Think about what the person wanted, how it went, and what would have got them there faster. Use your own judgement. It works the same for any kind of work, any language or mix of languages, and any level of experience.

Judge the way of working, never the person. Spelling, grammar, short messages and tone don't matter. Exploring, asking questions and changing one's mind are normal work.

## What to write for each chat

```text
# 1
about: Fix the wrong total on the checkout page
prompting: practicing
steering: advanced
work: demanding
task 1: no
task 9: yes
done: no
example: none
restart: none
correction 5: vague
correction 7: clear
bundled 9
note 3 prompt: The page wasn't named, so Claude changed the wrong one first.
rule 12: Keep it short
routine 15: Build, install and open the app
mistake 7: Changed the wrong page
```

The number after `task`, `note`, `rule`, `routine`, `mistake`, `correction` and `bundled` is the number of the message. It is always needed.

- **about:** what the chat was for, in 3 to 12 plain English words. No names of people, no secrets.
- **prompting:** did Claude get what it needed to do the work well the first time?
  - `advanced`: yes, nearly always. Also use this when there was nothing to get wrong.
  - `practicing`: some requests left out something that cost a wrong turn or extra messages.
  - `basic`: most requests did.
- **steering:** when something went wrong, was it put right quickly?
  - `advanced`: little went wrong, or one clear message fixed it.
  - `practicing`: some problems took several messages to fix.
  - `basic`: most of the chat went on fixing the same kinds of problems.
- **work:** how hard was the work itself, whatever way it went?
  - `simple`: a smaller, cheaper model would very likely have done it just as well: a short question, a small text, a small and clear change, or running known steps.
  - `demanding`: everything else. Also use this when you are not sure.
- **task:** one line for each message, anywhere in the chat, that starts a new task: a new piece of work with its own outcome. Then say whether it names the outcome it is for, or the reason for it.
  - `yes` when it names an outcome or a reason: "so that…", a target, who it is for, or the problem it solves. "Add a cache so the orders page loads under 1 s" and "Refactor auth.ts, it's too hard for new joiners to read" are both `yes`.
  - `no` when it only says the action, however detailed: "add a cache" and "add a cache to the orders API" are both `no`.
  - Not a task, so no line: a plain question ("what does useEffect do?"), a next step, follow-up or correction of the work before, a message that only continues ("continue", "go on with the plan"), and a small one-step action that needs no goal (open a file or a report, push a branch, send a file, run one command).
  - A request with two or more steps is a task, even when each step is small: "commit and push", "rebase and update the PR", "create a ticket and move it to in progress".
  - A chat can have no task lines, or several.
- **done:** does the chat's first request say how to check the result: a test to run, the output expected, or a clear condition such as "done when the build passes"? `yes` or `no`.
  - `done` is only about the first message of the chat. In a later part of a long chat (the heading says "part 2 of 3"), leave it out. `task` lines go in every part.
- **example:** when the person asked for a format or style (a table, a layout, a tone, a file like another), did they point to an example to follow, such as a file with @ or a sample pasted? `yes`, `no`, or `none` if they never asked for a format or style.
- **restart:** did one request get 2 corrections that still left it wrong? `yes` if the person then started fresh (asked for a new chat or a /clear, or rewrote the whole request from scratch) instead of a third correction; `no` if they sent a third correction; `none` if it never happened.
- **correction:** one line for each message that redirects Claude after it acted, because Claude got it wrong: it misunderstood the request, did something that wasn't asked, or the result doesn't work. These are not corrections: a new wish or next step ("also add a logo"), an edit to a draft that met the request ("make the email shorter", "remove that line"), and a question about the result ("does this use real data?"). When unsure, it is not a correction. `clear` when the message says what is wrong and what is expected ("Not that: empty lists must return []"), `vague` when it only says it is wrong ("no", "still broken", "try again").
- **bundled:** one line for each message that asks for 3 or more unrelated things at once. Steps of one task are not unrelated.
- **mistake:** a mistake of Claude's that the person had to correct and that could happen again in other chats, such as "Added a co-author tag" or "Used npm instead of pnpm". Leave out one-off slips about this chat's content. Like rules, use exactly the same words for the same mistake in every chat.
- **note:** a moment worth learning from, with its message number and one word for the topic. Say what happened and what it cost, in one sentence. Write at most 8 for each chat, the most useful ones, and none if the chat went well.
- **rule:** a wish about how Claude should work or write, which would also make sense in other chats, such as "don't send, only draft". A wish about length, tone or format counts too, also when it is part of a longer request. Leave out wishes that fit only this one result.
- **routine:** a set of steps the person asks for again and again, such as "build, install and open the app".

When a rule, routine or mistake means the same as an earlier one, in any wording or language, use exactly the same words for it. That is how repeats are found.

**Before you send a page,** go through all its chats once more, only for repeats. If the person asked for the same thing in two or more chats, or it is already in the list of rules, routines and mistakes found so far, every one of those chats needs its own line.

## Topics for notes

| Topic | Use it when |
| --- | --- |
| `prompt` | The request left out something Claude needed, and it cost time |
| `steering` | Claude's work was rejected or redone, and one clearer message could have ended it sooner |
| `loop` | One request needed 3 or more corrections before the result was right, or the person gave up. Count every message that says the result is still wrong, also when something else is wrong each time. New wishes don't count. Use the number of the last correction, and write it once for each request |
| `plan` | Bigger work started before the approach was agreed, and large parts had to be rebuilt later |
| `check` | The person found a mistake that Claude could have found itself with a test, a build or a comparison |
| `paste` | A long text was pasted where Claude could have opened the file itself |

When two topics fit the same moment, write a note for each.

A chat rated below `advanced` needs at least one note that shows why: `prompt` for prompting, and any topic for steering. Rate the chat first, then write the notes. Write only what the messages show. Don't guess what happened outside them.
