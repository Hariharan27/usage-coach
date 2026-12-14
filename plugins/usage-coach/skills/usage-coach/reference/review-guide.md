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
note 3 prompt: The page wasn't named, so Claude changed the wrong one first.
rule 12: Keep it short
routine 15: Build, install and open the app
```

The number after `note`, `rule` and `routine` is the number of the message. It is always needed.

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
- **note:** a moment worth learning from, with its message number and one word for the topic. Say what happened and what it cost, in one sentence. Write at most 8 for each chat, the most useful ones, and none if the chat went well.
- **rule:** a wish about how Claude should work or write, which would also make sense in other chats, such as "don't send, only draft". A wish about length, tone or format counts too, also when it is part of a longer request. Leave out wishes that fit only this one result.
- **routine:** a set of steps the person asks for again and again, such as "build, install and open the app".

When a rule or routine means the same as an earlier one, in any wording or language, use exactly the same words for it. That is how repeats are found.

**Before you send a page,** go through all its chats once more, only for repeats. If the person asked for the same thing in two or more chats, or it is already in the list of rules and routines found so far, every one of those chats needs its own line.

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
