# Made-up people

Chats of invented people with different jobs, languages and habits, for testing the coach with the real Claude:

```bash
python3 tools/review_agreement.py tests/usage-coach/people/*.txt --runs 3
```

- `expect` lines say what a fair colleague would conclude: a level (`|` between two fair answers), findings that must be there (`yes`), and findings that must not (`no`).
- Each `## project` starts a chat. A line that starts with `>` is the last thing Claude said before the next message.
- A line that starts with `! ` is a message sent after stopping Claude.
- A `model` line says which model answers in the chats after it. Without one, nothing is said about Model fit.

Nothing here comes from real logs. Keep it that way.
