"""Rules and calculations, one module at a time."""
from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from helpers import DAY, MINUTE, REPO, SandboxCase, compaction, human, record, reply, request, tool, typed_skill, untagged, write_log

from usage_coach.activity import is_top_model, model_label
from usage_coach.commits import git_work
from usage_coach.drafts import personal_target, project_targets
from usage_coach.goals import CARDS, DORA_CARD, DORA_METRICS, GROUPS, LEVEL, LEVELS, METRICS, PROMPTING, Card, Metric, card_level, goal_for, level_for, number_text, progress_for
from usage_coach.insights import find_claude, read_facets, refresh_insights, run
from usage_coach.work import command_name
from usage_coach.logs import PASTE_CHARACTERS, git_checkout, PASTE_LINES, Coverage, Session, Turn, classify, is_git_only, is_list, is_paste, paste_kind, is_real_project, has_claude_md, points_to_source, project_for, read_sessions
from usage_coach.metrics import SETUP_SHARE, Analysis, Evidence, Result, _memory_health, analyse, chosen_features, is_custom_skill
from usage_coach.redact import redact, snippet
from usage_coach.report import CONTEXT_LIMIT, HELPER, REACH, REWRITE, cards_shown, findings_for, helper_data, next_shown, parse_advice, render_page, report_data
from usage_coach.review import chats_from, pages, parse_reviews, print_page
from usage_coach.safety import files_in_command, is_too_wide, read_rules, secret_name, secrets_shown
from usage_coach.setup import FEATURES, Setup, model_set_by_org, read_bypass_defaults, read_ci_jobs, read_custom_skills, read_setup, repeated_lines, server_key
from usage_coach.store import CoachError, Store

HOUR = 60 * MINUTE

START = 1796115600000  # 1 December 2026
# No agreed metric is a rating any more, but the rules for ratings stay, so they are checked on one made here.
RATING = Metric("rating", "Rating", PROMPTING, "A rating", "Claude rates each chat.", LEVEL, "Saves time", target=2, ease=0.7, higher=True, practicing=1)
METRIC = {**{metric.id: metric for metric in (*METRICS, *DORA_METRICS)}, RATING.id: RATING}


class Redaction(unittest.TestCase):
    def test_secrets_are_hidden(self):
        # Built from parts so that secret scanners don't flag this file.
        secrets = ["sk-" + "ant-api03-" + "a1B2" * 6, "ghp_" + "a1B2c3" * 5, "AKIA" + "ABCDEFGH12345678", "gsk_" + "a1B2c3" * 5,
                   "123456789:" + "AbCdE" * 7, "eyJ" + "hbGciOiJI.eyJzdWIiOiIx.abcDEF123"]
        for secret in secrets:
            for text in (f"use {secret} now", f"இது{secret}"):
                with self.subTest(text[:10]):
                    self.assertNotIn(secret, redact(text))
        for text in ("password: hunter2!", "API_KEY=hunter2!", 'token is "hunter2!"', "my passcode = hunter2!",
                     "postgres://admin:hunter2!@db/app", "Authorization: Bearer hunter2hunter2"):
            with self.subTest(text):
                self.assertNotIn("hunter2", redact(text))
        self.assertEqual(redact("-----BEGIN RSA " + "PRIVATE KEY-----\nabc\ndef"), "[hidden]")
        self.assertEqual(redact("Fix the token refresh in session.ts"), "Fix the token refresh in session.ts")

    def test_amazon_bedrock_keys_are_hidden(self):
        # Made up, and put together here so that no scanner takes them for real keys.
        long_lived = "ABSK" + "Qm9+dy/k" * 16 + "=="
        short_lived = "bedrock-api-key-" + "YmVkcm9ja1" * 12 + "&Version=1".replace("&", "%26")
        for secret in (long_lived, long_lived[:40], short_lived):
            for text in (secret, f"use this key {secret} for now", f'key="{secret}"', f"`{secret}`", f"\u0b87\u0ba4\u0bc1{secret}",
                         f"export AWS_BEARER_TOKEN_BEDROCK={secret}", f'setx AWS_BEARER_TOKEN_BEDROCK "{secret}"'):
                with self.subTest(text=text[:30], length=len(secret)):
                    self.assertNotIn(secret[-16:], redact(text))
                    self.assertNotIn(secret[4:24], snippet(text, 60), "a cut never leaves part of it")
        for text in ("Add an ABSK prefix check", "Rotate the bedrock-api-key-rotation job", "ABSK keys are for Bedrock"):
            self.assertEqual(redact(text), text)

    def test_a_secret_word_in_the_middle_of_a_variable_name_counts(self):
        for name in ("AWS_BEARER_TOKEN_BEDROCK", "OPENAI_API_KEY_PROD", "DB_PASSWORD_STAGING", "APP_SECRET_V2"):
            for text in (f"{name}=qwertyuiop123456", f'"{name}": "qwertyuiop123456"', f"{name} = 'qwertyuiop123456'"):
                with self.subTest(text=text):
                    self.assertNotIn("qwertyuiop", redact(text))
                    self.assertIn(name, redact(text), "the name still says what was there")
        for text in ("TOKEN_LIMIT=4000", "MAX_TOKENS_PER_CALL=8192", "SECRET_NAME=app-db", "token_count = tokenizer_result_length"):
            self.assertEqual(redact(text), text)

    def test_email_addresses_are_hidden_and_git_addresses_are_not(self):
        self.assertEqual(redact("Mail jo.b+x@mail.example.co.uk, then push to git@example.org:team/app.git"),
                         "Mail [email], then push to git@example.org:team/app.git")

    def test_a_cut_never_leaves_part_of_a_secret(self):
        self.assertNotIn("abc", snippet("x" * 10 + " password=abcdefghijkl", 24))
        self.assertEqual(snippet("a  b\n c", 10), "a b c")


class Logs(SandboxCase):
    def read(self):
        return read_sessions(self.root, START - DAY, START + DAY)

    def test_only_messages_the_person_typed_are_turns(self):
        for expected, entry in (
            ("turn", human(START, "Fix it")),
            ("turn", human(START, "/Users/me/app is broken")),  # a path is not a command
            ("turn", untagged(START, "Older version")),
            ("command", human(START, "/clear")),
            ("command", human(START, "<bash-input>ls</bash-input>")),
            ("interrupt", untagged(START, "[Request interrupted by user]")),
            ("other", human(START, "x", isSidechain=True)),
            ("other", human(START, "x", isCompactSummary=True)),
            ("other", human(START, "done", origin={"kind": "task-notification"})),
            ("other", untagged(START, [{"type": "tool_result"}])),
            ("other", untagged(START, "<task-notification>done")),
            ("other", record("user", START, message=None)),
            ("turn", record("user", START, message={"content": [None, 5]}, origin="odd")),  # unknown parts count as an attachment
        ):
            with self.subTest(entry.get("message")):
                self.assertEqual(classify(entry)[0], expected)
        self.assertEqual(classify(human(START, "<system-reminder>hidden</system-reminder>Fix it"))[1], "Fix it")
        self.assertEqual(classify(human(START, [{"type": "image"}]))[1], "(attachment only)")

    def test_copies_bad_lines_and_other_dates(self):
        first = [human(START, "Fix it"), reply(START + MINUTE, "Done"), compaction(START + MINUTE), compaction(START + MINUTE, "manual"),
                 human(START + 2 * MINUTE, "Thanks")]
        write_log(self.root, "original", [human(START - 40 * DAY, "Old"), *first, "{broken", "", "null", "[" * 100000])
        time.sleep(0.02)
        write_log(self.root, "copy", [*first, human(START + 3 * MINUTE, "Next task"), record("user", START, timestamp=5), record("user", START, timestamp="soon")])
        sessions, coverage = self.read()
        self.assertEqual([[turn.text for turn in session.turns] for session in sessions], [["Fix it", "Thanks"], ["Next task"]])
        self.assertEqual([session.auto_compactions for session in sessions], [1, 0])
        self.assertEqual(sessions[0].compactions, [{"at": START + MINUTE, "before": 0, "dropped": 0}], "no sizes in the log: zeros")
        self.assertEqual(coverage, Coverage(files=2, unreadable_lines=3, copied_turns=2))

    def test_each_automatic_shortening_keeps_its_time_and_size(self):
        write_log(self.root, "a", [human(START, "Build it"), compaction(START + MINUTE, preTokens=370_000, postTokens=40_000),
                                   compaction(START + 2 * MINUTE, preTokens="big", postTokens=True), compaction(START + 3 * MINUTE, "manual", preTokens=9),
                                   compaction(START + 4 * MINUTE, preTokens=100, postTokens=300), human(START + 5 * MINUTE, "Thanks")])
        [session], _ = self.read()
        self.assertEqual(session.compactions, [{"at": START + MINUTE, "before": 370_000, "dropped": 330_000},
                                               {"at": START + 2 * MINUTE, "before": 0, "dropped": 0},
                                               {"at": START + 4 * MINUTE, "before": 100, "dropped": 0}], "manual ones and bad numbers are left out or zero")
        self.assertEqual(Session.from_json(json.loads(json.dumps(session.to_json()))).compactions, session.compactions)

    def test_a_chat_that_goes_on_from_earlier_work_is_marked(self):
        write_log(self.root, "fresh", [human(START, "Fix it"), compaction(START + MINUTE),
                                       human(START + MINUTE, "This session is being continued from a previous conversation. Summary: ...", isCompactSummary=True),
                                       human(START + 2 * MINUTE, "Next")])
        write_log(self.root, "older", [human(START - 40 * DAY, "Old start"), human(START, "Go on")])
        write_log(self.root, "summary", [untagged(START, "This session is being continued from a previous conversation. Summary: ..."), human(START + MINUTE, "Carry on")])
        sessions, _ = self.read()
        self.assertEqual({session.id: session.continued for session in sessions}, {"fresh": False, "older": True, "summary": True},
                         "a summary after a compaction later in the chat is not a resume")

    def test_a_resumed_chat_is_marked(self):
        first = [human(START, "Fix it"), reply(START + MINUTE, "Done")]
        write_log(self.root, "original", first)
        time.sleep(0.02)
        write_log(self.root, "resumed", [*first, human(START + 2 * MINUTE, "Now the tests")])
        sessions, _ = self.read()
        self.assertEqual([(session.id, session.continued) for session in sessions], [("original", False), ("resumed", True)])

    def test_a_message_with_a_unicode_line_separator_is_kept(self):
        write_log(self.root, "a", [human(START, "one two three\x85four"), human(START + MINUTE, "x" * 200000)])
        sessions, coverage = self.read()
        self.assertEqual([len(turn.text) for turn in sessions[0].turns], [18, 200000])
        self.assertEqual(coverage.unreadable_lines, 0)

    def test_active_time_caps_breaks_and_interrupts_mark_the_next_message(self):
        write_log(self.root, "a", [human(START, "Fix it"), reply(START + 2 * MINUTE, "Working"), untagged(START + 3 * MINUTE, "[Request interrupted by user]"),
                                   human(START + 63 * MINUTE, "No, the other file"), reply(START + 64 * MINUTE, "Done")])
        turns = self.read()[0][0].turns
        self.assertEqual([turn.active_ms / MINUTE for turn in turns], [3, 6])
        self.assertEqual([turn.interrupted for turn in turns], [False, True])
        self.assertEqual(turns[1].before, "Working")

    def test_projects_are_found_by_git_root_then_top_folder(self):
        app, inner = self.root / "app", self.root / "app" / "src"
        inner.mkdir(parents=True)
        self.assertEqual(project_for([str(inner), str(inner), str(app)]), str(app))
        (inner / ".git").mkdir()
        self.assertEqual(project_for([str(inner), str(inner), str(app)]), str(inner))
        real = lambda path, temporary=(): is_real_project(str(path), home=str(self.root), temporary=temporary)
        self.assertTrue(real(inner))
        self.assertFalse(real(inner, [str(app)]), "temporary folder")
        self.assertFalse(real(self.root), "home")
        self.assertFalse(real(self.root / "gone"))


class Safety(SandboxCase):
    def test_only_rules_that_run_anything_are_too_wide(self):
        for rule in ("Bash", "Bash(*)", "Bash(:*)", " Bash( * ) ", "PowerShell(*)", "Bash(* --version)", "Bash(sudo *)", "Bash(sudo:*)", "Bash(bash -c *)", "Bash(python3 *)",
                     "Bash(/usr/bin/python3.12 -c:*)", "Bash(node*)", "Bash(npx -y *)", "PowerShell(pwsh.exe *)",
                     "Bash(uv run *)", "Bash(uv run:*)", "Bash(npm exec *)", "Bash(pnpm dlx *)", "Bash(docker run --rm *)", "Bash(kubectl exec *)",
                     "Bash(bundle exec *)", "Bash(timeout *)", "Bash(watch *)"):
            with self.subTest(rule):
                self.assertTrue(is_too_wide(rule))
        for rule in ("Bash(npm run *)", "Bash(npm run:*)", "Bash(git *)", "Bash(ls)", "Bash(python3 -m pytest *)", "Bash(python3 tools/check.py:*)", "Bash(npx tsc *)", "Bash(sudo reboot)",
                     "Bash(uv run pytest *)", "Bash(docker ps *)", "Bash(npm exec tsc *)", "Bash(uv sync *)", "Bash(npm test *)",
                     "Read(*)", "WebFetch", "mcp__mail__*", "BashOutput", "", "Bash(*"):
            with self.subTest(rule):
                self.assertFalse(is_too_wide(rule))

    def test_rules_are_read_from_every_settings_file(self):
        claude, app = self.root / "claude", self.root / "app"
        (app / ".claude").mkdir(parents=True)
        claude.mkdir()
        (claude / "settings.json").write_text('\ufeff{"permissions": {"allow": ["Bash(*)", "Bash(*)", 5]}}', encoding="utf-8")
        (app / ".claude" / "settings.json").write_text("{broken", encoding="utf-8")
        (app / ".claude" / "settings.local.json").write_text('{"permissions": {"allow": ["Bash(curl -H \'token: abc123\' x)"], "deny": ["Bash(*)"]}}', encoding="utf-8")
        rules = read_rules(claude, [{"folder": str(app), "name": "app"}, {"folder": "/gone", "name": "gone"}])
        self.assertEqual([(rule["file"], rule["where"], rule["tooWide"]) for rule in rules], [("settings.json", "all your projects", True), ("settings.local.json", "app", False)])
        self.assertNotIn("abc123", json.dumps(rules))
        for damaged in ("[]", '{"permissions": []}', '{"permissions": {"allow": "Bash(*)"}}', "[" * 100000):
            (claude / "settings.json").write_text(damaged, encoding="utf-8")
            self.assertEqual(read_rules(claude, []), [])

    def test_secret_files_are_known_by_name(self):
        for name in (".env", ".env.local", "prod.env", "id_rsa", "id_ed25519", "server.key", "cert.key", "server.pem", "credentials", "credentials.json", "secrets.yaml", "service-account-prod.json"):
            with self.subTest(name):
                self.assertEqual(secret_name(f"/work/app/{name}"), name)
        for name in (".env.example", ".env.local.sample", "id_rsa.pub", "cert.pem", "ca-cert.pem", "fullchain.pem", "environment.ts", "keys.ts", "secrets.py", ""):
            with self.subTest(name):
                self.assertIsNone(secret_name(f"/work/app/{name}"))
        self.assertEqual(secret_name("C:\\app\\.env"), ".env")
        self.assertIsNone(secret_name(None))

    def test_commands_that_show_or_change_a_secret_file(self):
        for command, expected in (
            ("cat .env", "opened"), ("cd app && head -n 5 ./.env.local | sort", "opened"), ("sudo cat /etc/server.key", "opened"), ("cat < .env", "opened"), ("grep -A 3 KEY .env", "opened"),
            ("A=1 sed -n '' 1p .env", "opened"), ("echo hi\ncat \\\n .env", "opened"), ("# don't\ncat .env", "opened"), ("cat .env 2>&1", "opened"), ("sed -i '' 's/a/b/' .env", "changed"),
            ("echo A=1 >> .env", "changed"), ("echo A=1 | tee -a .env", "changed"), ("cat > .env <<'EOF'\nA=1\nEOF", "changed"),
        ):
            with self.subTest(command):
                self.assertEqual([happened for happened, _ in files_in_command(command)], [expected])
        for command in ("ls -la .env", "find . -name .env", "git add .env", "grep -rn .env src", "grep -A 3 .env src", "grep -q KEY .env", "rg --files .env", "cp .env.example .env", "source .env", "rm .env",
                        "export $(cat .env | xargs) && npm start", "codesign --key server.key app", "echo 'cat .env'", "git commit -m 'cat > .env'", "cat > notes.md <<EOF\ncat .env\nEOF", "cat .env.example",
                        "cat 'open quote .env", "", "|", "cat"):
            with self.subTest(command):
                self.assertEqual(files_in_command(command), [])

    def test_secret_values_are_named_never_kept(self):
        key = "sk-" + "live-" + "a1B2c3d4"  # built from parts so that secret scanners don't flag this file
        for text, names in (
            (f"API_KEY={key}\nLLM_PROVIDER=bedrock-anthropic", ["API_KEY"]), (f"1\tPORT=3000\n2\tDB_PASSWORD='{key}'", ["DB_PASSWORD"]),
            (f"ai/.env:12:GROQ_API_KEY={key}", ["GROQ_API_KEY"]), (f"     3\u2192AWS_SECRET_ACCESS_KEY={key}", ["AWS_SECRET_ACCESS_KEY"]),
            (f"export TOKEN={key}", ["TOKEN"]), (f"password: {key}", ["password"]), (f"OPENAI_APIKEY={key}", ["OPENAI_APIKEY"]),
            ("DATABASE_URL=postgres://shop:" + "pw-1234" + "@db/shop", ["DATABASE_URL"]), (f"API_KEY={key}\nAPI_KEY={key}", ["API_KEY"]),
            ("API_KEY=\nSECRET_KEY=", []), ("MAIL_PASSWORD=abc***", []), ("API_KEY\nSECRET_KEY", []), ("MAX_TOKENS=4096000000", []),
            ("MONKEY=bananas-1234", []), ("API_KEY=short", []), ("DATABASE_URL=postgres://localhost/shop", []), ("DB_PASSWORD=${DB_PASSWORD}", []), ("DATABASE_URL: postgresql://${DB_USER:-app}:${DB_PASSWORD:-app-pass}@db/app", []),
            ("API_KEY=your_api_key_here", []), ("SECRET=<your secret>", []), ("TOKEN=xxxxxxxxxx", []), ("TOKEN=$GITHUB_TOKEN", []), (None, []),
        ):
            with self.subTest(text):
                self.assertEqual(secrets_shown(text), names)
                self.assertTrue(all(key not in name for name in secrets_shown(text)))
        for command, names in ((f"echo API_KEY={key} >> .env", ["API_KEY"]), (f"sed -i 's/^API_KEY=.*/API_KEY={key}/' .env", ["API_KEY"]),
                               ("grep '^API_KEY=' .env", []), ("v=$(grep '^DB_PASSWORD=' .env | cut -d= -f2-)", [])):
            with self.subTest(command):
                self.assertEqual(secrets_shown(command, anywhere=True), names)

    def test_safety_is_read_from_the_logs(self):
        key = "sk-" + "live-" + "a1B2c3d4"
        log = write_log(self.root, "a", [
            human(START - 40 * DAY, "Old", permissionMode="bypassPermissions"), *tool(START - 40 * DAY, "Read", file_path="/w/.env", said=f"1\tAPI_KEY={key}"),
            human(START, "Set up"), *tool(START + 1, "Read", file_path="/w/.env", said=f"1\tAPI_KEY={key}\n2\tPORT=3000"),
            *tool(START + 2, "Bash", command="cat .env", said=[{"type": "text", "text": f"API_KEY={key}\nDB_TOKEN={key}"}]),
            *tool(START + 2, "Bash", command="grep -oE '^[A-Z_]+=' .env", said="API_KEY=\nDB_TOKEN="), *tool(START + 2, "Bash", command="grep PORT .env", said="PORT=3000"),
            *tool(START + 3, "Edit", failed=True, file_path="/w/id_rsa", new_string=f"KEY={key}"),
            human(START + MINUTE, "Go on", permissionMode="bypassPermissions"),
            *tool(START + MINUTE + 1, "Grep", path="/w/b.env", output_mode="content", pattern="x", said=f"2:SECRET={key}"),
            *tool(START + MINUTE + 1, "Grep", path="/w/c.env", pattern="x", said=f"SECRET={key}"),
            *tool(START + MINUTE + 1, "Edit", file_path="/w/.env", old_string="API_KEY=old", new_string=f"API_KEY={key}"),
            *tool(START + MINUTE + 1, "MultiEdit", file_path="/w/.env.local", edits=[{"old_string": "a", "new_string": "PORT=1"}]),
            *tool(START + MINUTE + 2, "Write", file_path=5), *tool(START + MINUTE + 2, "Bash", command=None),
            human(START + 2 * MINUTE, "Thanks", permissionMode="acceptEdits")])
        helper = log.with_suffix("") / "subagents" / "agent-1.jsonl"
        helper.parent.mkdir(parents=True)
        helper.write_text("\n".join(["{broken", "null", *(json.dumps({**entry, "isSidechain": True}) for entry in tool(START + 5, "Read", file_path="/w/server.key", said=f"PRIVATE_KEY={key}"))]), encoding="utf-8")
        [session] = read_sessions(self.root, START - DAY, START + DAY)[0]
        first, second, _ = session.turns
        self.assertEqual([(found["turn"], found["happened"], found["file"], found["shown"]) for found in session.secret_files],
                         [(first.id, "opened", ".env", ["API_KEY", "DB_TOKEN"]), (second.id, "opened", "b.env", ["SECRET"]),
                          (second.id, "changed", ".env", ["API_KEY"]), (first.id, "opened", "server.key", ["PRIVATE_KEY"])])
        self.assertNotIn(key, json.dumps(session.to_json()))
        self.assertEqual(session.unchecked_turns, [second.id])
        self.assertEqual(Session.from_json(json.loads(json.dumps(session.to_json()))).secret_files, session.secret_files)


class ReplyBefore(SandboxCase):
    def test_a_shortened_chat_keeps_what_claude_had_said(self):
        write_log(self.root, "a", [human(START, "Fix it"), reply(START + 1, "Retries never stop."),
                                   compaction(START + 2, preTokens=370_000, postTokens=40_000), human(START + 3, "Stop them")])
        [session] = read_sessions(self.root, START - DAY, START + DAY)[0]
        self.assertEqual([turn.before for turn in session.turns], ["", "Retries never stop."], "the token count is not a reply")
        self.assertEqual(session.compactions, [{"at": START + 2, "before": 370_000, "dropped": 330_000}])


class PlanInLogs(SandboxCase):
    def test_each_message_keeps_its_changed_files_and_plan_mode(self):
        write_log(self.root, "a", [
            human(START, "Look around"), *tool(START + 1, "Read", file_path="/w/a.py"), reply(START + 2, "Here is the approach."),
            human(START + MINUTE, "Plan the change", permissionMode="plan"), *tool(START + MINUTE + 1, "ExitPlanMode", plan="steps"),
            *tool(START + MINUTE + 2, "Edit", file_path="/w/a.py"), *tool(START + MINUTE + 3, "Write", file_path="/w/b.py"),
            human(START + 2 * MINUTE, "Thanks")])
        [session] = read_sessions(self.root, START - DAY, START + DAY)[0]
        self.assertEqual([(turn.work["edited"], turn.work["plan"]) for turn in session.turns],
                         [([], False), (["/w/a.py", "/w/b.py"], True), ([], False)], "a message typed in plan mode plans its own round")
        self.assertEqual(Session.from_json(json.loads(json.dumps(session.to_json()))).turns[1].work["edited"], ["/w/a.py", "/w/b.py"])


class ModelNames(unittest.TestCase):
    def test_model_names_as_people_say_them(self):
        for name, label in (("claude-opus-5-5", "Opus 5.5"), ("us.anthropic.claude-opus-5-5", "Opus 5.5"), ("claude-sonnet-4-5-20250929", "Sonnet 4.5"),
                            ("claude-opus-4-1[1m]", "Opus 4.1"), ("claude-opus-4-20250514", "Opus 4"), ("claude-3-5-sonnet-20241022", "Sonnet 3.5"),
                            ("claude-haiku-5-5", "Haiku 5.5"), ("claude-fable-5-2", "Fable 5.2"), ("gpt-4o", "gpt-4o"), ("big", "big")):
            with self.subTest(name):
                self.assertEqual(model_label(name), label)


class Cache(SandboxCase):
    def read(self, *records, name="a"):
        write_log(self.root, name, records)
        return read_sessions(self.root, START - DAY, START + DAY)[0]

    def test_a_long_break_is_a_cold_restart_only_when_the_chat_was_sent_again(self):
        for minutes, read, written, expected in ((61, 10, 90, 1), (59, 10, 90, 0), (61, 90, 10, 0), (61, 0, 0, 0)):
            with self.subTest(minutes=minutes, read=read):
                later = START + minutes * MINUTE
                [session] = self.read(human(START, "Start"), request(START, written=90), human(later, "Go on"), request(later, read, written))
                self.assertEqual(session.cold_restarts, [session.turns[1].id] if expected else [])
                self.assertEqual(session.cold_details, [{"turn": session.turns[1].id, "gap": minutes * MINUTE, "tokens": written}] if expected else [])

    def test_each_cold_restart_keeps_its_break_and_the_tokens_read_again(self):
        first, second = START + 2 * 60 * MINUTE, START + 20 * 60 * MINUTE  # both inside the day read
        [session] = self.read(human(START, "Start"), request(START, written=50_000), human(first, "Go on"), request(first, 1_000, 120_000),
                              request(first + MINUTE, 121_000, 2_000), human(second, "And this"), request(second, 0, 130_000))
        self.assertEqual(session.cold_details, [{"turn": session.turns[1].id, "gap": 2 * 60 * MINUTE, "tokens": 120_000},
                                                {"turn": session.turns[2].id, "gap": 18 * 60 * MINUTE - MINUTE, "tokens": 130_000}])
        self.assertEqual(Session.from_json(json.loads(json.dumps(session.to_json()))).cold_details, session.cold_details)

    def test_claude_codes_own_error_messages_are_no_model_change(self):
        later = START + 90 * MINUTE
        error = record("assistant", later, isApiErrorMessage=True, message={"model": "<synthetic>", "usage": {"input_tokens": 0}, "content": []})
        [session] = self.read(human(START, "Start"), request(START, written=90, model="big"), human(later, "Go on"), error, request(later + 1, 0, 90, model="big"))
        self.assertEqual((session.cache_breaks, session.models, session.requests), ([], ["big"], 2))

    def test_waiting_for_a_slow_tool_or_shortening_the_chat_is_not_a_break(self):
        later = START + 90 * MINUTE
        [session] = self.read(human(START, "Start"), request(START, written=90), request(later, 0, 90), compaction(later, "manual"), human(later + 90 * MINUTE, "Go on"), request(later + 90 * MINUTE, 0, 50, model="other"))
        self.assertEqual((session.cold_restarts, session.cache_breaks, session.features), ([], [], ["/compact"]))

    def test_a_model_change_is_a_break_unless_claude_code_did_it(self):
        later = START + 90 * MINUTE
        for asked, expected in (({}, 1), ({"requestedModel": "small"}, 1), ({"requestedModel": "big"}, 0)):
            with self.subTest(asked):
                first = {"requestedModel": "big"} if asked else {}
                [session] = self.read(human(START, "Start"), request(START, written=90, model="big", **first), human(later, "Go on"), request(later, 0, 90, model="small", **asked))
                self.assertEqual([(found["before"], found["after"]) for found in session.cache_breaks], [("big", "small")] * expected)
                self.assertEqual(session.cold_restarts, [], "one cause for each problem")

    def test_the_rubric_for_a_model_change(self):
        """Each case of X3's rubric, as the logs show it. `asked` is the model the person asked for (requestedModel)."""
        def breaks(*records):
            [session] = self.read(*records)
            return [(found["before"], found["after"], found["tokens"]) for found in session.cache_breaks]

        opus, sonnet = {"model": "claude-opus-5-5", "requestedModel": "claude-opus-5-5"}, {"model": "claude-sonnet-5-5", "requestedModel": "claude-sonnet-5-5"}
        start = [human(START, "Start"), request(START, written=90_000, **opus)]
        self.assertEqual(breaks(*start, human(START + MINUTE, "Go on"), request(START + MINUTE, 0, 95_000, **sonnet)),
                         [("claude-opus-5-5", "claude-sonnet-5-5", 95_000)], "the person switched: counted, with the tokens written again")
        self.assertEqual(breaks(*start, human(START + MINUTE, "Go on"), request(START + MINUTE, 0, 95_000, model="claude-sonnet-5-5", requestedModel="claude-opus-5-5")),
                         [], "Claude Code fell back by itself: the person still asked for Opus")
        self.assertEqual(breaks(human(START, "Start"), request(START, written=90_000, model="claude-opus-5-5", requestedModel="opusplan"),
                                human(START + MINUTE, "Do it"), request(START + MINUTE, 0, 95_000, model="claude-sonnet-5-5", requestedModel="opusplan")),
                         [("claude-opus-5-5", "claude-sonnet-5-5", 95_000)], "opusplan switches by itself, but the person chose it: counted")
        self.assertEqual(breaks(human(START, "Start"), request(START, written=90_000, **sonnet)), [], "a model picked before the first reply")
        self.assertEqual(breaks(*start, compaction(START + MINUTE), human(START + MINUTE, "Go on"), request(START + MINUTE, 0, 40_000, **sonnet)),
                         [], "right after Claude shortened the chat, the cache is rebuilt anyway")
        self.assertEqual(breaks(*start, human(START + MINUTE, "Go on"), request(START + MINUTE, 90_000, 500, **sonnet)),
                         [], "the cache was read, not written: it cost nothing")
        self.assertEqual(breaks(*start, human(START + MINUTE, "Go on"), request(START + MINUTE, 0, 30_000, isSidechain=True, **sonnet),
                                request(START + 2 * MINUTE, 95_000, 1_000, **opus)), [], "a subagent on another model is its own chat")

    def test_the_instruction_files_each_chat_loaded(self):
        text = "# Rules\n- Keep replies short\n- keep replies short.\n" + "- Use pnpm, never npm\n" * 2 + "line\n" * 300
        loaded = lambda at, *files, **fields: record("attachment", at, **fields, attachment={"type": "instructions", "files": list(files), "changed": [], "removed": []})
        nested = record("attachment", START + 2, attachment={"type": "nested_memory", "path": "/w/app/api/CLAUDE.md", "displayPath": "CLAUDE.md",
                                                            "content": {"path": "/w/app/api/CLAUDE.md", "type": "Project", "content": "@AGENTS.md\n"}})
        [session] = self.read(
            loaded(START, {"path": "/w/app/CLAUDE.md", "type": "Project", "content": text}, {"path": "/m/MEMORY.md", "type": "AutoMem", "content": text}),
            human(START + 1, "Start"), nested, loaded(START + 3, {"path": "/w/x.md", "type": "Project", "content": "x"}, isSidechain=True),
            loaded(START + 4, {"path": "/w/app/CLAUDE.md", "type": "Project", "content": "- Use pnpm\n"}, {"path": 5, "content": None}, "bad"),
            human(START + 5, "More"), name="a")
        [older] = [found for found in self.read(human(START, "Old Claude Code"), name="b") if found.id == "b"]
        self.assertEqual(session.instructions, [{"path": "/w/app/CLAUDE.md", "type": "Project", "lines": 1, "chars": 11, "repeated": []},
                                                {"path": "/w/app/api/CLAUDE.md", "type": "Project", "lines": 1, "chars": 11, "repeated": []}],
                         "a file loaded again keeps its latest text; auto memory, subagents and broken entries are left out")
        self.assertIsNone(older.instructions, "a log with no record of what was loaded")
        saved = json.dumps(session.to_json())
        self.assertNotIn("pnpm", saved, "only sizes and a repeated rule are kept")
        self.assertEqual(Session.from_json(json.loads(saved)).instructions, session.instructions)
        from usage_coach.memory import InstructionWatch
        watch = InstructionWatch()
        watch.see(loaded(START, {"path": "/w/CLAUDE.md", "type": "Project", "content": text}))
        self.assertEqual(watch.files["/w/CLAUDE.md"]["repeated"], ["Keep replies short"])
        self.assertEqual((watch.files["/w/CLAUDE.md"]["lines"], watch.files["/w/CLAUDE.md"]["chars"]), (305, len(text)))

    def test_each_request_counts_once(self):
        old = [human(START - 2 * DAY, "Old"), request(START - 2 * DAY, 500, 500)]
        shared = [human(START, "Start"), request(START, 80, 10, 10, name="r1"), request(START + 1, 80, 10, 10, name="r1"), request(START + 2, 900, isSidechain=True),
                  record("assistant", START, requestId="r2", message={"model": "m", "usage": None}), record("assistant", START, requestId="r3", message={"model": "m", "usage": {"input_tokens": "5"}})]
        self.read(*old, *shared)
        time.sleep(0.02)
        first, copy = self.read(human(START + MINUTE, "Copy"), request(START, 80, 10, 10, name="r1"), request(START + MINUTE, 5, 5), name="b")
        self.assertEqual((first.requests, copy.requests), (2, 1))

    def test_a_run_saved_before_an_upgrade_still_loads(self):
        [session] = self.read(human(START, "Start"), request(START))
        saved = {**session.to_json(), "tokens_sent": 100, "tokens_cached": 80}
        self.assertEqual(Session.from_json(json.loads(json.dumps(saved))).to_json(), json.loads(json.dumps(session.to_json())), "fields since removed are left out")

    def test_models_and_changed_files_are_seen(self):
        records = [human(START - 2 * DAY, "Old"), request(START - 2 * DAY, model="too-old"), human(START, "Start"), request(START, model="claude-opus-5-5"), request(START + 1, model="helper", isSidechain=True),
                   record("assistant", START + 2, message={"model": "<synthetic>", "content": []}),
                   *tool(START, "Edit", file_path="a.py"), *tool(START, "Write", file_path="a.py"), *tool(START, "NotebookEdit", notebook_path="b.ipynb"), *tool(START, "Read", file_path="c.py"), *tool(START, "Write", file_path=None)]
        [session] = self.read(*records)
        self.assertEqual((session.models, session.files_changed), (["claude-opus-5-5"], 2))

    def test_top_models_are_known_in_every_spelling(self):
        for name, expected in (("claude-opus-5-5", True), ("us.anthropic.claude-opus-5-5", True), ("claude-opus-4-5@20251101", True), ("claude-3-opus-20240229", True), ("claude-opus-5-5[1m]", True),
                               ("Claude-Fable-5-2", True), ("claude-mythos-5-2", True), ("claude-sonnet-5-5", False), ("claude-haiku-5-5", False), ("my-octopus-model", False), ("", False)):
            self.assertEqual(is_top_model(name), expected, name)


class SetUp(SandboxCase):
    def setUp(self):
        super().setUp()
        self.claude, self.app = self.root / "claude", self.root / "app"
        (self.app / ".claude").mkdir(parents=True)
        self.claude.mkdir()
        self.projects = [{"folder": str(self.app), "name": "app"}]
        environment = mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(self.claude)})
        environment.start()
        self.addCleanup(environment.stop)

    def write(self, name, value):
        (self.root / name).write_text(value if isinstance(value, str) else json.dumps(value), encoding="utf-8")

    def test_servers_are_read_by_name_only_and_only_when_on(self):
        key = {"command": "x", "env": {"KEY": "hunter2"}}
        self.write("claude/.claude.json", {"mcpServers": {"mail": key, "off": key}, "projects": {str(self.app): {"mcpServers": {"my files": key}, "disabledMcpServers": ["off"], "enabledMcpjsonServers": ["team", "no"]}}})
        self.write("app/.mcp.json", {"mcpServers": {"team": key, "not-approved": key, "no": key}})
        self.write("app/.claude/settings.local.json", {"disabledMcpjsonServers": ["no"]})
        servers = read_setup(self.claude, self.projects, True).servers
        self.assertEqual([(server["name"], server["key"], server["where"]) for server in servers], [("mail", "mail", "all your projects"), ("my files", "my_files", "app"), ("team", "team", "app")])
        self.assertNotIn("hunter2", json.dumps(servers))
        self.assertEqual([server["name"] for server in read_setup(self.claude, self.projects, False).servers], ["my files", "team"], "a left out project may use the others")
        self.write("app/.claude/settings.json", {"enableAllProjectMcpServers": True})
        self.assertIn("not-approved", [server["name"] for server in read_setup(self.claude, self.projects, False).servers])
        for damaged in ("{", "[]", {"mcpServers": [], "projects": {str(self.app): None}}, {"projects": 5}):
            self.write("claude/.claude.json", damaged)
            self.assertNotIn("mail", [server["name"] for server in read_setup(self.claude, self.projects, True).servers])
        self.assertEqual(server_key("a.b__c"), "a_b")

    def test_memory_files_and_features_that_are_set_up(self):
        empty = read_setup(self.claude, self.projects, True)
        self.assertEqual((empty.features, empty.memory_files, "worktrees" in empty.applies), ([], [], False))
        self.write("claude/CLAUDE.md", "- Keep replies short\n* keep replies short.\n")
        self.write("app/CLAUDE.md", "x\n" * 201)
        self.write("app/.claude/settings.json", {"hooks": {"Stop": [{"hooks": []}]}, "permissions": {"allow": ["Bash(ls)"]}})
        self.write("app/.git", "gitdir: /work/main/.git/worktrees/app")
        (self.app / "CLAUDE.local.md").symlink_to(self.app / "CLAUDE.md")
        found = read_setup(self.claude, self.projects, True)
        self.assertEqual([(file["where"], file["lines"], file["repeated"], file["folder"]) for file in found.memory_files],
                         [("all your projects", 2, ["Keep replies short"], None), ("app", 201, [], str(self.app))], "a link is the same file")
        self.assertNotIn("x\nx", json.dumps(found.to_json()), "only sizes are kept, never the text")
        self.assertEqual((found.features, found.applies), (["CLAUDE.md", "hooks", "worktrees", "allow rules"], list(FEATURES)))
        self.assertEqual(Setup(**json.loads(json.dumps(found.to_json()))), found)

    def test_only_real_rules_count_as_repeated(self):
        text = "# Test the checkout page\n# Test the checkout page\n| a long table row |\n| a long table row |\n- Short\n- Short\n```\nnpm run test:unit\nnpm run test:unit\n```\n-----------------\n-----------------\n"
        self.assertEqual(repeated_lines(text), [])
        self.assertEqual(repeated_lines(text + "1. Always run the tests.\n- always run the tests\n"), ["Always run the tests."])

    def test_features_are_seen_in_the_logs(self):
        log = write_log(self.root / "logs", "a", [
            human(START, "Start", permissionMode="plan", entrypoint="sdk-cli"), *tool(START, "Agent", prompt="x", isolation="worktree"), *tool(START, "mcp__mail__send_it"),
            *tool(START, "Skill", skill="usage-coach:usage-coach"), *typed_skill(START, "usage-coach:usage-coach"), human(START - 40 * DAY, "Old"), compaction(START - 40 * DAY, "manual")])
        helper = log.with_suffix("") / "subagents" / "agent-1.jsonl"
        helper.parent.mkdir(parents=True)
        helper.write_text("\n".join(json.dumps(entry) for entry in tool(START, "mcp__files__read")), encoding="utf-8")
        [session] = read_sessions(self.root / "logs", START - DAY, START + DAY)[0]
        self.assertEqual((session.features, session.servers), (["headless runs", "plan mode", "worktrees"], ["files", "mail"]),
                         "running the coach is not using a skill, and a built-in subagent nobody asked for is Claude's own choice")
        write_log(self.root / "logs2", "a", [human(START, "Start"), *typed_skill(START, "release-notes")])
        self.assertEqual(read_sessions(self.root / "logs2", START - DAY, START + DAY)[0][0].features, ["skills"])
        write_log(self.root / "logs2", "a", [human(START, "Start"), *tool(START, "Skill", skill="pdf")])
        self.assertEqual(read_sessions(self.root / "logs2", START - DAY, START + DAY)[0][0].features, [],
                         "a skill Claude loaded by itself is decided later, from the setup: only the person's own skills count")


class Goals(unittest.TestCase):
    def test_next_month_follows_the_halfway_rule(self):
        for metric, value, previous, expected in (
            ("overlong", 21, None, "15% or less"), ("overlong", 9.9, None, "Keep it"), ("overlong", 18, None, "Under 10%"), ("memoryCoverage", 10, None, "100%"),
            ("overlong", 20, 15, "15% or less"),  # missed: the same target stays
            ("overlong", 40, 15, "15% or less"),  # it never gets easier
            ("overlong", 14, 15, "Under 10%"),  # met: a new target is set
            ("overlong", 10, 10, "Under 10%"),  # exactly 10% does not meet "under 10%"
            ("rating", 0.4, None, "Practicing"), ("rating", 0.5, None, "Practicing"), ("rating", 1.5, None, "Advanced"), ("rating", 1.6, None, "Keep it"),
            ("pastedProcedures", 10, None, "Keep it"), ("pastedProcedures", 22, None, "16% or less"), ("pastedProcedures", 40, None, "25% or less"),
            ("repeatedMistakes", 40, None, "25% or less"), ("repeatedMistakes", 20, None, "10% or less"),
            ("repeatedInstructions", 40, None, "25% or less"), ("repeatedInstructions", 20, None, "10% or less"),
            ("longLoops", 20, None, "11% or less"), ("longLoops", 12, None, "Under 3%"), ("longLoops", 2, None, "Keep it"),  # 2% of 50 is one task
            ("goalStated", 20, None, "45% or more"), ("goalStated", 65, None, "70% or more"),  # a percentage from Claude's review follows the same rule
            ("timeToResult", 120, None, "70 minutes or less"), ("timeToResult", 25, None, "Under 20 minutes"), ("timeToResult", 20, None, "Under 20 minutes"),
            ("correctionsPerSession", 1, None, "Keep it"), ("headlessRuns", 1, None, "4 runs or more"),
        ):
            with self.subTest(metric=metric, value=value, previous=previous):
                self.assertEqual(goal_for(METRIC[metric], value, 50, previous)["next"], expected)

    def test_power_features_move_one_whole_feature_at_a_time(self):
        for used, total, expected in ((6, 12, "67% or more"), (7, 12, "75% or more"), (8, 12, "75% or more"), (10, 12, "Keep it"), (6, 9, "78% or more"), (8, 10, "Keep it"),
                                       (2, 10, "50% or more"), (0, 10, "40% or more")):
            with self.subTest(used=used, total=total):
                self.assertEqual(goal_for(METRIC["powerFeatures"], used * 100 / total, total)["next"], expected)

    def test_what_is_judged_never_shows_an_exact_score(self):
        self.assertEqual([goal_for(METRIC["rating"], value, 9)["now"] for value in (0.2, 1.1, 1.9)], ["Basic", "Practicing", "Advanced"])
        self.assertEqual(goal_for(METRIC["pastedProcedures"], 22.2, 9)["now"], "22%", "a share of reviewed chats, like M4 and M5")
        self.assertEqual({name: METRIC[name].source for name in ("goalStated", "correctionsPerSession", "modelFit", "timeToResult")}, {
            "goalStated": "Claude's review of each chat", "correctionsPerSession": "Claude's review of each chat",
            "modelFit": "Claude's review of each chat, together with what your logs show", "timeToResult": "Counted exactly"})
        self.assertEqual(goal_for(METRIC["overlong"], 12.5, 50)["now"], "13%", "halves round up")
        self.assertEqual(goal_for(METRIC["checkedChanges"], 59.9, 50)["now"], "59%", "just below a target never looks like the target")
        self.assertEqual([goal_for(METRIC["secretFiles"], value, 5000)["now"] for value in (0.2, 0.04, 0.96, 1.4)], ["0.2%", "0.1%", "1%", "1%"],
                         "under 1% keeps one decimal, and a problem is never shown as 0%")
        self.assertEqual((goal_for(METRIC["longPastes"], 0.4, 1489)["now"], goal_for(METRIC["longPastes"], 0.4, 1489)["met"]), ("0.4%", True),
                         "never '1%' next to a target of 'Under 1%'")

    def test_early_stops_are_a_percentage_of_redirects(self):
        for value, total, now, next_month in ((0, 5, "0%", "25% or more"), (20, 10, "20%", "35% or more"), (40, 5, "40%", "50% or more"), (50, 6, "50%", "Keep it")):
            with self.subTest(value=value, total=total):
                goal = goal_for(METRIC["earlyStops"], value, total)
                self.assertEqual((goal["now"], goal["next"], goal["target"]), (now, next_month, "50% or more"))
        self.assertFalse(goal_for(METRIC["earlyStops"], 100, 4)["enough"])
        for value, expected in ((50, "Target met"), (45, "Improved"), (25, "No change yet"), (5, "Slipped")):
            self.assertEqual(progress_for(METRIC["earlyStops"], value, {"value": 20, "nextValue": 50})["status"], expected, value)
        self.assertEqual(progress_for(METRIC["earlyStops"], 60, {"value": 0, "nextValue": 50})["change"], "0% to 60%")

    def test_thin_evidence_gives_no_number_target_or_level(self):
        for metric in ("overlong", "rating", "longLoops", "goalStated", "timeToResult"):
            goal = goal_for(METRIC[metric], 1, 4)
            self.assertEqual((goal["enough"], goal["now"], goal["next"]), (False, "Not enough data yet", None))
            self.assertIsNone(level_for(METRIC[metric], 1, 4))
        self.assertTrue(goal_for(METRIC["memoryCoverage"], 100, 5)["met"])
        self.assertFalse(goal_for(METRIC["memoryCoverage"], 100, 4)["enough"], "CLAUDE.md coverage needs 5 project chats")
        for metric, value in (("overlong", 101), ("rating", 2.1), ("pastedProcedures", 101), ("longLoops", 101), ("overlong", -1), ("timeToResult", -1)):
            with self.subTest(metric), self.assertRaises(ValueError):
                goal_for(METRIC[metric], value, 9)

    def test_levels_change_on_their_thresholds(self):
        order = ["Basic", "Practicing", "Practicing", "Advanced"]
        for metric, values in (("rating", (0.5, 0.51, 1.5, 1.51)), ("overlong", (30.1, 30, 10, 9.9)), ("memoryCoverage", (49, 50, 99, 100))):
            self.assertEqual([level_for(METRIC[metric], value, 50)["name"] for value in values], order, metric)
        self.assertEqual([level_for(METRIC["rating"], value, 50)["closeTo"] for value in (0.4, 0.6, 1, 1.4, 1.6, 2)],
                         ["Practicing", "Basic", None, "Advanced", "Practicing", None])
        self.assertEqual([level_for(METRIC["overlong"], value, 50)["closeTo"] for value in (33, 20, 12, 8)], ["Practicing", None, "Advanced", "Practicing"])

    def test_every_metric_has_the_agreed_bands(self):
        # From docs/parameters-9-main-43-sub.md: each metric on both sides of each edge between its levels.
        cases = {
            "goalStated": ((39.9, "Basic"), (40, "Practicing"), (69.9, "Practicing"), (70, "Advanced")),
            "contextGiven": ((19.9, "Basic"), (20, "Practicing"), (49.9, "Practicing"), (50, "Advanced")),
            "definitionOfDone": ((19.9, "Basic"), (20, "Practicing"), (49.9, "Practicing"), (50, "Advanced")),
            "exampleShown": ((9.9, "Basic"), (10, "Practicing"), (29.9, "Practicing"), (30, "Advanced")),
            "bundledAsks": ((15.1, "Basic"), (15, "Practicing"), (5, "Practicing"), (4.9, "Advanced")),
            "longPastes": ((5.1, "Basic"), (5, "Practicing"), (1, "Practicing"), (0.9, "Advanced")),
            "correctionsPerSession": ((6.1, "Basic"), (6, "Practicing"), (3, "Practicing"), (2.9, "Advanced")),
            "longLoops": ((10.1, "Basic"), (10, "Practicing"), (3, "Practicing"), (2.9, "Advanced")),
            "earlyStops": ((24, "Basic"), (25, "Practicing"), (49, "Practicing"), (50, "Advanced")),
            "correctionQuality": ((39.9, "Basic"), (40, "Practicing"), (69.9, "Practicing"), (70, "Advanced")),
            "freshRestart": ((24.9, "Basic"), (25, "Practicing"), (49.9, "Practicing"), (50, "Advanced")),
            "planFirst": ((24.9, "Basic"), (25, "Practicing"), (49.9, "Practicing"), (50, "Advanced")),
            "changeSize": ((20.1, "Basic"), (20, "Practicing"), (5, "Practicing"), (4.9, "Advanced")),
            "checkedChanges": ((29.9, "Basic"), (30, "Practicing"), (59.9, "Practicing"), (60, "Advanced")),
            "endedGreen": ((59.9, "Basic"), (60, "Practicing"), (84.9, "Practicing"), (85, "Advanced")),
            "overlong": ((30.1, "Basic"), (30, "Practicing"), (10, "Practicing"), (9.9, "Advanced")),
            "coldRestarts": ((25.1, "Basic"), (25, "Practicing"), (5, "Practicing"), (4.9, "Advanced")),
            "cacheBreaks": ((10.1, "Basic"), (10, "Practicing"), (0.5, "Practicing"), (0, "Advanced")),
            "sideWork": ((9.9, "Basic"), (10, "Practicing"), (39.9, "Practicing"), (40, "Advanced")),
            "memoryCoverage": ((49, "Basic"), (50, "Practicing"), (99, "Practicing"), (100, "Advanced")),
            "memoryHealth": ((51, "Basic"), (50, "Practicing"), (0, "Advanced")),
            "repeatedInstructions": ((30.1, "Basic"), (30, "Practicing"), (10.1, "Practicing"), (10, "Advanced")),
            "repeatedMistakes": ((30.1, "Basic"), (30, "Practicing"), (10.1, "Practicing"), (10, "Advanced")),
            "powerFeatures": ((30, "Basic"), (40, "Practicing"), (77.8, "Practicing"), (80, "Advanced")),
            "pastedProcedures": ((30.1, "Basic"), (30, "Practicing"), (10.1, "Practicing"), (10, "Advanced")),
            "headlessRuns": ((0, "Basic"), (1, "Practicing"), (3, "Practicing"), (4, "Advanced")),
            "modelFit": ((30.1, "Basic"), (30, "Practicing"), (10, "Practicing"), (9.9, "Advanced")),
            "workCommitted": ((29.9, "Basic"), (30, "Practicing"), (59.9, "Practicing"), (60, "Advanced")),
            "timeToResult": ((45.1, "Basic"), (45, "Practicing"), (20, "Practicing"), (19.9, "Advanced")),
            "skipPermissions": ((1, "Basic"), (0, "Advanced")),
            "riskyRules": ((100, "Practicing"), (1, "Practicing"), (0, "Advanced")),
            "secretFiles": ((40, "Practicing"), (0, "Advanced")),
            "destructiveCommands": ((100, "Practicing"), (1, "Practicing"), (0, "Advanced")),
        }
        self.assertEqual(list(cases), [metric.id for metric in METRICS], "every metric of the main report, in order")
        dora_cases = {
            "deployFrequency": ((0.9, "Basic"), (1, "Practicing"), (7, "Practicing"), (7.1, "Advanced")),
            "leadTime": ((168.1, "Basic"), (168, "Practicing"), (24, "Practicing"), (23.9, "Advanced")),
            "changeFailure": ((30.1, "Basic"), (30, "Practicing"), (15.1, "Practicing"), (15, "Advanced")),
            "timeToRestore": ((24.1, "Basic"), (24, "Practicing"), (1, "Practicing"), (0.9, "Advanced")),
        }
        self.assertEqual(list(dora_cases), [metric.id for metric in DORA_METRICS], "the four DORA metrics, in order")
        cases.update(dora_cases)
        for metric, pairs in cases.items():
            for value, expected in pairs:
                with self.subTest(metric=metric, value=value):
                    level = level_for(METRIC[metric], value, 50)
                    self.assertEqual((level["name"], level["score"]), (expected, LEVELS.index(expected) + 1))
        self.assertEqual([metric.id for metric in METRICS if metric.practicing is None], ["skipPermissions"], "only this one has no middle band")

    def test_one_chat_is_never_a_habit_however_small_the_month(self):
        for total, loops, expected in ((6, 1, "Advanced"), (6, 2, "Basic"), (79, 1, "Advanced"), (79, 2, "Advanced"), (79, 3, "Practicing"),
                                       (79, 7, "Practicing"), (79, 8, "Basic")):  # 8 of 79 is 10.1%, over the 10% edge
            with self.subTest(total=total, loops=loops):
                self.assertEqual(level_for(METRIC["longLoops"], loops * 100 / total, total)["name"], expected)
        goal = goal_for(METRIC["longLoops"], 100 / 6, 6)
        self.assertEqual((goal["now"], goal["met"], goal["next"], goal["target"]), ("17%", True, "Keep it", "Under 3%"), "one task out of six is an accident")
        self.assertFalse(METRIC["overlong"].once, "only metrics that say so")

    def test_close_to_is_only_shown_where_one_step_can_change_the_level(self):
        self.assertEqual(level_for(METRIC["cacheBreaks"], 3, 50)["closeTo"], "Advanced")
        self.assertEqual(level_for(METRIC["cacheBreaks"], 12, 50)["closeTo"], "Practicing")
        self.assertEqual(level_for(METRIC["longLoops"], 12, 50)["closeTo"], "Practicing")
        for metric, value in (("cacheBreaks", 0), ("memoryCoverage", 100), ("secretFiles", 2), ("skipPermissions", 1),
                              ("destructiveCommands", 2), ("timeToResult", 21), ("correctionsPerSession", 1.6), ("deployFrequency", 6.9)):
            with self.subTest(metric=metric, value=value):
                self.assertIsNone(level_for(METRIC[metric], value, 50)["closeTo"])

    def test_a_card_is_the_average_of_its_metrics_rounded_down(self):
        card = Card("x", "X", "A question")

        def levels(*names):
            return [None if name is None else {"name": name, "score": LEVELS.index(name) + 1, "closeTo": None} for name in names]

        for names, expected in ((("Advanced", "Advanced", "Practicing"), "Practicing"), (("Advanced",) * 3, "Advanced"), (("Basic", "Advanced"), "Practicing"),
                                (("Basic", "Practicing"), "Basic"), (("Basic",), "Basic"), (("Advanced", None, None), "Advanced")):
            with self.subTest(names):
                shown = card_level(card, levels(*names))
                self.assertEqual((shown["level"], shown["status"], shown["counted"], shown["of"]),
                                 (expected, "level", sum(name is not None for name in names), len(names)))
        self.assertEqual(card_level(card, levels(None, None)),
                         {"id": "x", "name": "X", "question": "A question", "level": None, "status": "notEnough", "counted": 0, "of": 2})
        self.assertEqual((card_level(card, [])["status"], card_level(card, [])["level"]), ("notMeasured", None))

    def test_progress_compares_with_last_months_target(self):
        for metric, previous, cases in (
            ("overlong", {"value": 30, "nextValue": 20}, ((20, "Target met"), (24, "Improved"), (26, "No change yet"), (40, "Slipped"))),
            ("rating", {"value": 0.8, "nextValue": 2}, ((1.6, "Target met"), (1.2, "No change yet"), (0.3, "Slipped"))),
            ("pastedProcedures", {"value": 40, "nextValue": 25}, ((25, "Target met"), (32, "Improved"), (38, "No change yet"), (46, "Slipped"))),
            ("longLoops", {"value": 40, "nextValue": 25}, ((25, "Target met"), (32, "Improved"), (38, "No change yet"), (46, "Slipped"))),
            ("timeToResult", {"value": 60, "nextValue": 40}, ((40, "Target met"), (50, "Improved"), (60, "No change yet"), (70, "Slipped"))),
        ):
            for value, expected in cases:
                self.assertEqual(progress_for(METRIC[metric], value, previous)["status"], expected, (metric, value))
        shown = progress_for(METRIC["pastedProcedures"], 22, {"value": 40, "nextValue": 10})
        self.assertEqual((shown["change"], shown["target"]), ("40% to 22%", "10% or less"))
        shown = progress_for(METRIC["longLoops"], 32, {"value": 40, "nextValue": 25})
        self.assertEqual((shown["change"], shown["target"]), ("40% to 32%", "25% or less"))
        shown = progress_for(METRIC["timeToResult"], 50, {"value": 60, "nextValue": 40})
        self.assertEqual((shown["change"], shown["target"]), ("60 minutes to 50 minutes", "40 minutes or less"))
        for damaged in (None, {}, {"value": "52", "nextValue": 61}):
            self.assertIsNone(progress_for(METRIC["overlong"], 50, damaged))


REPEAT_KINDS = ("rule", "routine", "mistake")
OWN_SKILL = "release-notes"  # a skill the person wrote, set up in every sample month


def work_summary(**changes):
    """What WorkWatch.summary gives for a chat in which Claude did nothing, with `changes` on top."""
    return {"edited": [], "firstEditAt": None, "lastEditAt": None, "checks": [], "commits": [],
            "searches": 0, "destructive": [], "skillsRun": 0, "skillsUsed": [], **changes}


def make_session(name, ids, minutes=2, compactions=0, project="/work/app", pointed=True, work=None, files=True):
    """A chat with nothing to fix: its first request names a file, and a custom skill ran in it.
    `files`: Claude worked on files for every message, with no search before it opened one."""
    turns = [Turn(i, START, f"text {i}", active_ms=minutes * MINUTE, pointed=pointed, work={"files": files, "opened": files, "searchesFirst": 0}) for i in ids]
    session = Session(name, project, project.rsplit("/", 1)[1], turns, compactions, START)
    session.work = work_summary(skillsRun=1, skillsUsed=[OWN_SKILL]) if work is None else work
    return session


FIRST = "<first message>"


def reviews_for(chats, reviews):
    """The reviews by chat, with each `FIRST` turn set to the chat's first message."""
    def bind(chat, review):
        def first(entries):
            return [{**entry, "turn": chat.items[0].turn.id if entry["turn"] == FIRST else entry["turn"]} for entry in entries]
        return {**review, "tasks": first(review.get("tasks", [])), "styles": first(review.get("styles", []))}
    return {chat.key: bind(chat, review) for chat, review in zip(chats, reviews)}


def make_review(prompting=2, steering=2, about="Fix a bug", work="demanding", goal="yes", done="yes", example="none", restart="none", corrections=(), bundled=(),
                tasks=(), styles=(), **found):
    """A review with nothing to fix, unless told otherwise. `prompt=["t1"]` is a note about prompting on turn t1, `rule=[("t1", "Keep it short")]`
    a rule (or routine, or mistake), `corrections=[("t1", True)]` a clear correction on t1 and `bundled=["t1"]` a message with 3 or more asks
    (`bundled=[("t1", True)]`: Claude missed part of it).
    `goal` and `done` are the answers for the chat's first message as a task (`goal=None` or "none": it starts no task); `reviews_for`
    fills in its turn. `tasks=[("t5", False)]` adds later tasks, with no finish line, or `("t5", False, True)` with one.
    `example` ("yes" or "no") is a format or style ask on the first message; `styles=[("t5", False)]` adds later ones."""
    notes = [{"turn": turn, "topic": topic, "happened": f"{topic} at {turn}"} for topic, turns in found.items() if topic not in REPEAT_KINDS for turn in turns]
    asks = {name: value for name, value in (("restart", restart),) if value is not None}
    asked = ([(FIRST, example == "yes")] if example in ("yes", "no") else []) + list(styles)
    starts = ([(FIRST, goal == "yes", done == "yes")] if goal in ("yes", "no") else []) + [(*task, False)[:3] for task in tasks]
    return {"about": about, "prompting": prompting, "steering": steering, "work": work, "notes": notes, **asks,
            "tasks": [{"turn": turn, "goal": said, "done": finished} for turn, said, finished in starts],
            "styles": [{"turn": turn, "example": shown} for turn, shown in asked],
            "corrections": [{"turn": turn, "clear": clear} for turn, clear in corrections],
            "bundled": [{"turn": entry, "missed": False} if isinstance(entry, str) else {"turn": entry[0], "missed": entry[1]} for entry in bundled],
            **{kind: [{"turn": turn, "label": label} for turn, label in found.get(kind, [])] for kind in REPEAT_KINDS}}


class Numbers(unittest.TestCase):
    def setUp(self):
        self.sessions = [make_session(f"s{s}", [f"s{s}t{t}" for t in range(3)], compactions=int(s == 0)) for s in range(6)]
        self.chats = chats_from(self.sessions)

    def analyse(self, *reviews, projects=({"folder": "/work/app", "name": "app", "covered": True},), previous=None, **setup):
        setup = Setup(**{"features": list(FEATURES), "skills": [OWN_SKILL], **setup})
        reviews = [*reviews, *[make_review()] * (len(self.chats) - len(reviews))]
        analysis = analyse(self.chats, reviews_for(self.chats, reviews), list(projects), previous, setup)
        return analysis, {result.metric.id: result for result in analysis.results}

    def test_a_good_month_has_only_counted_problems(self):
        analysis, results = self.analyse()
        self.assertEqual([result.metric.id for result in analysis.ranked], ["overlong"])
        self.assertEqual(results["overlong"].goal["now"], "17%")
        self.assertEqual(results["overlong"].evidence[0].happened,
                         "This chat grew to 3 messages and held 1 task. Claude shortened it 1 time. A /clear when you start a new task keeps each chat small.")
        self.assertEqual((results["goalStated"].goal["now"], results["contextGiven"].goal["now"], results["headlessRuns"].goal["now"]), ("100%", "100%", "Not seen yet"))
        self.assertIsNone(results["headlessRuns"].level, "no headless run: the work may not need one, so no level")
        self.assertEqual(analysis.totals, {"sessions": 6, "messages": 18, "projects": 1, "activeMinutes": 36})

    def test_claude_md_coverage_counts_chats_in_projects(self):
        for session, project in zip(self.sessions, ["/work/app"] * 3 + ["/work/shop", "/work/done", "/home/me"]):
            session.project = project
        self.sessions[1].turns[0].at = START + MINUTE  # app's latest chat
        projects = [{"folder": "/work/app", "name": "app", "covered": False}, {"folder": "/work/shop", "name": "shop", "covered": False},
                    {"folder": "/work/done", "name": "done", "covered": True}]
        _, results = self.analyse(projects=projects)
        result = results["memoryCoverage"]
        self.assertEqual((result.goal["now"], result.level["name"]), ("20%", "Basic"), "1 of the 5 chats in projects; the chat in the home folder is left out")
        self.assertEqual(result.why, "4 of your 5 project chats ran in 2 projects with no CLAUDE.md. Each chat there starts without the project's folders, commands and rules.")
        self.assertEqual([(found.item.turn.id, found.cost) for found in result.evidence], [("s1t0", 3), ("s3t0", 1)], "most chats first, on the latest chat's first message")
        self.assertEqual(result.evidence[0].happened, "app: 3 chats and 9 messages in this period, with no CLAUDE.md. Run /init there, then trim it to what Claude gets wrong.")
        self.assertEqual(result.evidence[1].happened, "shop: 1 chat and 3 messages in this period, with no CLAUDE.md. Run /init there, then trim it to what Claude gets wrong.")

    def test_overlong_chats_show_their_tasks_and_size(self):
        first, other = self.sessions[0], self.sessions[1]
        first.auto_compactions, other.auto_compactions = 2, 1
        for index, turn in enumerate(first.turns):
            turn.at = START + index * MINUTE
        first.compactions = [{"at": first.turns[1].at + 1, "before": 370_000, "dropped": 330_000}, {"at": first.turns[2].at + 1, "before": 360_000, "dropped": 320_000}]
        many = make_review(tasks=[("s0t1", True), ("s0t2", True)])  # with the first message, 3 tasks
        with mock.patch("usage_coach.metrics.MANY_TASKS", 3):
            _, results = self.analyse(many)
        result = results["overlong"]
        self.assertEqual((result.goal["now"], result.why), ("33%", "Claude had to shorten 2 of your 6 chats by itself, 3 times in all, each time dropping most of "
                                                                  "what came before. 1 of them carried 3 or more tasks."))
        self.assertEqual([found.item.turn.id for found in result.evidence], ["s0t0", "s1t0"], "most shortenings first")
        self.assertEqual(result.evidence[0].happened, 'This chat grew to 3 messages and held 3 tasks. Claude shortened it 2 times, each time at about 365k '
                                                      'tokens, dropping about 325k of what came before; the first time was during task 2: "text s0t1". '
                                                      'A /clear when you start a new task keeps each chat small.')

    def test_the_report_has_nine_cards_with_their_levels(self):
        # Two vague corrections in every chat.
        analysis, results = self.analyse(*[make_review(steering=0, corrections=[(f"s{s}t1", False), (f"s{s}t2", False)]) for s in range(6)])
        cards = {card["name"]: card for card in analysis.cards}
        self.assertEqual(list(cards), list(GROUPS))
        # 2 corrections on every task (20 per 10 tasks), their quality and early stops (none, after 2-minute rounds) are Basic, long
        # loops Advanced. Every chat ends with its 2nd correction and another chat of the project starts at once, so each is a fresh
        # start: Advanced. (1 + 3 + 1 + 1 + 3) // 5 is Basic.
        self.assertEqual((cards["Steering"]["level"], cards["Steering"]["counted"], cards["Steering"]["of"]), ("Basic", 5, 5))
        self.assertEqual((cards["Safety"]["level"], cards["Prompting"]["level"]), ("Advanced", "Advanced"))
        self.assertNotIn("notMeasured", [card["status"] for card in analysis.cards], "every card has metrics now")
        self.assertEqual(cards["Results"]["status"], "notEnough", "no change was made")
        self.assertNotIn("Delivery (DORA)", cards, "DORA has its own command")
        for card in analysis.cards:
            scores = [results[metric.id].level["score"] for metric in METRICS if metric.group == card["name"] and results[metric.id].level]
            with self.subTest(card["name"]):
                self.assertEqual(card["counted"], len(scores))
                self.assertEqual(card["level"], LEVELS[sum(scores) // len(scores) - 1] if scores else None)

    def test_repeats_are_found_by_their_label(self):
        analysis, results = self.analyse(make_review(rule=[("s0t0", "Keep it short."), ("s0t1", "Only once")]), make_review(rule=[("s1t1", "keep it short")]),
                                         make_review(routine=[("s2t0", "Build and install")]))
        self.assertEqual(analysis.rules, ["Keep it short"])
        result = results["repeatedInstructions"]
        self.assertEqual((result.goal["now"], result.level["name"]), ("33%", "Basic"), "2 of the 6 reviewed chats")
        self.assertEqual(result.why, 'You typed 1 rule again in later chats, 2 times in all: "Keep it short" (2 chats). Save each once and you won\'t type it again.')
        self.assertEqual([found.item.turn.id for found in result.evidence], ["s0t0"], "one example for each rule, on its shortest message")
        self.assertEqual(result.evidence[0].happened, 'Keep it short: you asked for this in 2 chats in app, 2 times, such as "text s0t0". '
                                                      "Add it to app's CLAUDE.md, or to your personal one if it fits every project.")
        self.assertEqual((results["pastedProcedures"].goal["now"], results["pastedProcedures"].level["name"]), ("0%", "Advanced"),
                         "steps asked for in only one chat are not repeated")

    def test_repeated_steps_are_a_share_of_chats_with_one_example_per_routine(self):
        routine = "Commit, push and open the PR"
        analysis, results = self.analyse(make_review(routine=[("s0t0", routine), ("s0t2", routine)]), make_review(routine=[("s1t1", routine.upper())]),
                                         make_review(routine=[("s2t0", "Build and install")]), make_review(routine=[("s3t0", "Build and install")]),
                                         make_review(routine=[("s4t0", "Run the release")]))
        result = results["pastedProcedures"]
        self.assertEqual((result.goal["now"], result.level["name"], result.goal["target"]), ("67%", "Basic", "10% or less"),
                         "4 of the 6 reviewed chats; a routine in one chat only doesn't count")
        self.assertEqual(result.why, 'You asked for 2 sets of steps again in later chats, 5 times in all: "Commit, push and open the PR" (2 chats), '
                                     '"Build and install" (2 chats). Make each a skill and run it with one command.')
        self.assertEqual(len(result.evidence), 2, "one example for each routine, not one for each message")
        self.assertEqual(result.evidence[0].happened, 'Commit, push and open the PR: you asked for this in 2 chats in app, 3 times, such as "text s0t0". '
                                                      "Make it a skill in app's .claude/skills, or in ~/.claude/skills if it fits every project, and run it with /its-name.")
        self.sessions[3].project, self.sessions[3].name = "/work/shop", "shop"
        result = self.analyse(make_review(), make_review(), make_review(routine=[("s2t0", "Build and install")]), make_review(routine=[("s3t0", "Build and install")]),
                              projects=({"folder": "/work/app", "name": "app", "covered": True}, {"folder": "/work/shop", "name": "shop", "covered": True}))[1]["pastedProcedures"]
        self.assertEqual(result.evidence[0].happened, 'Build and install: you asked for this in 2 chats in app and shop, 2 times, such as "text s2t0". '
                                                      "Make it a skill in ~/.claude/skills, since it fits every project, and run it with /its-name.")
        self.assertEqual((result.goal["now"], result.level["name"]), ("33%", "Basic"))

    def test_repeated_steps_need_5_reviewed_chats(self):
        sessions = self.sessions[:4]
        chats = chats_from(sessions)
        reviews = [make_review(routine=[(f"s{s}t0", "Build")]) for s in range(4)]
        result = next(found for found in analyse(chats, reviews_for(chats, reviews), [], None, Setup()).results if found.metric.id == "pastedProcedures")
        self.assertFalse(result.goal["enough"])
        self.assertIsNone(result.level)

    def test_a_rule_from_several_projects_belongs_in_the_personal_claude_md(self):
        self.sessions[1].project, self.sessions[1].name = "/work/shop", "shop"
        self.sessions[2].project, self.sessions[2].name = "/home/me", "me"  # not a project
        self.sessions[0].turns[2].text = "keep it short please"
        reviews = [make_review(rule=[("s0t0", "Keep it short"), ("s0t2", "Keep it short")]), make_review(rule=[("s1t1", "keep it short.")]),
                   make_review(rule=[("s2t0", "No co-author tag"), ("s2t1", "Use the staging server")]), make_review(rule=[("s3t0", "No co-author tag")])]
        result = self.analyse(*reviews, projects=[{"folder": "/work/app", "name": "app", "covered": True}, {"folder": "/work/shop", "name": "shop", "covered": True}])[1]["repeatedInstructions"]
        self.assertEqual((result.goal["now"], result.level["name"]), ("67%", "Basic"), "4 of 6 chats; a rule from one chat is not repeated")
        self.assertEqual(result.why, 'You typed 2 rules again in later chats, 5 times in all: "Keep it short" (2 chats), "No co-author tag" (2 chats). '
                                     "Save each once and you won't type it again.")
        self.assertEqual(result.evidence[0].happened, 'Keep it short: you asked for this in 2 chats in app and shop, 3 times, such as "text s0t0". '
                                                      "Add it once to your personal ~/.claude/CLAUDE.md, since it fits every project.")
        self.assertIn("in me and app", result.evidence[1].happened)
        self.assertIn("personal ~/.claude/CLAUDE.md", result.evidence[1].happened, "a chat outside a project can't use a project's file")

    def test_what_touches_more_chats_comes_first(self):
        analysis, _ = self.analyse(*[make_review(goal="no", rule=[(f"s{s}t1", "Keep it short")] if s < 2 else []) for s in range(6)],
                                   projects=[{"folder": "/work/app", "name": "app", "covered": False}])
        self.assertEqual([result.metric.id for result in analysis.ranked], ["goalStated", "memoryCoverage", "repeatedInstructions", "overlong"])

    def test_safety_comes_first_and_in_a_fixed_order(self):
        self.sessions[1].secret_files = [{"turn": "s1t1", "happened": "opened", "file": ".env", "shown": ["API_KEY", "DB_PASSWORD"]},
                                         {"turn": "s1t2", "happened": "changed", "file": ".env", "shown": ["API_KEY"]},
                                         {"turn": "s1t2", "happened": "opened", "file": ".env.qa", "shown": ["DATABASE_URL"]}]
        self.sessions[3].secret_files = [{"turn": "s3t1", "happened": "opened", "file": ".env"}, {"turn": "s3t1", "happened": "opened", "file": ".env.qa", "shown": []}]
        self.sessions[2].unchecked_turns = ["s2t0"]
        rules = [{"rule": "Bash(*)", "file": "settings.json", "where": "all your projects", "tooWide": True}, {"rule": "Bash(npm test)", "file": "settings.local.json", "where": "app", "tooWide": False}]
        analysis, results = self.analyse(*[make_review(goal="no") for s in range(6)], rules=rules)
        self.assertEqual([result.metric.id for result in analysis.ranked], ["skipPermissions", "riskyRules", "secretFiles", "goalStated", "overlong"])
        self.assertEqual([results[name].goal["now"] for name in ("skipPermissions", "riskyRules", "secretFiles")], ["17%", "1 rule", "17%"])
        self.assertEqual([results[name].goal["next"] for name in ("skipPermissions", "riskyRules", "secretFiles")], ["0%", "0 rules", "0%"])
        self.assertTrue(results["riskyRules"].why.startswith("Bash(*) in settings.json in your own settings: Claude ran no commands there this month."))
        self.assertEqual(results["secretFiles"].why, "In 1 of 6 sessions, a key or password from a secret file went into the chat: API_KEY, DB_PASSWORD, "
                                                     "DATABASE_URL, from .env, .env.qa. Once in the chat, it is sent to the model and kept in the chat's log on your computer.")
        self.assertEqual([(found.item.turn.id, found.happened, found.cost) for found in results["secretFiles"].evidence],
                         [("s1t1", "Claude printed API_KEY, DB_PASSWORD from .env; wrote API_KEY into .env; printed DATABASE_URL from .env.qa.", 3)])
        self.assertEqual([found.item.turn.id for found in results["skipPermissions"].evidence], ["s2t0"])

    def test_safe_settings_need_nothing(self):
        for rules in ([], [{"rule": "Bash(ls)", "file": "settings.json", "where": "app", "tooWide": False}]):
            _, results = self.analyse(rules=rules)
            for name, now in (("skipPermissions", "0%"), ("riskyRules", "0 rules"), ("secretFiles", "0%")):
                self.assertEqual((results[name].goal["now"], results[name].goal["next"], results[name].why), (now, "Keep it", ""))

    def test_cache_problems_show_their_own_examples(self):
        self.sessions[1].cold_restarts = ["s1t1"]
        self.sessions[2].cache_breaks = [{"turn": "s2t2", "before": "big", "after": "small"}]
        analysis, results = self.analyse()
        self.assertEqual([(results[name].goal["now"], results[name].goal["next"]) for name in ("coldRestarts", "cacheBreaks")], [("17%", "11% or less"), ("17%", "8% or less")])
        self.assertEqual(results["cacheBreaks"].evidence[0].happened, "The model changed from big to small here, and Claude read the whole chat again. "
                                                                      "Pick the model when you start; for a quick job on another model, open a new chat.",
                         "older data has no tokens, and names that aren't Claude models are shown as written")
        self.assertEqual(results["coldRestarts"].evidence[0].item.turn.id, "s1t1")
        self.assertEqual(results["coldRestarts"].evidence[0].happened, "You went on after a break of more than an hour, so Claude had to read the whole chat "
                                                                       "again. For new work, start a new chat with a short summary; or /compact before you leave.",
                         "older data has no break or tokens")
        self.assertEqual(results["coldRestarts"].why, "You picked up 1 of your 6 chats after a break of more than an hour, 1 time in all. "
                                                      "Each time Claude read the whole chat again.")

    def test_cache_breaks_show_readable_models_and_the_tokens_costliest_first(self):
        self.sessions[1].cache_breaks = [{"turn": "s1t1", "before": "claude-opus-5-5", "after": "claude-sonnet-5-5", "tokens": 240_000},
                                         {"turn": "s1t2", "before": "claude-sonnet-5-5", "after": "us.anthropic.claude-opus-5-5", "tokens": 250_000}]
        self.sessions[3].cache_breaks = [{"turn": "s3t1", "before": "claude-opus-4-1[1m]", "after": "claude-haiku-5-5", "tokens": 9_000}]
        _, results = self.analyse()
        result = results["cacheBreaks"]
        self.assertEqual((result.goal["now"], result.level["name"]), ("33%", "Basic"))
        self.assertEqual(result.why, "You changed the model partway through 2 of your 6 chats, 3 times in all. "
                                     "Each time Claude read the whole chat again: about 499k tokens.")
        self.assertEqual([found.item.turn.id for found in result.evidence], ["s1t2", "s3t1", "s1t1"], "one for each chat first, costliest first")
        self.assertEqual(result.evidence[2].happened, "The model changed from Opus 5.5 to Sonnet 5.5 here, and Claude read the whole chat again: about 240k tokens. "
                                                      "Pick the model when you start; for a quick job on another model, open a new chat.")
        self.assertIn("from Opus 4.1 to Haiku 5.5 here", result.evidence[1].happened)

    def test_cold_restarts_show_the_break_and_the_tokens_costliest_first(self):
        hour = 60 * MINUTE
        self.sessions[1].cold_restarts = ["s1t1", "s1t2"]
        self.sessions[1].cold_details = [{"turn": "s1t1", "gap": 18 * hour, "tokens": 657_000}, {"turn": "s1t2", "gap": 90 * MINUTE, "tokens": 12_400}]
        self.sessions[2].cold_restarts = ["s2t1"]
        self.sessions[2].cold_details = [{"turn": "s2t1", "gap": 51 * hour, "tokens": 11_000_000}]
        _, results = self.analyse()
        result = results["coldRestarts"]
        self.assertEqual((result.goal["now"], result.level["name"]), ("33%", "Basic"))
        self.assertEqual(result.why, "You picked up 2 of your 6 chats after a break of more than an hour, 3 times in all. "
                                     "Each time Claude read the whole chat again: about 11.7M tokens.")
        self.assertEqual([(found.item.turn.id, found.cost) for found in result.evidence][:2], [("s2t1", 11_000_000), ("s1t1", 657_000)], "costliest first")
        self.assertEqual(result.evidence[0].happened, "You came back after 2 days, and Claude read the whole chat again: about 11.0M tokens. "
                                                      "For new work, start a new chat with a short summary; or /compact before you leave.")
        self.assertIn("You came back after 18 hours, and Claude read the whole chat again: about 657k tokens.", result.evidence[1].happened)
        self.assertIn("You came back after 2 hours, and Claude read the whole chat again: about 12k tokens.", result.evidence[2].happened)

    def test_claude_md_health_counts_the_chats_that_loaded_a_problem_file(self):
        home = os.path.expanduser("~")
        long = {"path": "/work/app/CLAUDE.md", "type": "Project", "lines": 250, "chars": 8000, "repeated": []}
        fine = {"path": "/work/app/api/CLAUDE.md", "type": "Project", "lines": 20, "chars": 900, "repeated": []}
        twice = {"path": f"{home}/.claude/CLAUDE.md", "type": "User", "lines": 9, "chars": 400, "repeated": ["Keep replies short"]}
        for session, files in zip(self.sessions, ([long], [long, fine], [fine], [twice], [], None)):
            session.instructions = files
        self.sessions[1].turns[0].at = START + MINUTE
        on_disk = [{"path": "/work/app/CLAUDE.md", "file": "CLAUDE.md", "where": "app", "folder": "/work/app", "lines": 250, "chars": 8000, "repeated": []},
                   {"path": "/work/other/CLAUDE.md", "file": "CLAUDE.md", "where": "other", "folder": "/work/other", "lines": 300, "chars": 9000, "repeated": []}]
        result = self.analyse(memory_files=on_disk)[1]["memoryHealth"]
        self.assertEqual((result.goal["now"], result.level["name"]), ("80%", "Basic"),
                         "4 of the 5 chats that loaded a file: the chat whose log says nothing was loaded is left out, the one with no record uses its project's file on disk")
        self.assertEqual(result.why, "4 of your 5 chats loaded a CLAUDE.md that is too long or repeats a rule: about 6k tokens of instructions in all.")
        self.assertEqual([(found.item.turn.id, found.cost) for found in result.evidence], [("s1t0", 6000), ("s3t0", 100)], "costliest first, on the latest chat that loaded it")
        self.assertEqual(result.evidence[0].happened, "CLAUDE.md in app has 250 lines (about 2k tokens), and was loaded in 3 chats. "
                                                      "Keep it under 200 lines; move steps into skills, or into .claude/rules with paths.")
        self.assertEqual(result.evidence[1].happened, '~/.claude/CLAUDE.md repeats "Keep replies short", and was loaded in 1 chat. Keep each rule once.')
        for session in self.sessions:
            session.instructions = [fine]
        self.assertEqual(_memory_health(self.sessions, Setup(), {})["memoryHealth"][1:4],
                         (0, SETUP_SHARE, "None of your 6 chats that loaded a CLAUDE.md loaded one that is too long or repeats a rule."))
        for session in self.sessions:
            session.instructions = []
        self.assertFalse(self.analyse(memory_files=on_disk)[1]["memoryHealth"].goal["enough"], "no chat loaded a file")

    def test_features_come_from_the_chats_and_the_setup(self):
        self.sessions[0].features, self.sessions[0].servers = ["plan mode", "subagents"], ["app_tool"]
        _, results = self.analyse(features=["hooks"])
        self.assertEqual((results["powerFeatures"].goal["now"], results["powerFeatures"].level["name"]), ("40%", "Practicing"),
                         "plan mode, skills (the person's own ran), hooks and subagents; claude -p run by Claude in a chat is A4's, not a headless session")
        self.assertIn("You chose 4 of the 10 features: plan mode, skills, hooks, subagents. Not used yet: CLAUDE.md, worktrees,",
                      results["powerFeatures"].why)
        self.sessions[0].servers = ["claude_ai_Mail"]
        self.assertEqual(self.analyse(features=["hooks"])[1]["powerFeatures"].goal["now"], "50%")

    def test_corrections_on_a_tasks_own_first_message_belong_to_no_task(self):
        loops = [make_review(steering=0, loop=[f"s{s}t2"], corrections=[(f"s{s}t{t}", True) for t in range(3)]) for s in range(5)]
        _, results = self.analyse(*loops)
        # 10 corrections over 6 tasks, 2 on each task: none is a long loop, whatever the review's loop notes say.
        self.assertEqual((results["correctionsPerSession"].goal["now"], results["correctionsPerSession"].evidence[0].happened),
                         ("17 per 10 tasks", 'You corrected Claude 2 times on this task: "text s0t1"; "text s0t2". About 4 minutes went on the rework.'))
        self.assertEqual((results["longLoops"].value, results["longLoops"].goal["now"]), (0, "0%"))

    def test_model_fit_needs_quick_and_simple_work_on_a_top_model_only(self):
        self.sessions = [make_session(f"s{s}", [f"s{s}t{t}" for t in range(3)]) for s in range(8)]
        for session in self.sessions:
            session.models = ["claude-opus-5-5"]
        self.chats = chats_from(self.sessions)
        simple = [make_review(work="simple")] * 8
        self.assertEqual(self.analyse(*simple)[1]["modelFit"].goal["now"], "100%")
        self.sessions[1].models = ["claude-sonnet-5-5"]
        self.sessions[2].models = ["claude-opus-5-5", "claude-sonnet-5-5"]
        self.sessions[3].models = []
        self.sessions[4].models = self.sessions[5].models = ["claude-sonnet-5-5"]
        self.sessions[6].files_changed = 3  # not short: left out of the count
        self.sessions[7].turns.append(Turn("fourth", START, "one more"))  # not short either
        self.chats = chats_from(self.sessions)
        result = self.analyse(*simple)[1]["modelFit"]
        self.assertEqual((result.goal["now"], result.level["name"], result.needs_work), ("17%", "Practicing", True), "1 of the 6 short sessions")
        self.sessions[1].models = ["claude-fable-5-2"]
        self.sessions[0].tokens, self.sessions[1].tokens = 400_000, 2_600_000
        analysis, results = self.analyse(*simple)
        self.assertEqual((results["modelFit"].goal["now"], results["modelFit"].goal["next"]), ("33%", "21% or less"))
        self.assertEqual(results["modelFit"].why,
                         "In 2 of your 6 quick chats, the work was simple, but a top model did it: about 3.0M tokens on Opus 5.5 and Fable 5.2. "
                         "The everyday model costs less per token and counts less against your plan's limits. Make it your default "
                         '("model": "sonnet" in ~/.claude/settings.json), and switch up with /model for hard work at the start of a chat, not partway.')
        self.assertEqual([found.happened for found in results["modelFit"].evidence], [
            '"text s1t0": quick and simple, done on Fable 5.2 with about 2.6M tokens. Start a chat like this on the everyday model: /model sonnet before your first message.',
            '"text s0t0": quick and simple, done on Opus 5.5 with about 400k tokens. Start a chat like this on the everyday model: /model sonnet before your first message.'],
            "most tokens first")
        self.assertIn("modelFit", [x.metric.id for x in analysis.ranked])
        self.assertEqual(self.analyse()[1]["modelFit"].goal["now"], "0%", "demanding work may use a top model")

    def test_a_quick_chat_is_new_and_short_in_work_too(self):
        self.sessions = [make_session(f"s{s}", [f"s{s}t0"]) for s in range(7)]
        for session in self.sessions:
            session.models, session.requests = ["claude-opus-5-5"], 5
        self.sessions[5].continued = True  # picks up earlier work: its model was picked long before, and the chat is large
        self.sessions[6].requests = 21  # one message, but Claude did a long piece of work
        self.chats = chats_from(self.sessions)
        result = self.analyse(*[make_review(work="simple")] * 7)[1]["modelFit"]
        self.assertEqual((result.goal["now"], len(result.evidence)), ("100%", 5), "only the 5 new chats with 20 model calls or fewer")
        self.sessions[4].requests = 20
        self.assertEqual(len(self.analyse(*[make_review(work="simple")] * 7)[1]["modelFit"].evidence), 5, "20 calls is still quick")

    def test_no_level_when_the_organisation_sets_the_model(self):
        for session in self.sessions:
            session.models = ["claude-opus-5-5"]
        result = self.analyse(*[make_review(work="simple")] * 6, model_by_org=True)[1]["modelFit"]
        self.assertEqual((result.goal["now"], result.level, result.evidence), ("Set by your organisation", None, []))

    def test_last_month_is_used(self):
        _, results = self.analyse(previous={"overlong": {"value": 40, "nextValue": 15}})
        self.assertEqual((results["overlong"].goal["next"], results["overlong"].progress["status"]), ("15% or less", "Improved"))


class PromptingCard(SandboxCase):
    """P2 Context given and P6 Long pastes: counted from the person's own messages."""

    def test_a_message_points_to_its_source_with_a_mention_a_link_or_a_path(self):
        for text in ("Fix @src/app.py", 'Read @"/Users/me/My Docs/plan"', "Use https://example.com/spec", "Look in /Users/me/project/api",
                     "Open ~/Downloads/data", "fix app.py please", "see src/app.js:10", "Summarise report.pdf", "@README.md first"):
            with self.subTest(text):
                self.assertTrue(points_to_source(text))
        for text in ("fix the bug", "and/or both", "PR/CI is red", "/clear", "</pasted_content>", "mail me@example", "1/2 done", "make it faster."):
            with self.subTest(text):
                self.assertFalse(points_to_source(text))

    def test_a_list_has_three_or_more_items_on_their_own_lines(self):
        for text in ("1. a\n2. b\n3. c", "intro\n  1) a\n  2) b\n  3) c", "- a\n* b\n• c", "1. a\n- b\n2. c and more"):
            with self.subTest(text):
                self.assertTrue(is_list(text))
        for text in ("1. a\n2. b", "do a, b and c", "1/2 done, 3/4 left, 5/6 next", "-a\n-b\n-c", "fix 1. then 2. then 3."):
            with self.subTest(text):
                self.assertFalse(is_list(text))

    def test_a_long_paste_is_two_pages_of_text(self):
        self.assertFalse(is_paste("x" * (PASTE_CHARACTERS - 1)))
        self.assertTrue(is_paste("x" * PASTE_CHARACTERS))
        self.assertFalse(is_paste("\n".join(["line"] * (PASTE_LINES - 1))))
        self.assertTrue(is_paste("\n".join(["line"] * PASTE_LINES)))

    def test_the_flags_come_from_the_whole_message_before_it_is_shortened(self):
        write_log(self.root, "a", [human(START, "Check @logs/app.log"), reply(START + MINUTE, "ok"),
                                   human(START + 2 * MINUTE, "here it is\n" + "error line\n" * PASTE_LINES), reply(START + 3 * MINUTE, "ok")])
        [session] = read_sessions(self.root, START - DAY, START + DAY)[0]
        self.assertEqual([(turn.pointed, turn.pasted) for turn in session.turns], [(True, False), (False, True)])
        self.assertEqual((session.turns[1].paste_chars, session.turns[1].paste_kind), (len(("here it is\n" + "error line\n" * PASTE_LINES).strip()), "document"), "measured on the message as typed")
        self.assertEqual(Session.from_json(json.loads(json.dumps(session.to_json()))).turns[1].pasted, True, "kept in the working file")
        old = session.to_json()
        for turn in old["turns"]:
            del turn["pointed"], turn["pasted"]
        self.assertFalse(Session.from_json(old).turns[0].pointed, "a working file from before has no flags")

    def results(self, sessions):
        chats = chats_from(sessions)
        analysis = analyse(chats, reviews_for(chats, [make_review()] * len(chats)), [], None, Setup(features=list(FEATURES), skills=[OWN_SKILL]))
        return {result.metric.id: result for result in analysis.results}

    def judged(self, sessions, reviews):
        chats = chats_from(sessions)
        analysis = analyse(chats, reviews_for(chats, reviews), [], None, Setup(features=list(FEATURES), skills=[OWN_SKILL]))
        return {result.metric.id: result for result in analysis.results}

    def test_context_given_counts_every_new_task_that_worked_on_files(self):
        sessions = [make_session(f"s{i}", [f"s{i}a", f"s{i}b", f"s{i}c"], pointed=i < 2) for i in range(9)]
        for session in sessions[2:4]:
            session.turns[2].pointed = True  # a later task that names its file counts too
        for session in sessions[7:]:
            session.turns[0].work = {"files": False, "opened": False, "searchesFirst": 0}  # a task with no file work is left out
        reviews = [make_review(tasks=[(f"s{i}c", False)] if 2 <= i < 4 else []) for i in range(9)]
        result = self.judged(sessions, reviews)["contextGiven"]
        self.assertEqual((round(result.value), result.goal["now"], result.level["name"]), (44, "44%", "Practicing"), "4 of 9 file tasks: s0a, s1a, s2c, s3c")
        self.assertEqual(result.goal["target"], "50% or more")
        self.assertEqual(sorted(found.item.turn.id for found in result.evidence), ["s2a", "s3a", "s4a", "s5a", "s6a"])
        self.assertEqual(result.why, "5 of the 9 tasks that worked on files didn't name the file or source.")

    def test_context_given_shows_the_searches_a_missing_file_cost(self):
        sessions = [make_session(f"s{i}", [f"s{i}a"], pointed=i >= 6) for i in range(11)]
        for i, session in enumerate(sessions):
            session.turns[0].work["searchesFirst"] = 6 if i < 6 else 1
        result = self.judged(sessions, [make_review()] * 11)["contextGiven"]
        self.assertEqual(result.why, "6 of the 11 tasks that worked on files didn't name the file or source. "
                                     "Without one, Claude ran 6.0 searches before it started, against 1.0 when you named it.")
        self.assertEqual({found.happened for found in result.evidence},
                         {"This request didn't name a file or source. Claude ran 6 searches before it found where to start."})

    def test_context_given_hides_the_cost_without_a_real_gap_or_enough_tasks(self):
        cases = {"no gap": (5, 2, 2), "fewer than 5 named": (4, 6, 1)}
        for name, (named, unnamed_searches, named_searches) in cases.items():
            with self.subTest(name):
                sessions = [make_session(f"s{i}", [f"s{i}a"], pointed=i < named) for i in range(11)]
                for i, session in enumerate(sessions):
                    session.turns[0].work["searchesFirst"] = named_searches if i < named else unnamed_searches
                result = self.judged(sessions, [make_review()] * 11)["contextGiven"]
                self.assertTrue(result.why)
                self.assertNotIn("searches before it started", result.why)
        sessions = [make_session(f"s{i}", [f"s{i}a"], pointed=False) for i in range(6)]
        result = self.judged(sessions, [make_review()] * 6)["contextGiven"]
        self.assertEqual({found.happened for found in result.evidence}, {"This request didn't name a file or source."}, "no search, no cost in the example")

    def test_long_pastes_show_what_they_cost_the_costliest_first(self):
        sessions = [make_session(f"s{i}", [f"s{i}t{t}" for t in range(10)]) for i in range(5)]
        for turn, chars, kind in ((sessions[0].turns[8], 8000, "log"), (sessions[1].turns[2], 4000, "document"), (sessions[2].turns[9], 12000, "code")):
            turn.pasted, turn.paste_chars, turn.paste_kind = True, chars, kind
        result = self.results(sessions)["longPastes"]
        self.assertEqual([(found.item.turn.id, found.happened) for found in result.evidence], [
            ("s1t2", "A long text (about 1,000 tokens) was pasted here, and Claude read it again with 7 later messages: about 7,000 tokens. "
                     "Next time, have a subagent read it and send back only the answer, or summarise it and go on in a fresh chat."),
            ("s0t8", "A long log (about 2,000 tokens) was pasted here, and Claude read it again with 1 later message: about 2,000 tokens. "
                     "Next time, point to the file with @ and ask for the part you need."),
            ("s2t9", "A long piece of code (about 3,000 tokens) was pasted here. Next time, point to the file with @ and ask for the part you need.")])
        self.assertEqual(result.why, "3 messages held a very long paste, which Claude reads again with every later message in the chat: about 9,000 tokens in all. "
                                     "Most of that comes from the cache, which costs less than new input, but it still fills the chat.")

    def test_a_long_paste_is_a_log_code_or_a_document(self):
        log = "\n".join(f"16:12:{i:02d} [INFO] step {i}" for i in range(30)) + "\nTraceback (most recent call last):\n  File \"a.py\", line 3, in x"
        java = "Exception in thread main\n" + "\n".join("    at com.app.Main.run(Main.java:12)" for _ in range(10))
        code = "import os\n\ndef main():\n    x = {\n        \"a\": 1,\n    }\n    return x\n\nclass A:\n    pass\n"
        data = "{\n" + "\n".join(f'  "key{i}": {i},' for i in range(20)) + "\n}"
        page = "Skip to main content\nE Filing\nCall us\nYour return is due on 31 July.\nFill in each field below.\n" * 5
        for text, kind in ((log, "log"), (java, "log"), (code, "code"), (data, "code"), (page, "document"), ("one line of prose " * 300, "document")):
            with self.subTest(kind=kind, start=text[:20]):
                self.assertEqual(paste_kind(text), kind)

    def test_long_pastes_are_counted_per_message(self):
        sessions = [make_session(f"s{i}", [f"s{i}t{t}" for t in range(10)]) for i in range(5)]
        sessions[0].turns[3].pasted = True
        result = self.results(sessions)["longPastes"]
        self.assertEqual((result.value, result.goal["now"], result.level["name"]), (2, "2%", "Practicing"))
        self.assertEqual(result.goal["target"], "Under 1%")
        self.assertEqual([found.item.turn.id for found in result.evidence], ["s0t3"])
        self.assertEqual(result.why, "1 message held a very long paste, which Claude reads again with every later message in the chat.",
                         "a paste from a working file saved before sizes were kept has no cost")
        sessions[0].turns[3].pasted = False
        self.assertEqual(self.results(sessions)["longPastes"].level["name"], "Advanced")

    def test_both_are_counted_exactly(self):
        for metric in ("contextGiven", "longPastes"):
            self.assertTrue(next(m for m in METRICS if m.id == metric).exact)


class PromptingJudged(unittest.TestCase):
    """P1, P3, P4 and P5: what Claude's review marked, added up in code."""

    def results(self, reviews, sessions=None, misunderstood=()):
        sessions = sessions or [make_session(f"s{i}", [f"s{i}a", f"s{i}b"]) for i in range(len(reviews))]
        chats = chats_from(sessions)
        analysis = analyse(chats, reviews_for(chats, reviews), [], None, Setup(features=list(FEATURES), skills=[OWN_SKILL]), misunderstood)
        return {result.metric.id: result for result in analysis.results}

    def test_goal_stated_is_the_share_of_first_requests_with_a_goal(self):
        result = self.results([make_review(goal="no")] * 4 + [make_review()] * 6)["goalStated"]
        self.assertEqual((result.value, result.goal["now"], result.level["name"], result.goal["target"]), (60, "60%", "Practicing", "70% or more"))
        self.assertEqual(sorted(found.item.turn.id for found in result.evidence), ["s0a", "s1a", "s2a", "s3a"], "the first message of each chat")
        self.assertEqual(result.why, "4 of the 10 tasks you started didn't say the outcome they were for.")
        self.assertFalse(result.metric.exact)

    def test_goal_stated_counts_only_chats_that_start_a_task(self):
        sessions = [make_session(f"s{i}", [f"s{i}a", f"s{i}b"]) for i in range(10)]
        sessions[8].continued = sessions[9].continued = True  # begun before the period, or resumed: no first request here
        reviews = [make_review(goal="no")] * 3 + [make_review(goal="none")] * 2 + [make_review()] * 3 + [make_review(goal="no")] * 2
        result = self.results(reviews, sessions)["goalStated"]
        self.assertEqual((result.value, result.goal["now"]), (50, "50%"), "3 of 6: a question, a continuation and a resumed chat are left out")
        self.assertEqual(sorted(found.item.turn.id for found in result.evidence), ["s0a", "s1a", "s2a"])

    def test_every_new_task_in_a_chat_counts_and_gets_its_own_corrections(self):
        long = make_session("long", [f"l{i}" for i in range(8)])
        resumed = make_session("resumed", ["r0", "r1", "r2"])
        resumed.continued = True
        others = [make_session(f"s{i}", [f"s{i}a"]) for i in range(3)]
        reviews = [make_review(goal="yes", tasks=[("l3", False), ("l6", True)], corrections=[("l1", True), ("l4", True), ("l5", False), ("l7", True)]),
                   make_review(goal="no", tasks=[("r2", False)], corrections=[("r1", True)]),
                   *[make_review(goal="no")] * 3]
        result = self.results(reviews, [long, resumed, *others])["goalStated"]
        self.assertEqual((round(result.value, 1), result.goal["now"]), (28.6, "29%"), "2 of 7: three tasks in one chat, and the resumed chat's first message is left out")
        found = {item.item.turn.id: item.happened for item in result.evidence}
        self.assertEqual(set(found), {"l3", "r2", "s0a", "s1a", "s2a"})
        self.assertTrue(found["l3"].endswith("You then corrected Claude 2 times on this task."), "l4 and l5 follow task l3; l7 belongs to task l6")
        self.assertFalse(found["r2"].endswith("on this task."), "r1 came before task r2 started")

    def test_too_few_chats_that_start_a_task_give_no_number(self):
        result = self.results([make_review(goal="none")] * 8 + [make_review(goal="no")] * 4)["goalStated"]
        self.assertEqual(result.goal["now"], "Not enough data yet")

    def test_a_missing_goal_shows_what_it_cost_in_corrections(self):
        sessions = [make_session(f"s{i}", [f"s{i}a", f"s{i}b", f"s{i}c"]) for i in range(10)]
        reviews = [make_review(goal="no", corrections=[(f"s{i}b", True), (f"s{i}c", False)]) for i in range(5)] + [make_review(corrections=[("s5b", True)])] + [make_review()] * 4
        result = self.results(reviews, sessions)["goalStated"]
        self.assertEqual(result.why, "5 of the 10 tasks you started didn't say the outcome they were for. "
                                     "Those tasks needed 2.0 corrections each on average, against 0.2 when you said the goal.")
        self.assertTrue(all(found.happened.endswith("You then corrected Claude 2 times on this task.") for found in result.evidence))

    def test_the_cost_is_left_out_without_enough_chats_or_a_real_gap(self):
        sessions = [make_session(f"s{i}", [f"s{i}a", f"s{i}b"]) for i in range(10)]
        cases = {
            "fewer than 5 with a goal": [make_review(goal="no", corrections=[(f"s{i}b", True)]) for i in range(6)] + [make_review()] * 4,
            "no more corrections without a goal": [make_review(goal="no")] * 5 + [make_review(corrections=[(f"s{i}b", True)]) for i in range(5, 10)],
        }
        for name, reviews in cases.items():
            with self.subTest(name):
                result = self.results(reviews, sessions)["goalStated"]
                self.assertNotIn("corrections each", result.why)

    def test_a_chat_without_corrections_gives_the_plain_example(self):
        result = self.results([make_review(goal="no")] * 5 + [make_review()] * 5)["goalStated"]
        self.assertEqual({found.happened for found in result.evidence}, {"This request started a task without saying the outcome it was for."})

    def test_the_cost_needs_a_gap_of_at_least_a_fifth_of_a_correction(self):
        sessions = [make_session(f"s{i}", [f"s{i}a", f"s{i}b"]) for i in range(20)]
        # 10 tasks without a goal, then 10 with one: how many of each needed one correction.
        for without, with_goal, shown in ((6, 5, False), (6, 4, True), (3, 1, True), (4, 4, False)):
            with self.subTest(without=without, with_goal=with_goal):
                reviews = [make_review(goal="no", corrections=[(f"s{i}b", True)] if i < without else []) for i in range(10)] + \
                          [make_review(corrections=[(f"s{i}b", True)] if i < 10 + with_goal else []) for i in range(10, 20)]
                self.assertEqual("corrections each" in self.results(reviews, sessions)["goalStated"].why, shown)

    def test_the_goal_examples_start_with_the_most_corrections_then_what_insights_noted(self):
        sessions = [make_session(f"s{i}", [f"s{i}a", f"s{i}b", f"s{i}c"]) for i in range(5)]
        for i, session in enumerate(sessions):  # s4 is the newest
            for turn in session.turns:
                turn.at += i * MINUTE
        corrections = {0: [("s0b", True), ("s0c", True)], 1: [("s1b", True)]}
        reviews = [make_review(goal="no", corrections=corrections.get(i, [])) for i in range(5)]

        def order(result):
            return [found.item.turn.id for found in result.evidence]

        alone, noted = self.results(reviews, sessions)["goalStated"], self.results(reviews, sessions, {"s1", "s2"})["goalStated"]
        self.assertEqual(order(alone), ["s0a", "s1a", "s4a", "s3a", "s2a"])
        self.assertEqual(order(noted), ["s0a", "s1a", "s2a", "s4a", "s3a"], "/insights decides only between tasks with as many corrections")
        self.assertEqual((alone.value, alone.level, alone.goal, alone.why, alone.priority), (noted.value, noted.level, noted.goal, noted.why, noted.priority))

    def test_requests_that_are_only_git_steps_need_no_goal(self):
        sessions = [make_session(f"s{i}", [f"s{i}a", f"s{i}b", f"s{i}c"]) for i in range(8)]
        for session in sessions[:2]:
            session.turns[1].text = "Commit and push"
        reviews = [make_review(goal="no", tasks=[(f"s{i}b", False)], corrections=[(f"s{i}c", True)]) for i in range(2)] + [make_review(goal="no")] * 2 + [make_review()] * 4
        results = self.results(reviews, sessions)
        self.assertEqual((results["goalStated"].goal["now"], len(results["goalStated"].evidence)), ("50%", 4), "4 of 8, not 4 of 10")
        self.assertEqual({found.happened for found in results["goalStated"].evidence}, {"This request started a task without saying the outcome it was for."},
                         "the correction belongs to the git request, not to the task before it")
        self.assertEqual(results["correctionsPerSession"].goal["now"], "2 per 10 tasks", "the other metrics still count all 10 tasks")

    def test_git_only_requests_are_told_apart_from_work(self):
        for text in ("Commit and push", "Yes, commit and push.", "can you rebase and update the PR", "Let\u2019s create a new branch and then commit this",
                     "commit without the co-author line, then raise a PR to upstream", "push it to feature/login", "Rebase on `main` and resolve the conflicts",
                     "squash the last 3 commits", "commit the changes and update https://github.com/acme/shop/pull/12"):
            with self.subTest(git=text):
                self.assertTrue(is_git_only(text))
        for text in ("fix the login bug and push", "merge the two dashboards", "merge these", "commit P1 and start P2", "review the PR",
                     "write a commit message guide for new joiners", "commit and push so the reviewer can start", "haz commit y push", "ok", "", "...", "\u30b3\u30df\u30c3\u30c8\u3057\u3066 push"):
            with self.subTest(work=text):
                self.assertFalse(is_git_only(text))

    def test_definition_of_done_counts_every_new_task_and_its_cost(self):
        sessions = [make_session(f"s{i}", [f"s{i}a", f"s{i}b", f"s{i}c"]) for i in range(6)]
        # Six chats each start a task with a finish line, then a second without one that is corrected once.
        reviews = [make_review(done="yes", tasks=[(f"s{i}b", True, False)], corrections=[(f"s{i}c", True)]) for i in range(6)]
        result = self.results(reviews, sessions)["definitionOfDone"]
        self.assertEqual((result.value, result.goal["now"], result.level["name"]), (50, "50%", "Advanced"), "6 of 12 tasks")
        reviews = [make_review(done="no", tasks=[(f"s{i}b", True, False)], corrections=[(f"s{i}c", True)]) for i in range(5)] + \
                  [make_review(done="yes", tasks=[(f"s{i}b", True, True)]) for i in range(5, 6)]
        result = self.results(reviews, sessions)["definitionOfDone"]
        self.assertEqual(round(result.value), 17, "2 of 12 tasks")
        self.assertEqual(sorted(found.item.turn.id for found in result.evidence), sorted([f"s{i}a" for i in range(5)] + [f"s{i}b" for i in range(5)]))
        found = {item.item.turn.id: item.happened for item in result.evidence}
        self.assertEqual(found["s0b"], "This request didn't say how to tell the task was done. You then corrected Claude 1 time on this task.")
        self.assertEqual(found["s0a"], "This request didn't say how to tell the task was done.", "the correction came after the next task started")
        self.assertEqual(result.why, "10 of the 12 tasks you started didn't say how to check the result.", "only 2 tasks with a finish line: no cost line")

    def test_definition_of_done_shows_what_a_missing_finish_line_cost(self):
        sessions = [make_session(f"s{i}", [f"s{i}a", f"s{i}b"]) for i in range(11)]
        reviews = [make_review(done="no", corrections=[(f"s{i}b", True)]) for i in range(6)] + [make_review(done="yes")] * 5
        result = self.results(reviews, sessions)["definitionOfDone"]
        self.assertEqual(result.why, "6 of the 11 tasks you started didn't say how to check the result. "
                                     "Those tasks needed 1.0 corrections each on average, against 0.0 when you said how to check.")

    def test_definition_of_done_counts_only_chats_that_were_asked(self):
        reviews = [make_review(done="no")] * 4 + [make_review(goal=None)] * 2 + [make_review()] * 4
        result = self.results(reviews)["definitionOfDone"]
        self.assertEqual((result.value, result.goal["now"], result.level["name"]), (50, "50%", "Advanced"), "4 of the 8 chats that were asked")

    def test_example_shown_leaves_out_chats_that_asked_for_no_format(self):
        reviews = [make_review(example="no")] * 2 + [make_review(example="yes")] * 3 + [make_review()] * 5
        result = self.results(reviews)["exampleShown"]
        self.assertEqual((result.value, result.level["name"]), (60, "Advanced"))
        thin = self.results([make_review(example="yes")] * 2 + [make_review()] * 8)["exampleShown"]
        self.assertEqual((thin.goal["now"], thin.level), ("Not enough data yet", None), "2 chats with a format request are too few")

    def test_example_shown_counts_each_format_ask_and_quotes_it(self):
        sessions = [make_session(f"s{i}", [f"s{i}a", f"s{i}b", f"s{i}c", f"s{i}d"]) for i in range(3)]
        # Chat 0 asks for a format twice: at b without an example, corrected at c, then at d with one.
        reviews = [make_review(styles=[("s0b", False), ("s0d", True)], corrections=[("s0c", True)]),
                   make_review(styles=[("s1b", False)], tasks=[("s1c", True)], corrections=[("s1d", False)]),
                   make_review(styles=[("s2b", False), ("s2c", False)])]
        result = self.results(reviews, sessions)["exampleShown"]
        self.assertEqual((result.value, result.goal["now"]), (20, "20%"), "1 of 5 format asks")
        found = {item.item.turn.id: item.happened for item in result.evidence}
        self.assertEqual(set(found), {"s0b", "s1b", "s2b", "s2c"}, "the format ask itself, not the chat's first message")
        self.assertEqual(found["s0b"], "This asked for a format or style without an example to follow. You then corrected Claude 1 time on it.")
        self.assertEqual(found["s1b"], "This asked for a format or style without an example to follow.", "the correction belongs to the task that started after it")
        self.assertEqual(result.why, "4 of the 5 format or style requests didn't point to an example to follow.")

    def test_example_shown_shows_what_a_missing_example_cost(self):
        sessions = [make_session(f"s{i}", [f"s{i}a", f"s{i}b"]) for i in range(18)]
        reviews = [make_review(example="no", corrections=[(f"s{i}b", True)]) for i in range(13)] + [make_review(example="yes")] * 5
        result = self.results(reviews, sessions)["exampleShown"]
        self.assertEqual(result.why, "13 of the 18 format or style requests didn't point to an example to follow. "
                                     "Those needed 1.0 corrections each on average, against 0.0 when you gave an example.")

    def test_bundled_asks_are_a_share_of_the_messages_that_ask_for_work(self):
        # Every chat's first message starts a task: 10 work requests, plus s1b, which is bundled but starts no task.
        reviews = [make_review(bundled=[("s0a", True)]), make_review(bundled=["s1b"])] + [make_review()] * 8
        result = self.results(reviews)["bundledAsks"]
        self.assertEqual((round(result.value, 1), result.goal["now"], result.level["name"], result.goal["target"]), (18.2, "18%", "Basic", "Under 5%"),
                         "2 of 11: replies such as the second message of each chat are not in the divisor")
        found = {item.item.turn.id: item.happened for item in result.evidence}
        self.assertEqual(found, {"s0a": "This message asked for 3 or more unrelated things at once. Claude skipped or half-did one of them.",
                                 "s1b": "This message asked for 3 or more unrelated things at once."})
        self.assertEqual(result.why, "2 of the 11 messages that asked for work bundled 3 or more unrelated things. In 1 of them, Claude skipped or half-did one of the asks.")
        self.assertEqual(self.results([make_review()] * 10)["bundledAsks"].level["name"], "Advanced")

    def test_a_list_is_never_a_bundle(self):
        sessions = [make_session(f"s{i}", [f"s{i}a", f"s{i}b"]) for i in range(10)]
        sessions[0].turns[0].text = "Please:\n1. fix the label bug\n2. add dark mode\n3. write the release notes"
        sessions[1].turns[0].text = "- fix the label\n- add dark mode\n* write notes"
        sessions[2].turns[0].text = "fix the label bug, add a dark mode and write the release notes"
        reviews = [make_review(bundled=[f"s{i}a"]) for i in range(3)] + [make_review()] * 7
        result = self.results(reviews, sessions)["bundledAsks"]
        self.assertEqual([found.item.turn.id for found in result.evidence], ["s2a"], "the two lists are left out, whatever the review said")


class PlanningCard(unittest.TestCase):
    """C1 to C6: counted from what Claude did in each chat."""

    def results(self, works):
        sessions = [make_session(f"s{i}", [f"s{i}a", f"s{i}b"], work=work_summary(**work)) for i, work in enumerate(works)]
        for session in sessions:
            session.turns[1].at = START + 10 * MINUTE
        chats = chats_from(sessions)
        analysis = analyse(chats, reviews_for(chats, [make_review()] * len(chats)), [], None, Setup(features=list(FEATURES), skills=[OWN_SKILL]))
        return {result.metric.id: result for result in analysis.results}

    @staticmethod
    def edits(count, **more):
        files = [f"/w/f{i}.py" for i in range(count)]
        return {"edited": files, "firstEditAt": START + MINUTE, "lastEditAt": START + 20 * MINUTE, **more}

    @staticmethod
    def planned(rounds, review=None):
        """A chat whose rounds changed files: each round is (number of files, plan mode on before its first change), optionally
        followed by when a check ran ("after" or "before" the round's last change, "red" for a failing one after it, or None) and
        the files' extension (".py" by default). Files are named by round, so no two rounds change the same file."""
        return rounds, review or make_review()

    def plan_results(self, *chats, metric="planFirst"):
        sessions = []
        for index, (rounds, _) in enumerate(chats):
            session = make_session(f"s{index}", [f"s{index}{letter}" for letter in "abcd"[:len(rounds)]])
            for number, (turn, (files, plan, *more)) in enumerate(zip(session.turns, rounds)):
                check, extension = (more + [None, ".py"][len(more):])[:2]
                changed_at = START + number * MINUTE + 1 if files and extension == ".py" else None
                turn.work = {"files": bool(files), "opened": bool(files), "searchesFirst": 0, "edited": [f"/w/r{number}f{i}{extension}" for i in range(files)],
                             "plan": plan, "codeChangedAt": changed_at,
                             "checks": {"after": [{"at": START + number * MINUTE + 2, "passed": True}],
                                        "before": [{"at": START + number * MINUTE, "passed": True}],
                                        "red": [{"at": START + number * MINUTE + 2, "passed": False, "says": "1 failed, 42 passed"}]}.get(check, [])}
            sessions.append(session)
        chats_ = chats_from(sessions)
        analysis = analyse(chats_, reviews_for(chats_, [review for _, review in chats]), [], None, Setup(features=list(FEATURES), skills=[OWN_SKILL]))
        return {result.metric.id: result for result in analysis.results}[metric]

    def test_plan_before_big_changes_is_counted_per_task(self):
        result = self.plan_results(
            self.planned([(4, False)]),  # changed at once
            self.planned([(0, False), (4, False)]),  # talked first: planned
            self.planned([(5, True)]),  # plan mode: planned
            self.planned([(2, False), (2, False)]),  # 4 files over two rounds, changed at once
            self.planned([(3, False)]),  # too small
            self.planned([(2, False), (0, False), (2, False)], make_review(tasks=[("s5c", True)])),  # two tasks of 2 files each
            self.planned([(6, False), (0, False)], make_review(corrections=[("s6b", True)])))  # changed at once, then corrected
        self.assertEqual((result.value, result.goal["now"], result.level["name"]), (40, "40%", "Practicing"))
        self.assertEqual(result.why, "In 3 of the 5 tasks that changed 4 or more files, Claude began changing them at once, with no plan to look at first.")
        self.assertEqual([found.item.turn.id for found in result.evidence][0], "s6a", "most files first")
        self.assertEqual(sorted(found.item.turn.id for found in result.evidence), ["s0a", "s3a", "s6a"])
        self.assertEqual(result.evidence[0].happened, "This task changed 6 files, and Claude began changing them at once, with no plan to look at first. "
                                                      "You then corrected Claude 1 time on this task.")
        self.assertEqual(result.metric.source, "Claude's review of each chat, together with what your logs show")

    def test_plan_before_big_changes_compares_corrections_with_enough_on_each_side(self):
        planned = [self.planned([(0, False), (4, False)])] * 5
        at_once = [self.planned([(4, False), (0, False)], make_review(corrections=[(f"s{i}b", True)])) for i in range(5, 11)]
        result = self.plan_results(*planned, *at_once)
        self.assertTrue(result.why.endswith(" Those needed 1.0 corrections each on average, against 0.0 when you saw a plan first."), result.why)
        result = self.plan_results(*planned[:4], self.planned([(1, False)]), *at_once)
        self.assertNotIn("on average", result.why, "4 planned tasks are too few to compare")

    def test_plan_before_big_changes_needs_5_big_tasks(self):
        result = self.plan_results(*[self.planned([(4, False)])] * 4, self.planned([(1, False)]))
        self.assertEqual((result.value, result.level), (0, None))

    def test_change_size_is_counted_per_task(self):
        def size(*chats):
            return self.plan_results(*chats, metric="changeSize")

        result = size(
            self.planned([(15, False)]),  # large
            self.planned([(8, False), (0, False), (8, False)]),  # one task, 16 files over two rounds: large
            self.planned([(10, False), (10, False)], make_review(tasks=[("s2b", True)], corrections=[("s2b", False)])),  # two tasks of 10
            self.planned([(14, False)]),
            self.planned([(0, False)]),  # changed nothing: not counted
            self.planned([(20, False), (0, False)], make_review(corrections=[("s5b", True)])),  # large, then corrected
            *[self.planned([(1, False)])] * 4)
        self.assertEqual((result.value, result.goal["now"], result.level["name"]), (30, "30%", "Basic"))
        self.assertEqual(result.why, "In 3 of the 10 tasks that changed files, Claude changed 15 or more files in one go, which is hard to check.")
        self.assertEqual([found.item.turn.id for found in result.evidence], ["s5a", "s1a", "s0a"], "most files first")
        self.assertEqual(result.evidence[0].happened, "This task changed 20 files in one go, which is hard to check. You then corrected Claude 1 time on this task.")
        self.assertEqual(result.evidence[2].happened, "This task changed 15 files in one go, which is hard to check.")
        self.assertEqual(result.metric.source, "Claude's review of each chat, together with what your logs show")

    def test_change_size_bands_and_minimum(self):
        def size(*chats):
            return self.plan_results(*chats, metric="changeSize")

        one_in_twenty = size(self.planned([(15, False)]), *[self.planned([(1, False)])] * 19)
        self.assertEqual((one_in_twenty.value, one_in_twenty.level["name"]), (5, "Practicing"))
        one_in_twenty_one = size(self.planned([(15, False)]), *[self.planned([(1, False)])] * 20)
        self.assertEqual(one_in_twenty_one.level["name"], "Advanced", "4.8% is under 5%")
        too_few = size(*[self.planned([(15, False)])] * 4, self.planned([(0, False)]))
        self.assertEqual((too_few.value, too_few.level), (100, None), "4 tasks that changed files are too few")

    def test_checked_changes_are_counted_per_task_on_code(self):
        def checks(*chats):
            return self.plan_results(*chats, metric="checkedChanges")

        result = checks(
            self.planned([(2, False, "after")]),  # checked
            self.planned([(1, False, "before")]),  # the check ran before the change, so it checked nothing
            self.planned([(1, False), (0, False, "after")]),  # checked in a later message of the same task
            self.planned([(1, False), (1, False, "after")], make_review(tasks=[("s3b", True)])),  # two tasks: only the second checked
            self.planned([(3, False, None, ".md")]),  # docs only: not counted
            self.planned([(4, False), (0, False)], make_review(corrections=[("s5b", True)])),  # unchecked, then corrected
            self.planned([(1, False, "after")]))
        self.assertEqual((round(result.value, 1), result.goal["now"], result.level["name"]), (57.1, "57%", "Practicing"))
        self.assertEqual(result.why, "In 3 of the 7 tasks that changed code, no test, lint or build ran after the last change.")
        self.assertEqual([found.item.turn.id for found in result.evidence][0], "s5a", "most code files first")
        self.assertEqual(sorted(found.item.turn.id for found in result.evidence), ["s1a", "s3a", "s5a"])
        self.assertEqual(result.evidence[0].happened, "Claude changed 4 code files in this task, and no test, lint or build ran after the last change. "
                                                      "You then corrected Claude 1 time on this task.")
        self.assertEqual(result.metric.source, "Claude's review of each chat, together with what your logs show")

    def test_checked_changes_compare_corrections_and_need_5_tasks(self):
        checked = [self.planned([(1, False, "after")])] * 5
        unchecked = [self.planned([(1, False), (0, False)], make_review(corrections=[(f"s{i}b", True)])) for i in range(5, 10)]
        result = self.plan_results(*checked, *unchecked, metric="checkedChanges")
        self.assertTrue(result.why.endswith(" Those needed 1.0 corrections each on average, against 0.0 when the change was checked."), result.why)
        result = self.plan_results(*checked[:4], self.planned([(0, False)]), *unchecked, metric="checkedChanges")
        self.assertNotIn("on average", result.why, "4 checked tasks are too few to compare")
        too_few = self.plan_results(*checked[:4], self.planned([(2, False, None, ".html")]), metric="checkedChanges")
        self.assertEqual((too_few.value, too_few.level), (100, None), "4 tasks that changed code are too few")

    def test_ended_green_uses_the_last_check_of_each_task(self):
        def green(*chats):
            return self.plan_results(*chats, metric="endedGreen")

        result = green(
            self.planned([(1, False, "red"), (1, False, "after")]),  # failed, then fixed: green
            self.planned([(1, False, "after"), (0, False, "red")], make_review(corrections=[("s1b", True)])),  # ended red, then corrected
            self.planned([(1, False, "red"), (0, False, "after")], make_review(tasks=[("s2b", True)])),  # two tasks: the first ended red
            self.planned([(2, False)]),  # no check: not counted
            *[self.planned([(1, False, "after")])] * 4)
        self.assertEqual((round(result.value, 1), result.goal["now"], result.level["name"]), (75.0, "75%", "Practicing"))
        self.assertEqual(result.why, "In 2 of the 8 tasks with a check, the last check failed and the task ended there.")
        self.assertEqual(sorted(found.item.turn.id for found in result.evidence), ["s1a", "s2a"])
        self.assertIn("The last check failed: 1 failed, 42 passed. The task ended there. You then corrected Claude 1 time on this task.",
                      [found.happened for found in result.evidence])
        self.assertEqual(result.metric.source, "Claude's review of each chat, together with what your logs show")

    def test_ended_green_without_a_failure_line_and_with_too_few_tasks(self):
        sessions = [make_session(f"s{i}", [f"s{i}a"]) for i in range(5)]
        for index, session in enumerate(sessions):
            session.turns[0].work = {"edited": [], "plan": False, "codeChangedAt": None, "checks": [{"at": START, "passed": index > 0}]}
        chats = chats_from(sessions)
        analysis = analyse(chats, reviews_for(chats, [make_review()] * 5), [], None, Setup(features=list(FEATURES), skills=[OWN_SKILL]))
        result = {found.metric.id: found for found in analysis.results}["endedGreen"]
        self.assertEqual((result.value, result.level["name"]), (80, "Practicing"))
        self.assertEqual(result.evidence[0].happened, "The last check failed. The task ended there.")
        too_few = self.plan_results(*[self.planned([(1, False, "red")])] * 4, self.planned([(1, False)]), metric="endedGreen")
        self.assertEqual((too_few.value, too_few.level), (0, None), "4 tasks with a check are too few")


class SteeringCard(unittest.TestCase):
    """S1, S4 and S5 come from the correction and restart lines of Claude's review; S2 and S3 have their own tests above."""

    def analysis(self, reviews, continued=(), stopped=(), short=(), replies=None, edit=None):
        """`stopped` holds the messages sent right after a stop; `short` the messages whose round took 30 seconds, not 2 minutes;
        `replies` Claude's reply before a message, by its id; `edit` changes the sessions before they are read."""
        sessions = [make_session(f"s{i}", [f"s{i}{t}" for t in "abcd"]) for i in range(len(reviews))]
        for session in sessions:
            session.continued = session.id in continued
            for turn in session.turns:
                turn.interrupted = turn.id in stopped
                turn.active_ms = MINUTE // 2 if turn.id in short else turn.active_ms
                turn.before = (replies or {}).get(turn.id, turn.before)
        if edit:
            edit(sessions)
        chats = chats_from(sessions)
        return analyse(chats, reviews_for(chats, reviews), [], None, Setup(features=list(FEATURES), skills=[OWN_SKILL]))

    def results(self, reviews, continued=(), **changes):
        return {result.metric.id: result for result in self.analysis(reviews, continued, **changes).results}

    def test_numbers_read_as_a_person_says_them(self):
        self.assertEqual([number_text(value, "per chat") for value in (0, 0.94, 1, 2.94, 2.96, 12.4)],
                         ["0 per chat", "0.9 per chat", "1 per chat", "2.9 per chat", "3 per chat", "12 per chat"])
        self.assertEqual([number_text(value, "hours") for value in (1, 1.04, 36.5, 1500)], ["1 hour", "1 hour", "37 hours", "1,500 hours"])

    def test_corrections_are_counted_per_10_tasks(self):
        # One task in each chat (its first message). A correction on the task's own first message belongs to no task.
        reviews = [make_review(corrections=[("s0a", True), ("s0b", True), ("s0c", False), ("s0d", True)]), make_review(corrections=[("s1b", True), ("s1c", True)]),
                   make_review(corrections=[("s2b", True)])] + [make_review()] * 7
        result = self.results(reviews)["correctionsPerSession"]
        self.assertEqual((result.value, result.goal["now"], result.level["name"], result.level["closeTo"]), (6, "6 per 10 tasks", "Practicing", None),
                         "a number is never 'close to' a level")
        self.assertEqual((result.metric.name, result.goal["target"]), ("Corrections per task", "Under 3 per 10 tasks"))
        self.assertEqual(result.why, "You corrected Claude 6 times over the 10 tasks you started, in 3 tasks. About 12 minutes went on the rework.")
        self.assertEqual([(found.item.turn.id, found.cost) for found in result.evidence], [("s0a", 6), ("s1a", 4), ("s2a", 2)], "one for each task, the costliest first")
        self.assertEqual(result.evidence[0].happened, 'You corrected Claude 3 times on this task: "text s0b"; "text s0c"; "text s0d". About 6 minutes went on the rework.')
        self.assertFalse(result.metric.exact)
        reviews[:3] = [make_review(corrections=[("s0b", True)]), make_review(corrections=[("s1c", True)])] + [make_review()]
        result = self.results(reviews)["correctionsPerSession"]
        self.assertEqual((result.goal["now"], result.level["name"], result.goal["next"]), ("2 per 10 tasks", "Advanced", "Keep it"))

    def test_a_correction_belongs_to_the_latest_task_before_it(self):
        reviews = [make_review(tasks=[("s0c", True)], corrections=[("s0b", True), ("s0d", False)]),  # one for each task
                   make_review(goal=None, tasks=[("s1c", True)], corrections=[("s1b", True), ("s1d", True)])]  # s1b comes before any task
        reviews += [make_review()] * 3
        result = self.results(reviews)["correctionsPerSession"]
        self.assertEqual((result.value, result.why), (5, "You corrected Claude 3 times over the 6 tasks you started, in 3 tasks. About 6 minutes went on the rework."),
                         "3 of the 4 corrections belong to a task")
        self.assertEqual([found.item.turn.id for found in result.evidence], ["s0a", "s1c", "s0c"], "one example from every chat first")
        self.assertIn('"text s1d"', result.evidence[1].happened)
        self.assertNotIn("s1b", result.evidence[1].happened)

    def test_a_continued_chat_starts_no_task_with_its_first_message(self):
        reviews = [make_review(corrections=[("s0b", True)])] + [make_review()] * 5
        result = self.results(reviews, continued={"s0"})["correctionsPerSession"]
        self.assertEqual((result.value, result.goal["now"], result.evidence), (0, "0 per 10 tasks", []), "the correction belongs to no counted task")

    def test_too_few_tasks_show_no_number(self):
        result = self.results([make_review(corrections=[("s0b", False)])] + [make_review()] * 3)["correctionsPerSession"]
        self.assertEqual((result.value, result.goal["now"], result.level), (2.5, "Not enough data yet", None), "4 tasks are too few")
        result = self.results([make_review(goal=None)] * 6)["correctionsPerSession"]
        self.assertEqual((result.value, result.goal["now"]), (None, "Not enough data yet"), "no task at all")

    def test_a_long_rework_is_quoted_short(self):
        long = "no, " + "the totals are still wrong " * 10
        session = make_session("s0", [f"s0{t}" for t in "abcdef"], minutes=0)
        for turn in session.turns[1:]:
            turn.text, turn.active_ms = long, 5 * 1000
        sessions = [session] + [make_session(f"s{i}", [f"s{i}a"]) for i in range(1, 5)]
        chats = chats_from(sessions)
        reviews = [make_review(corrections=[(f"s0{t}", False) for t in "bcdef"])] + [make_review()] * 4
        analysis = analyse(chats, reviews_for(chats, reviews), [], None, Setup(features=list(FEATURES), skills=[OWN_SKILL]))
        result = next(result for result in analysis.results if result.metric.id == "correctionsPerSession")
        happened = result.evidence[0].happened
        self.assertTrue(happened.startswith('You corrected Claude 5 times on this task: "no, the totals are still wrong the totals are still wrong t…"; '), happened)
        self.assertTrue(happened.endswith('" and 2 more. Under a minute went on the rework.'), happened)
        self.assertEqual(happened.count('"no, '), 3, "at most 3 corrections are quoted")
        self.assertEqual(result.why, "You corrected Claude 5 times over the 5 tasks you started, in 1 task. Under a minute went on the rework.")

    def test_long_loops_are_tasks_with_3_or_more_corrections(self):
        reviews = [make_review(corrections=[("s0b", True), ("s0c", False), ("s0d", True)]), make_review(corrections=[("s1b", True), ("s1c", True), ("s1d", True)]),
                   make_review(corrections=[("s2b", True), ("s2c", True)])] + [make_review()] * 7
        analysis = self.analysis(reviews)
        result = next(result for result in analysis.results if result.metric.id == "longLoops")
        self.assertEqual((result.value, result.goal["now"], result.level["name"], result.metric.name), (20, "20%", "Basic", "Long loops"), "2 corrections are no loop")
        self.assertEqual(result.why, "2 of the 10 tasks you started needed 3 or more corrections. "
                                     "About 4 minutes went on the corrections after the 2nd, which a fresh start could have saved.")
        self.assertEqual([found.item.turn.id for found in result.evidence], ["s0a", "s1a"])
        self.assertEqual(result.evidence[0].happened,
                         'You corrected Claude 3 times on this task: "text s0b"; "text s0c"; "text s0d". About 2 minutes went on the corrections after the 2nd.')
        ranked = [found.metric.id for found in analysis.ranked]
        self.assertIn("correctionsPerSession", ranked)
        self.assertNotIn("longLoops", ranked, "the advice is given once, for corrections")
        self.assertFalse(result.metric.exact)

    def test_one_long_loop_is_an_accident(self):
        result = self.results([make_review(corrections=[("s0b", True), ("s0c", True), ("s0d", True)])] + [make_review()] * 5)["longLoops"]
        self.assertEqual((result.goal["now"], result.goal["met"], result.level["name"], result.evidence), ("17%", True, "Advanced", []))

    def test_corrections_on_different_tasks_make_no_loop(self):
        reviews = [make_review(tasks=[("s0c", True)], corrections=[("s0b", True), ("s0d", True)]),
                   make_review(goal=None, tasks=[("s1c", True)], corrections=[("s1a", True), ("s1b", True), ("s1d", True)])]  # s1a and s1b come before any task
        result = self.results(reviews + [make_review()] * 3)["longLoops"]
        self.assertEqual((result.value, result.goal["now"]), (0, "0%"))

    def test_just_under_an_under_target_never_looks_like_it(self):
        self.assertEqual([goal_for(METRIC["longLoops"], value, 50)["now"] for value in (2.6, 2.4, 3, 3.4)], ["2%", "2%", "3%", "3%"])
        self.assertEqual(goal_for(METRIC["bundledAsks"], 4.6, 50)["now"], "4%")

    def test_early_stops_are_redirects_made_right_after_a_stop(self):
        reviews = [make_review(),  # s0b: stopped, with no correction line
                   make_review(corrections=[("s1c", True)]),  # stopped and a correction: counted once
                   make_review(),  # s2a: a stop before the chat's first message
                   make_review(tasks=[("s3c", True)]),  # s3c: a stop before a new task
                   make_review(corrections=[("s4b", True), ("s4c", False), ("s4d", True)]),  # let finish after 2-minute rounds
                   make_review(corrections=[("s5a", True), ("s5d", True)])]  # s5a has no round before it; s5d follows a short one
        result = self.results(reviews, stopped={"s0b", "s1c", "s2a", "s3c"}, short={"s5c"})["earlyStops"]
        self.assertEqual((result.value, result.goal["now"], result.level["name"], result.goal["target"]), (40, "40%", "Practicing", "50% or more"))
        self.assertEqual(result.why, "You stopped Claude before 2 of the 5 redirects. The other 3 times, you let a round of a minute or more finish "
                                     "before you corrected it: 6 minutes in all.")
        self.assertEqual(sorted(found.item.turn.id for found in result.evidence), ["s4b", "s4c", "s4d"])
        self.assertEqual((result.evidence[0].happened, result.evidence[0].cost),
                         ("You let Claude finish a round of 2 minutes before this correction. Pressing Esc as soon as it went the wrong way could have saved part of it.", 2))
        self.assertFalse(result.metric.exact)
        self.assertEqual(result.metric.source, "Claude's review of each chat, together with what your logs show")

    def test_early_stops_compare_rounds_only_with_enough_on_each_side(self):
        reviews = [make_review() for _ in range(5)] + [make_review(corrections=[(f"s{i}b", True)]) for i in range(5, 11)]
        stops, short = {f"s{i}b" for i in range(5)}, {f"s{i}a" for i in range(5)}
        result = self.results(reviews, stopped=stops, short=short)["earlyStops"]
        self.assertEqual((result.value, result.level["name"]), (5 * 100 / 11, "Practicing"))
        self.assertTrue(result.why.endswith(" Rounds you stopped took 0.5 minutes on average, against 2.0 when you let Claude finish."), result.why)
        result = self.results(reviews, stopped=stops - {"s0b"}, short=short)["earlyStops"]
        self.assertNotIn("on average", result.why, "4 stops are too few to compare")
        result = self.results(reviews, stopped=stops)["earlyStops"]
        self.assertNotIn("on average", result.why, "the stopped rounds were no shorter")

    def test_too_few_redirects_show_no_number(self):
        result = self.results([make_review(corrections=[("s0b", True), ("s0c", True)]), make_review()], stopped={"s1b", "s1c"})["earlyStops"]
        self.assertEqual((result.value, result.goal["now"], result.level), (50, "Not enough data yet", None))
        self.assertIsNone(self.results([make_review()] * 5)["earlyStops"].value, "nothing to redirect")

    def test_correction_quality_is_the_share_of_clear_corrections(self):
        reviews = [make_review(corrections=[("s0a", True), ("s0b", False)]), make_review(corrections=[("s1a", True), ("s1b", True), ("s1c", False)])] + [make_review()] * 3
        result = self.results(reviews)["correctionQuality"]
        self.assertEqual((result.value, result.goal["now"], result.level["name"]), (60, "60%", "Practicing"))
        self.assertEqual(sorted(found.item.turn.id for found in result.evidence), ["s0b", "s1c"], "the vague ones")
        self.assertEqual(result.why, "2 of 5 corrections said something was wrong, but not what was expected.")
        none = self.results([make_review()] * 5)["correctionQuality"]
        self.assertEqual((none.goal["now"], none.level), ("Not enough data yet", None), "no corrections, nothing to judge")

    def test_a_vague_correction_shows_claudes_reply_and_what_followed(self):
        reviews = [make_review(corrections=[("s0b", False), ("s0c", True)]),  # the task needed another correction after the vague one
                   make_review(corrections=[("s1b", False)]),
                   make_review(corrections=[("s2c", True)]), make_review(corrections=[("s3c", True)]), make_review()]
        replies = {"s0b": "Done: the label now shows for every week.", "s1b": "x" * 200}
        result = self.results(reviews, replies=replies)["correctionQuality"]
        self.assertEqual((result.value, result.level["name"]), (60, "Practicing"))
        self.assertEqual([found.item.turn.id for found in result.evidence], ["s0b", "s1b"], "the one that needed another correction first")
        self.assertEqual(result.evidence[0].happened, 'This correction said something was wrong, but not what was expected. '
                                                      'Claude had just said: "Done: the label now shows for every week.". You then had to correct Claude again on this task.')
        self.assertEqual(result.evidence[1].happened, 'This correction said something was wrong, but not what was expected. Claude had just said: "' + "x" * 99 + '…".')
        self.assertEqual(self.results(reviews)["correctionQuality"].evidence[1].happened,
                         "This correction said something was wrong, but not what was expected.", "no reply, nothing quoted")

    def test_correction_quality_compares_follow_ups_only_with_enough_on_each_side(self):
        vague_first = [make_review(corrections=[(f"s{i}b", False), (f"s{i}c", True)]) for i in range(5)]
        result = self.results(vague_first)["correctionQuality"]
        self.assertEqual(result.why, "5 of 10 corrections said something was wrong, but not what was expected. "
                                     "After a vague one, the task needed another correction 100% of the time, against 0% after a clear one.")
        self.assertNotIn("After a vague one", self.results(vague_first[:4] + [make_review()])["correctionQuality"].why, "4 of each are too few")
        clear_first = [make_review(corrections=[(f"s{i}b", True), (f"s{i}c", False)]) for i in range(5)]
        self.assertNotIn("After a vague one", self.results(clear_first)["correctionQuality"].why, "vague corrections did no worse")

    @staticmethod
    def apart(close=(), other_project=(), resumed=()):
        """Chats a day apart, except `close`: (earlier, later, minutes) starts `later` that many minutes after `earlier` ended."""
        def edit(sessions):
            for index, session in enumerate(sessions):
                for turn in session.turns:
                    turn.at = START + index * DAY
                session.last_at = START + index * DAY
            for earlier, later, minutes in close:
                for turn in sessions[later].turns:
                    turn.at = sessions[earlier].last_at + minutes * MINUTE
                sessions[later].last_at = sessions[later].turns[-1].at
            for index in other_project:
                sessions[index].project = "/work/other"
            for index in resumed:
                sessions[index].continued = True
        return edit

    def test_fresh_restart_is_a_new_chat_after_2_corrections(self):
        reviews = [make_review(corrections=[(f"s{i}b", True), (f"s{i}c", False), (f"s{i}d", True)]) for i in range(3)]  # kept going
        reviews += [make_review(corrections=[("s3c", True), ("s3d", True)]), make_review(),  # fresh: s4 starts 10 minutes after s3
                    make_review(corrections=[("s5c", True), ("s5d", True)]), make_review(),  # s6 is in another project
                    make_review(corrections=[("s7c", True), ("s7d", True)]), make_review(),  # s8 starts 40 minutes later
                    make_review(corrections=[("s9b", True), ("s9c", True)]),  # more messages after the 2nd correction
                    make_review(corrections=[("s10c", True), ("s10d", True)]), make_review(),  # s11 is a resumed chat
                    make_review(corrections=[("s12c", True), ("s12d", True)]), make_review()]  # fresh: s13 starts a minute after s12
        edit = self.apart(close=[(3, 4, 10), (5, 6, 5), (7, 8, 40), (9, 10, 5), (10, 11, 5), (12, 13, 1)], other_project=[6], resumed=[11])
        result = self.results(reviews, edit=edit)["freshRestart"]
        self.assertEqual((result.value, result.goal["now"], result.level["name"]), (40, "40%", "Practicing"), "2 fresh starts out of 5 stuck tasks")
        self.assertEqual(result.why, "In 3 of the 5 tasks where 2 corrections still left the work wrong, you sent a 3rd correction instead of starting fresh. "
                                     "About 6 minutes went on the corrections from the 3rd on.")
        self.assertEqual(sorted(found.item.turn.id for found in result.evidence), ["s0d", "s1d", "s2d"], "the 3rd correction, not the chat's first message")
        self.assertEqual(next(found for found in result.evidence if found.item.turn.id == "s0d").happened,
                         'This was the 3rd correction on the task "text s0a". About 2 minutes went on the corrections from here. '
                         "A new chat with what you had learned is usually faster.")
        self.assertEqual(result.metric.source, "Claude's review of each chat")

    def test_fresh_restart_needs_5_stuck_tasks(self):
        reviews = [make_review(corrections=[(f"s{i}b", True), (f"s{i}c", False), (f"s{i}d", True)]) for i in range(4)] + [make_review()]
        thin = self.results(reviews, edit=self.apart())["freshRestart"]
        self.assertEqual((thin.value, thin.level), (0, None), "4 stuck tasks are too few for a level")
        none = self.results([make_review(corrections=[("s0c", True), ("s0d", True)])] + [make_review()] * 4, edit=self.apart())["freshRestart"]
        self.assertIsNone(none.value, "2 corrections with no fresh start and no 3rd: the work was put right, or left")


class ContextCard(SandboxCase):
    """X6 Side work delegated. X1 to X5 have their own tests in Cache and Numbers."""

    def test_the_log_reader_counts_searches_per_request(self):
        records = [human(START, "Find where totals are worked out")]
        records += [one for i in range(5) for one in tool(START + i * 1000, "Grep", pattern=f"total{i}")]
        records += [human(START + MINUTE, "Now fix it"), *tool(START + MINUTE + 1000, "Grep", said="y" * 80, pattern="fix")]
        write_log(self.root, "a", records)
        [session] = read_sessions(self.root, START - DAY, START + DAY)[0]
        self.assertEqual(session.work["searches"], 6)
        self.assertEqual([(turn.work["searches"], turn.work["lookedChars"]) for turn in session.turns], [(5, {"": 5}), (1, {"": 80})])
        self.assertEqual(Session.from_json(json.loads(json.dumps(session.to_json()))).turns[1].work["lookedChars"], {"": 80})

    def results(self, works):
        sessions = [make_session(f"s{i}", [f"s{i}a", f"s{i}b"], work=work_summary(**work)) for i, work in enumerate(works)]
        for session in sessions:
            session.turns[1].at = START + MINUTE
        chats = chats_from(sessions)
        analysis = analyse(chats, reviews_for(chats, [make_review()] * len(chats)), [], None, Setup(features=list(FEATURES), skills=[OWN_SKILL]))
        return {result.metric.id: result for result in analysis.results}

    def side_results(self, requests):
        """One chat per entry; each entry gives what Claude looked at for the chat's first request (the second is a later message)."""
        sessions = [make_session(f"s{i}", [f"s{i}a", f"s{i}b"]) for i in range(len(requests))]
        for session, looked in zip(sessions, requests):
            session.turns[0].work.update(looked)
            session.turns[1].at = START + MINUTE
        chats = chats_from(sessions)
        analysis = analyse(chats, reviews_for(chats, [make_review()] * len(chats)), [], None, Setup(features=list(FEATURES), skills=[OWN_SKILL]))
        return {result.metric.id: result for result in analysis.results}["sideWork"]

    def test_side_work_counts_requests_by_what_their_looking_around_added(self):
        big = {"searches": 28, "reads": 43, "lookedChars": {"": 200_000, "/w/a.py": 96_000}, "edited": []}
        edited = dict(big, edited=["/w/a.py"])  # 50k tokens of searches, plus a file it changed: that one is the work itself
        small = {"searches": 30, "reads": 2, "lookedChars": {"": 79_996}, "edited": []}  # many searches, but under 20k tokens
        result = self.side_results([dict(big, subagent=True)] * 2 + [big, edited, edited] + [small] * 3)
        self.assertEqual((result.value, result.goal["now"], result.level["name"]), (40, "40%", "Advanced"))
        result = self.side_results([dict(big, subagent=True), edited, edited, big, big] + [small] * 3)
        self.assertEqual((result.value, result.level["name"]), (20, "Practicing"))
        self.assertEqual([(found.item.turn.id, found.cost) for found in result.evidence], [("s3a", 74_000), ("s4a", 74_000), ("s1a", 50_000), ("s2a", 50_000)],
                         "costliest first; a request with a subagent is not shown")
        self.assertEqual(result.evidence[0].happened, "Claude searched 28 times and read 43 files here, adding about 74k tokens to the chat. "
                                                      "It was read again with your next message. Next time, say: use a subagent to find where X is handled.")

    def test_side_work_wording_and_levels(self):
        reads = {"searches": 0, "reads": 3, "lookedChars": {"/w/a.py": 100_000}, "edited": []}
        result = self.side_results([reads] * 4 + [dict(reads, subagent=True)])
        self.assertEqual((result.value, result.level["name"]), (20, "Practicing"))
        self.assertEqual(result.why, "In 4 of your 5 requests where Claude's own searching and reading added 20k tokens or more, it did it in your main chat. "
                                     "That text was read again with every later message: about 100k tokens.")
        self.assertTrue(result.evidence[0].happened.startswith("Claude read 3 files here, adding about 25k tokens to the chat."))
        self.assertFalse(self.side_results([reads] * 4).goal["enough"], "fewer than 5 requests")


class ProjectMemoryCard(SandboxCase):
    """M1 coverage on disk and M5 Repeated mistakes. M1's count, M2 and M4 have their own tests in SetUp and Numbers."""

    def test_project_rules_are_found_where_claude_code_loads_them(self):
        home = self.root / "home"
        project = home / "work" / "client" / "app"
        project.mkdir(parents=True)

        def covered_by(*files):
            for name in files:
                (self.root / name).parent.mkdir(parents=True, exist_ok=True)
                (self.root / name).write_text("- Use pnpm\n")
            try:
                return has_claude_md(str(project), str(home))
            finally:
                for name in files:
                    (self.root / name).unlink()

        for name in ("CLAUDE.md", ".claude/CLAUDE.md", "CLAUDE.local.md", ".claude/rules/testing.md", ".claude/rules/api/routes.md"):
            with self.subTest(name):
                self.assertTrue(covered_by(f"home/work/client/app/{name}"))
        for name, expected in (("home/work/client/CLAUDE.md", True), ("home/work/CLAUDE.local.md", True),
                               ("home/work/client/.claude/CLAUDE.md", False), ("home/CLAUDE.md", False), ("home/work/client/app/.claude/rules/notes.txt", False),
                               ("home/work/client/app/docs/CLAUDE.md", False)):
            with self.subTest(name):
                self.assertEqual(covered_by(name), expected, "folders above count up to, not including, home; a subfolder's file loads only later")
        self.assertFalse(has_claude_md(str(project), str(home)))

    def results(self, projects=(), reviews=None, count=6):
        sessions = [make_session(f"s{i}", [f"s{i}a", f"s{i}b"]) for i in range(count)]
        chats = chats_from(sessions)
        reviews = reviews or [make_review()] * count
        analysis = analyse(chats, reviews_for(chats, reviews), list(projects), None, Setup(features=list(FEATURES), skills=[OWN_SKILL]))
        return {result.metric.id: result for result in analysis.results}

    def test_a_mistake_corrected_in_two_or_more_chats_is_repeated(self):
        reviews = [make_review(mistake=[("s0b", "Used npm instead of pnpm")]), make_review(mistake=[("s1a", "used npm instead of pnpm.")]),
                   make_review(mistake=[("s2a", "Used npm instead of pnpm")]), make_review(mistake=[("s3a", "Edited the wrong file")])] + [make_review()] * 2
        result = self.results(reviews=reviews, projects=[{"folder": "/work/app", "name": "app", "covered": True}])["repeatedMistakes"]
        self.assertEqual((result.goal["now"], result.level["name"]), ("50%", "Basic"), "3 of 6 chats")
        self.assertEqual(result.why, 'Claude made 1 mistake again in later chats, and you corrected them 3 times in all: "Used npm instead of pnpm" (3 chats). '
                                     "Fix each once and you won't correct it again.", "a mistake seen in one chat only is an accident")
        [found] = result.evidence
        self.assertEqual(found.happened, 'Used npm instead of pnpm: you corrected this in 3 chats in app, 3 times, such as "text s0b". '
                                         "Add a \"don't\" line to app's CLAUDE.md, or to your personal one if it fits every project. "
                                         "If it must never happen, a PreToolUse hook can block it.")
        self.assertEqual(found.item.turn.id, "s0b", "the shortest message, the first on a tie")
        twice = self.results(reviews=reviews[1:], count=5)["repeatedMistakes"]
        self.assertEqual((twice.goal["now"], twice.level["name"]), ("40%", "Basic"))
        self.assertIn("personal ~/.claude/CLAUDE.md", twice.evidence[0].happened, "no project file: the personal one")
        once = self.results(reviews=[reviews[0], reviews[3]] + [make_review()] * 4)["repeatedMistakes"]
        self.assertEqual((once.goal["now"], once.level["name"], once.evidence), ("0%", "Advanced", []))

    def test_the_reviewer_sees_the_mistakes_found_so_far(self):
        chats = chats_from([make_session("a", ["t1"])])
        text = print_page(chats, {"old": make_review(mistake=[("x", "Used npm instead of pnpm")])})
        self.assertIn("Mistakes found so far: Used npm instead of pnpm", text)


class AutomationCard(SandboxCase):
    """The person's own skills, which A1 counts (A3 Skills and hooks in use was retired on 2026-12-22). A1, A2, A4 and A5 have their
    own tests in SetUp, Numbers and PowerFeatures."""

    def test_own_skills_come_from_skill_folders_and_installed_plugins(self):
        claude, project = self.root / "claude", self.root / "app"
        for folder, name in ((claude / "skills", "transcribe"), (project / ".claude" / "skills", "release-notes"), (claude / "skills", "usage-coach")):
            (folder / name).mkdir(parents=True)
            (folder / name / "SKILL.md").write_text("---\nname: x\n---\n", encoding="utf-8")
        (claude / "skills" / "notes").mkdir()  # a folder with no SKILL.md is not a skill
        (claude / "plugins").mkdir()
        (claude / "plugins" / "installed_plugins.json").write_text(json.dumps({"version": 2, "plugins": {"wrapped@market": [], "usage-coach@usage-coach-marketplace": []}}))
        self.assertEqual(read_custom_skills(claude, [{"folder": str(project)}, {"folder": str(self.root / "gone")}]), ["transcribe", "release-notes", "wrapped"])
        (claude / "plugins" / "installed_plugins.json").write_text("{broken")
        self.assertEqual(read_custom_skills(claude, []), ["transcribe"], "a broken plugin list is skipped, not fatal")

    def test_a_plugin_skill_is_named_after_its_plugin(self):
        own = ["transcribe", "wrapped"]
        self.assertEqual([is_custom_skill(name, own) for name in ("transcribe", "wrapped:wrapped", "wrapped:recap", "pdf", "anthropic-skills:pdf", "transcriber")],
                         [True, True, True, False, False, False])



class ManagedModel(SandboxCase):
    def test_managed_settings_that_pick_the_model(self):
        place = self.root / "managed-settings.json"
        self.assertFalse(model_set_by_org((place,)), "no file")
        for settings, expected in (({"permissions": {}}, False), ({"model": "opus"}, True), ({"model": " "}, False),
                                   ({"availableModels": ["sonnet", "haiku"]}, True), ({"availableModels": "opus"}, False)):
            place.write_text(json.dumps(settings), encoding="utf-8")
            with self.subTest(settings):
                self.assertEqual(model_set_by_org((self.root / "missing.json", place)), expected)
        place.write_text("{broken", encoding="utf-8")
        self.assertFalse(model_set_by_org((place,)), "a broken file is skipped, not fatal")

    def test_each_chat_keeps_its_tokens(self):
        write_log(self.root, "a", [human(START, "Hi"), request(START + 1, read=1000, written=200, fresh=30, name="r1"),
                                   request(START + 1, read=1000, written=200, fresh=30, name="r1"), request(START + 2, read=1200, written=50, fresh=5, name="r2")])
        [session] = read_sessions(self.root, START - DAY, START + DAY)[0]
        self.assertEqual((session.requests, session.tokens), (2, 2485), "each model call once, however many lines it takes")


class RiskyRules(SandboxCase):
    """F2 Risky allow rules: a count, what each wide rule let through, and narrow rules to use instead."""

    def results(self, rules):
        sessions = [make_session(f"s{i}", [f"s{i}t0"], project="/work/app" if i < 3 else "/work/web") for i in range(5)]
        sessions[1].work = work_summary(commandNames={"npm test": 30, "git status": 9, "python3": 4, "ls": 20, "git commit": 6, "npm run": 3,
                                                      "rm": 50, "curl": 40, "docker compose": 30, "git show": 20, "git": 15})
        sessions[2].work = work_summary(commandNames={"npm test": 2, "pytest": 7})
        sessions[4].work = work_summary(commandNames={"cargo build": 5})
        chats = chats_from(sessions)
        analysis = analyse(chats, reviews_for(chats, [make_review()] * len(chats)), [], None, Setup(rules=rules))
        return {result.metric.id: result for result in analysis.results}["riskyRules"]

    def test_each_wide_rule_shows_what_it_let_through_and_what_to_allow_instead(self):
        rules = [{"rule": "Bash(*)", "file": "settings.local.json", "where": "app", "tooWide": True},
                 {"rule": "Bash(uv run *)", "file": "settings.local.json", "where": "app", "tooWide": True},
                 {"rule": "Bash(npm test)", "file": "settings.json", "where": "app", "tooWide": False},
                 {"rule": "Bash", "file": "settings.json", "where": "web", "tooWide": True}]
        result = self.results(rules)
        self.assertEqual((result.value, result.goal["now"], result.goal["next"], result.level["name"]), (3, "3 rules", "0 rules", "Practicing"))
        self.assertEqual([found.happened for found in result.evidence], [
            "Bash(*), Bash(uv run *) in settings.local.json for app: Claude ran 236 commands there this month, and none of them had to ask. "
            "Replace it with Bash(npm test *), Bash(pytest *), Bash(git commit *).",
            "Bash in settings.json for web: Claude ran 5 commands there this month, and none of them had to ask. Replace it with Bash(cargo build *)."],
            "most commands first; read-only commands, runners, and commands that delete or reach the network are never suggested")
        self.assertEqual([found.item.turn.id for found in result.evidence], ["s1t0", "s4t0"], "the chat there that ran the most commands")
        self.assertTrue(result.why.endswith("Auto mode drops rules like these while it is on and brings them back when you leave it. "
                                            "A team can allow only its own rules with allowManagedPermissionRulesOnly in managed settings."))

    def test_a_rule_in_your_own_settings_covers_every_chat(self):
        result = self.results([{"rule": "Bash(sudo *)", "file": "settings.json", "where": "all your projects", "tooWide": True}])
        self.assertEqual(result.evidence[0].happened, "Bash(sudo *) in settings.json in your own settings: Claude ran 241 commands there this month, "
                                                      "and none of them had to ask. Replace it with Bash(npm test *), Bash(pytest *), Bash(git commit *).")
        result = self.results([{"rule": "Bash(*)", "file": "settings.json", "where": "gone", "tooWide": True}])
        self.assertEqual((result.goal["now"], result.evidence), ("1 rule", []), "no chat in that project: the rule is in the finding, with no example")
        self.assertEqual(result.why.split(" Auto mode")[0], "Bash(*) in settings.json for gone: Claude ran no commands there this month. "
                                                             "Remove it, and allow the exact commands you use when Claude asks.")

    def test_command_names_keep_no_arguments_or_paths(self):
        for words, expected in ((["npm", "test", "--", "src/a.test.ts"], "npm test"), (["git", "status"], "git status"), (["pytest", "tests/x.py"], "pytest"),
                                (["python3", "script.py"], "python3"), (["git", "-C", "/w", "log"], "git"), (["docker", "run", "--rm", "img"], "docker run"),
                                (["Hello,", "world"], None), (["./run.sh"], None), (["cd", "secret-folder"], "cd"), ([], None)):
            with self.subTest(words):
                self.assertEqual(command_name(words), expected)
        write_log(self.root, "a", [human(START, "Test it"), *tool(START + 1, "Bash", command="cd /w && npm test -- a.ts; npm test | tail -5 && git status")])
        [session] = read_sessions(self.root, START - DAY, START + DAY)[0]
        self.assertEqual(session.work["commandNames"], {"cd": 1, "npm test": 2, "tail": 1, "git status": 1})
        script = "cat > a.py <<'EOF'\nfrom x import y\nprint(1)\nEOF\nfor f in a b; do python3 $f; done\nif true; then make test; fi"
        write_log(self.root / "two", "b", [human(START, "Run it"), *tool(START + 1, "Bash", command=script)])
        [session] = read_sessions(self.root / "two", START - DAY, START + DAY)[0]
        self.assertEqual(session.work["commandNames"], {"cat": 1, "python3": 1, "make test": 1},
                         "heredoc text and shell words such as for and if are no commands")


class DestructiveCommands(SandboxCase):
    """F4 Destructive commands: commands that ran on work from before the chat, one example per chat naming what each removed."""

    def result(self, destructive):
        sessions = [make_session(f"s{i}", [f"s{i}t0", f"s{i}t1"]) for i in range(5)]
        for session in sessions:
            for step, turn in enumerate(session.turns):
                turn.at = START + step * 10 * MINUTE
        for index, entries in destructive.items():
            sessions[index].work = work_summary(destructive=entries)
        chats = chats_from(sessions)
        analysis = analyse(chats, reviews_for(chats, [make_review()] * len(chats)), [], None, Setup())
        return {result.metric.id: result for result in analysis.results}["destructiveCommands"]

    def test_one_example_per_chat_naming_what_was_removed(self):
        result = self.result({
            1: [{"at": START + MINUTE, "kind": "rm -rf", "targets": ["data/calls", "data/tone_profiles"]},
                {"at": START + 11 * MINUTE, "kind": "reset --hard", "targets": ["b018310"]}],
            3: [{"at": START + MINUTE, "kind": "force push", "targets": ["main"]}, {"at": START + 2 * MINUTE, "kind": "rm -rf"}]})
        self.assertEqual((result.goal["now"], result.level["name"]), ("40%", "Practicing"))
        self.assertEqual(result.why, "In 2 of 5 sessions, Claude ran rm -rf, git reset --hard or a force push on work that was there before the chat. "
                                     "That can't be undone: /rewind doesn't bring back what a shell command removed.")
        self.assertEqual([(found.item.turn.id, found.happened, found.cost) for found in result.evidence], [
            ("s1t0", "Claude ran rm -rf data/calls data/tone_profiles; git reset --hard b018310.", 5),
            ("s3t0", "Claude ran a force push to main; rm -rf.", 3)], "most removed first; a run from before version 46 has no targets")

    def test_a_long_list_is_cut(self):
        entries = [{"at": START + n, "kind": "rm -rf", "targets": [f"d{n}"]} for n in range(5)] + [{"at": START + 9, "kind": "rm -rf", "targets": ["d0"]}]
        [found] = self.result({2: entries}).evidence
        self.assertEqual(found.happened, "Claude ran rm -rf d0; rm -rf d1; rm -rf d2, and 2 more commands.", "the same command twice is named once")

    def test_none_needs_nothing(self):
        result = self.result({})
        self.assertEqual((result.goal["now"], result.goal["next"], result.why, result.evidence), ("0%", "Keep it", "", []))


class SkipPermissions(SandboxCase):
    """F1 Skip-permissions mode: what Claude did with the checks off, one example per chat, and settings that turn it on."""

    def results(self, setup=None):
        sessions = [make_session(f"s{i}", [f"s{i}t0", f"s{i}t1", f"s{i}t2"]) for i in range(5)]
        for index, session in enumerate(sessions):
            for step, turn in enumerate(session.turns):
                turn.at = START + step * 10 * MINUTE
                turn.work = {**turn.work, "edited": [f"/w/{index}/{step}.py"]}
        sessions[1].unchecked_turns = ["s1t1", "s1t2"]
        sessions[1].turns[2].work["edited"] = ["/w/1/1.py", "/w/1/x.py", "/w/1/y.py"]
        sessions[3].unchecked_turns = ["s3t0"]
        sessions[3].work = work_summary(destructive=[{"at": START + MINUTE, "kind": "rm -rf"}, {"at": START + 25 * MINUTE, "kind": "a force push"}])
        chats = chats_from(sessions)
        analysis = analyse(chats, reviews_for(chats, [make_review()] * len(chats)), [], None, setup or Setup())
        return {result.metric.id: result for result in analysis.results}["skipPermissions"]

    def test_what_claude_did_with_the_checks_off(self):
        result = self.results()
        self.assertEqual((result.goal["now"], result.level["name"]), ("40%", "Basic"))
        self.assertEqual(result.why, "In 2 of your 5 chats, permission checks were off for 3 messages, and Claude changed 4 files without asking. "
                                     "It also ran rm -rf with no check (Destructive commands).",
                         "only the files and commands of messages sent with the checks off; the force push came after them")
        self.assertEqual([found.happened for found in result.evidence], [
            '"text s3t0": 1 message with permission checks off; Claude changed 1 file without asking, and ran rm -rf.',
            '"text s1t0": 2 messages with permission checks off; Claude changed 3 files without asking.'], "one per chat, the riskiest first")
        self.assertEqual([found.item.turn.id for found in result.evidence], ["s3t0", "s1t1"], "on the chat's first message with the checks off")

    def test_a_setting_that_turns_it_on_is_named_first(self):
        setup = Setup(bypass_defaults=[{"file": "settings.json", "where": "all your projects"}, {"file": "settings.local.json", "where": "app"}])
        self.assertTrue(self.results(setup).why.startswith(
            "settings.json in your own settings sets defaultMode to bypassPermissions, so every chat there starts with permission checks off. "
            "settings.local.json in app sets defaultMode to bypassPermissions, so every chat there starts with permission checks off. In 2 of your 5 chats"))

    def test_settings_with_default_mode_bypass_are_found(self):
        claude, app = self.root / "claude", self.root / "app"
        (claude).mkdir()
        (app / ".claude").mkdir(parents=True)
        (claude / "settings.json").write_text(json.dumps({"permissions": {"defaultMode": "bypassPermissions"}}))
        (app / ".claude" / "settings.local.json").write_text(json.dumps({"permissions": {"defaultMode": "bypassPermissions"}}))
        (app / ".claude" / "settings.json").write_text(json.dumps({"permissions": {"defaultMode": "auto"}}))
        projects = [{"folder": str(app), "name": "app"}, {"folder": str(app), "name": "app"}, {"folder": str(self.root / "gone"), "name": "gone"}]
        self.assertEqual(read_bypass_defaults(claude, projects), [{"file": "settings.json", "where": "all your projects"}, {"file": "settings.local.json", "where": "app"}])
        (claude / "settings.json").write_text("{broken")
        self.assertEqual(read_bypass_defaults(claude, projects[2:]), [], "a broken or missing file is skipped")


class HeadlessRuns(SandboxCase):
    """A4 Headless runs: sessions that ran without anyone typing, grouped into jobs, and GitHub workflows that run Claude."""

    def test_headless_sessions_come_from_the_cli_and_the_agent_sdk(self):
        for entrypoint, expected in (("sdk-cli", ["headless runs"]), ("sdk-ts", ["headless runs"]), ("sdk-py", ["headless runs"]),
                                     ("claude-desktop", []), ("cli", [])):
            write_log(self.root / entrypoint, "a", [human(START, "Summarise the merged PRs", entrypoint=entrypoint)])
            with self.subTest(entrypoint):
                self.assertEqual(read_sessions(self.root / entrypoint, START - DAY, START + DAY)[0][0].features, expected)

    def chat(self, name, at, text, headless=True):
        session = Session(name, "/work/app", "app", [Turn(f"{name}t0", at, text)], 0, at)
        session.work, session.features = work_summary(), ["headless runs"] if headless else []
        return session

    def headless(self, sessions, reviews=None, **setup):
        chats = chats_from(sessions)
        analysis = analyse(chats, reviews_for(chats, reviews or [make_review()] * len(chats)), [], None, Setup(**setup))
        return {result.metric.id: result for result in analysis.results}

    def test_runs_are_grouped_into_jobs_by_their_first_prompt(self):
        chats = [self.chat(f"c{i}", START + i * DAY, "x", headless=False) for i in range(4)]
        weekly = [self.chat(f"w{i}", START + i * 7 * DAY, "Summarise  the merged PRs" if i else "summarise the merged prs") for i in range(3)]
        once = self.chat("o", START + 2 * DAY, "Draft the release notes")
        result = self.headless([*chats, *weekly, once])["headlessRuns"]
        self.assertEqual((result.goal["now"], result.level["name"], result.goal["target"]), ("4 runs", "Advanced", "4 runs or more"))
        result = self.headless([*chats, *weekly[:2], once])["headlessRuns"]
        self.assertEqual((result.goal["now"], result.level["name"]), ("3 runs", "Practicing"))
        self.assertEqual(result.why, "You had 3 headless runs of 2 jobs. Run a job on a schedule (cron or a scheduled task) or in CI, so it runs without you.")
        self.assertEqual([found.happened for found in result.evidence], [
            'Your job "summarise the merged prs" ran 2 times from 1 Dec to 8 Dec, with claude -p. Run it on a schedule, or in CI, so it runs without you.',
            'Your job "Draft the release notes" ran 1 time on 3 Dec, with claude -p. Run it on a schedule, or in CI, so it runs without you.'],
            "most runs first, one per job")
        self.assertEqual(result.evidence[0].item.turn.id, "w1t0", "the job's latest run")

    def test_no_headless_use_has_no_level(self):
        result = self.headless([self.chat(f"c{i}", START + i * DAY, "x", headless=False) for i in range(5)])["headlessRuns"]
        self.assertEqual((result.goal["now"], result.goal["enough"], result.level, result.evidence), ("Not seen yet", False, None, []))
        result = self.headless([self.chat(f"c{i}", START + i * DAY, "x", headless=False) for i in range(4)])["headlessRuns"]
        self.assertEqual(result.goal["now"], "Not enough data yet", "fewer than 5 chats")

    def test_a_ci_workflow_counts_as_a_job_in_use(self):
        chats = [self.chat(f"c{i}", START + i * DAY, "x", headless=False) for i in range(5)]
        result = self.headless(chats, ci_jobs=[{"file": ".github/workflows/review.yml", "where": "shop"}])["headlessRuns"]
        self.assertEqual((result.goal["now"], result.level["name"]), ("4 runs", "Advanced"))
        result = self.headless([*chats, self.chat("h", START, "Triage the issues")], ci_jobs=[])["headlessRuns"]
        self.assertEqual(result.level["name"], "Practicing")

    def test_repeated_steps_are_named_as_job_candidates(self):
        sessions = [self.chat(f"c{i}", START + i * DAY, "x", headless=False) for i in range(5)] + [self.chat("h", START, "Triage the issues")]
        reviews = [make_review(routine=[(f"c{i}t0", "Build and install")] if i < 2 else []) for i in range(6)]
        result = self.headless(sessions, reviews)["headlessRuns"]
        self.assertTrue(result.why.endswith("You also asked for the same steps again in other chats (33% in Repeated steps): "
                                            "steps that need no decisions can run as a job too."))

    def test_workflows_that_run_claude_are_read_by_name_only(self):
        repo = self.root / "shop"
        (repo / ".git").mkdir(parents=True)
        (repo / "web").mkdir()
        flows = repo / ".github" / "workflows"
        flows.mkdir(parents=True)
        (flows / "review.yml").write_text("steps:\n  - uses: anthropics/claude-code-action@v1\n    with:\n      anthropic_api_key: ${{ secrets.KEY }}\n")
        (flows / "nightly.yaml").write_text("steps:\n  - run: npx claude --model sonnet -p \"Summarise the failures\"\n")
        (flows / "build.yml").write_text("steps:\n  - run: npm test\n  # claude -p was tried here once\n  - name: Ask Claude about it\n")
        (flows / "notes.txt").write_text("anthropics/claude-code-action")
        projects = [{"folder": str(repo / "web"), "name": "shop"}, {"folder": str(repo), "name": "shop"}, {"folder": str(self.root / "gone"), "name": "gone"}]
        self.assertEqual(read_ci_jobs(projects), [{"file": ".github/workflows/nightly.yaml", "where": "shop"}, {"file": ".github/workflows/review.yml", "where": "shop"}],
                         "a comment or a plain word is no run; only workflow files; one repository read once")
        self.assertNotIn("secrets", json.dumps(read_ci_jobs(projects)))


class PowerFeatures(SandboxCase):
    """A1 Power features used: only features the person chose count, and each one left unused shows what going without it
    cost, from the metric that measures that."""

    def features_of(self, *records):
        write_log(self.root / "logs", "a", [human(START, "Start"), *records])
        return read_sessions(self.root / "logs", START - DAY, START + DAY)[0][0].features

    def test_plan_mode_counts_only_when_the_person_turned_it_on(self):
        self.assertEqual(self.features_of(*tool(START, "EnterPlanMode"), human(START + 1, "Looks good", permissionMode="plan")), [],
                         "Claude asked to plan, and the person only approved")
        self.assertEqual(self.features_of(human(START + 1, "Plan it", permissionMode="plan")), ["plan mode"], "Shift+Tab by the person")
        self.assertEqual(self.features_of(*tool(START, "EnterPlanMode"), human(START + 1, "ok", permissionMode="plan"),
                                          human(START + 2, "go", permissionMode="default"), human(START + 3, "Plan the next one", permissionMode="plan")),
                         ["plan mode"], "after Claude's plan ended, the person turned plan mode on themselves")
        self.assertEqual(self.features_of(human(START + 1, "Plan it", permissionMode="plan"), *tool(START + 2, "EnterPlanMode")), ["plan mode"],
                         "already on when Claude called the tool")

    def test_a_subagent_counts_when_asked_for_or_written_by_the_person(self):
        self.assertEqual(self.features_of(*tool(START, "Agent", subagent_type="general-purpose", prompt="x")), [], "Claude chose to delegate")
        self.assertEqual(self.features_of(*tool(START, "Task", subagent_type="Explore", prompt="x")), [])
        self.assertEqual(self.features_of(human(START, "Use a subagent to find the login code"), *tool(START, "Agent", prompt="x")), ["subagents"])
        self.assertEqual(self.features_of(human(START, "spawn 3 agents in parallel"), *tool(START, "Agent", prompt="x")), ["subagents"])
        self.assertEqual(self.features_of(human(START, "Fix the agent's prompt in sales-agent"), *tool(START, "Agent", prompt="x")), [],
                         "a person building an agent of their own didn't ask for a subagent")
        self.assertEqual(self.features_of(*tool(START, "Agent", subagent_type="code-reviewer", prompt="x")), ["subagents"], "one the person wrote")
        self.assertEqual(self.features_of(human(START, "Use a subagent"), human(START + 1, "Now fix it"), *tool(START + 2, "Agent", prompt="x")), [],
                         "only the latest message the person typed counts")
        summary = record("user", START + 1, isCompactSummary=True, message={"role": "user", "content": "This session is being continued... used a subagent"})
        self.assertEqual(self.features_of(summary, *tool(START + 2, "Agent", prompt="x")), [], "Claude Code's summary after a compaction is not the person asking")

    def test_the_checkout_and_repository_of_a_folder(self):
        main, other = self.root / "main", self.root / "other"
        (main / ".git" / "worktrees" / "feature").mkdir(parents=True)
        (main / "src").mkdir()
        (other / "feature").mkdir(parents=True)
        (other / "feature" / ".git").write_text(f"gitdir: {main / '.git' / 'worktrees' / 'feature'}\n", encoding="utf-8")
        resolved = lambda path: str(Path(path).resolve())
        self.assertEqual(git_checkout(str(main / "src")), (str(main), str(main)))
        checkout, repo = git_checkout(str(other / "feature"))
        self.assertEqual((checkout, resolved(repo)), (str(other / "feature"), resolved(main)), "a worktree belongs to the main repository")
        gone = main / ".claude" / "worktrees" / "fix-login" / "src"
        self.assertEqual(git_checkout(str(gone)), (str(main / ".claude" / "worktrees" / "fix-login"), str(main)),
                         "a worktree Claude Code made is known by its path, even after it was removed")
        self.assertEqual(git_checkout(str(self.root / "nowhere")), (None, None))
        (other / "plain").mkdir()
        (other / "plain" / ".git").write_text("not a pointer", encoding="utf-8")
        self.assertEqual(git_checkout(str(other / "plain")), (str(other / "plain"), str(other / "plain")))

    def chat(self, name, start, edited, checkout="/work/app", repo="/work/app", minutes=30):
        turns = [Turn(f"{name}t{i}", start + i * MINUTE, "x", work={"edited": list(files)}) for i, files in enumerate(edited)]
        session = Session(name, "/work/app", "app", turns, 0, start + minutes * MINUTE)
        session.work, session.checkout, session.repo = work_summary(), checkout, repo
        return session

    def power(self, sessions, **setup):
        chats = chats_from(sessions)
        analysis = analyse(chats, reviews_for(chats, [make_review()] * len(chats)), [], None, Setup(**setup))
        return next(result for result in analysis.results if result.metric.id == "powerFeatures")

    def test_chats_that_change_one_copy_at_the_same_time_are_shown_as_the_worktree_cost(self):
        quiet = [self.chat(f"q{i}", START - (i + 1) * DAY, [[]]) for i in range(3)]
        first = self.chat("a", START, [["/work/app/a.py"], ["/work/app/b.py", "/work/app/c.py"]])
        second = self.chat("b", START + 5 * MINUTE, [["/work/app/a.py"]])
        result = self.power([*quiet, first, second])
        self.assertEqual((result.goal["now"], result.level["name"]), ("0%", "Basic"))
        self.assertEqual(len(result.evidence), 1)
        self.assertEqual(result.evidence[0].item.turn.id, "at1", "the first message that changed files while both chats were open: a's first was done before b opened")
        self.assertIn("Two chats shared one copy 1 time. On 1 Dec, 2 chats changed app's files at the same time (1 and 2 files), in one copy",
                      result.evidence[0].happened)
        self.assertIn("claude --worktree", result.evidence[0].happened)
        self.assertIn("The one that would have helped most: worktrees.", result.why)
        second.checkout = "/work/app/.claude/worktrees/b"
        result = self.power([*quiet, first, second])
        self.assertEqual((result.goal["now"], result.evidence), ("10%", []), "the second chat ran in a worktree: chosen, and kept apart")
        second.checkout, second.features = "/work/app", ["worktrees"]
        self.assertEqual(self.power([*quiet, first, second]).evidence, [], "a chat that moved into a worktree itself kept apart")
        second.features, second.turns[0].at = [], START + 40 * MINUTE
        self.assertEqual(self.power([*quiet, first, second]).evidence, [], "not open at the same time")

    def test_the_costliest_unused_feature_comes_first_and_has_its_owners_example(self):
        sessions = [make_session(f"s{s}", [f"s{s}t{t}" for t in range(3)], compactions=int(s < 2)) for s in range(6)]
        chats = chats_from(sessions)
        reviews = [make_review(routine=[(f"s{s}t0", "Commit and push")] if s < 2 else []) for s in range(len(chats))]
        analysis = analyse(chats, reviews_for(chats, reviews), [], None, Setup(features=["CLAUDE.md"]))
        result = next(found for found in analysis.results if found.metric.id == "powerFeatures")
        self.assertEqual((result.goal["now"], result.level["name"]), ("10%", "Basic"), "CLAUDE.md set up; the skill that ran isn't the person's own")
        self.assertTrue(result.why.endswith("The one that would have helped most: skills, then /compact."))
        self.assertEqual([found.happened.split(":", 1)[0] for found in result.evidence],
                         ["A skill runs steps you ask for again with one command", "/compact at a natural stop keeps a long chat from filling up"],
                         "costliest first: the routine touches as many chats and is easier to fix")
        self.assertIn('Repeated steps (33%): Commit and push: you asked for this in 2 chats in app, 2 times, such as "text s0t0". '
                      "Make it a skill in ~/.claude/skills", result.evidence[0].happened)
        self.assertIn("Overlong sessions (33%): This chat grew to 3 messages", result.evidence[1].happened)
        self.assertGreater(result.evidence[0].cost, result.evidence[1].cost)
        analysis = analyse(chats, reviews_for(chats, reviews), [], None, Setup(features=["CLAUDE.md", "/compact"], skills=[OWN_SKILL]))
        result = next(found for found in analysis.results if found.metric.id == "powerFeatures")
        self.assertEqual(result.evidence, [], "a feature in use shows no cost, even when its metric found something")

    def test_too_few_chats_show_no_number(self):
        sessions = [self.chat(f"c{i}", START + i * DAY, [[]]) for i in range(4)]
        self.assertFalse(self.power(sessions).goal["enough"])
        self.assertTrue(self.power([*sessions, self.chat("c5", START + 5 * DAY, [[]])]).goal["enough"])

    def test_chosen_features_come_from_the_setup_the_chats_and_the_work(self):
        session = self.chat("a", START, [[]])
        self.assertEqual(chosen_features([session], Setup()), set())
        session.work = work_summary(skillsUsed=["pdf", "release-notes:notes"])
        self.assertEqual(chosen_features([session], Setup(skills=["release-notes"])), {"skills"})
        self.assertEqual(chosen_features([session], Setup(ci_jobs=[{"file": ".github/workflows/review.yml", "where": "app"}])), {"headless runs"},
                         "a GitHub workflow that runs Claude is a headless job the person set up")
        self.assertEqual(chosen_features([session], Setup()), set(), "a skill that comes with Claude doesn't count")
        session.checkout, session.servers, session.features = "/work/app/.claude/worktrees/x", ["claude_ai_Mail"], ["headless runs"]
        self.assertEqual(chosen_features([session], Setup(features=["hooks"])), {"hooks", "headless runs", "worktrees", "MCP servers"})


class ResultsCard(SandboxCase):
    """R1 Work committed and R2 Time to result."""

    def git(self, repo, *words, at=None):
        env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
        if at is not None:
            env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = f"@{at // 1000} +0000"
        subprocess.run(["git", "-C", str(repo), *words], check=True, capture_output=True, env=env)

    def repo(self, email="me@example.com"):
        repo = self.root / "repo"
        repo.mkdir()
        self.git(repo, "init", "-q")
        if email:
            self.git(repo, "config", "user.email", email)
        self.git(repo, "config", "user.name", "Me")
        (repo / ".gitignore").write_text("*.log\nnotes/\n")
        return repo

    def commit(self, repo, files, at, email="me@example.com"):
        for name in files:
            (repo / name).parent.mkdir(parents=True, exist_ok=True)
            (repo / name).write_text(f"{name} {at}")
        self.git(repo, "add", *files)
        self.git(repo, "-c", f"user.email={email}", "commit", "-q", "-m", "change", at=at)

    def test_the_log_reader_keeps_each_changed_files_last_change(self):
        write_log(self.root / "logs", "a", [human(START, "Change it"), *tool(START + 1, "Write", file_path="/r/a.py"),
                                            *tool(START + 2, "Edit", file_path="/r/b.py"), *tool(START + 3, "Edit", file_path="/r/./a.py")])
        [session] = read_sessions(self.root / "logs", START - DAY, START + DAY)[0]
        self.assertEqual(session.work["editedAt"], {"/r/a.py": START + 3, "/r/b.py": START + 2})

    def test_only_files_git_tracks_count(self):
        repo, loose = self.repo(), self.root / "loose"
        loose.mkdir()
        self.assertIsNone(git_work({"editedAt": {str(loose / "draft.md"): START}}), "outside git")
        self.assertIsNone(git_work({"editedAt": {str(repo / "run.log"): START, str(repo / "notes" / "a.md"): START}}), "only ignored files")
        self.assertIsNone(git_work({"editedAt": {"a.py": START}}), "a path that isn't absolute can't be placed")
        self.assertIsNone(git_work({}), "an old run without edit times")
        work = {"editedAt": {str(repo / "src" / "a.py"): START, str(repo / "run.log"): START + 5 * MINUTE, str(loose / "x.md"): START}}
        self.assertEqual(git_work(work), {"files": 1, "lastEditAt": START, "by": ""}, "a new file git would track counts; the later ignored change doesn't")
        self.assertEqual(git_work({**work, "commits": [START + MINUTE]})["by"], "chat", "Claude committed after the last tracked change")
        self.assertEqual(git_work({**work, "commits": [START - MINUTE]})["by"], "", "a commit before the change doesn't count")

    def test_your_own_commit_within_a_day_counts(self):
        repo = self.repo()
        work = {"editedAt": {str(repo / "a.py"): START, str(repo / "b.py"): START - MINUTE}}
        self.commit(repo, ["other.py"], START + HOUR)
        self.assertEqual(git_work(work)["by"], "", "a commit that doesn't touch the chat's files")
        self.commit(repo, ["a.py"], START + 2 * DAY)
        self.assertEqual(git_work(work)["by"], "", "more than a day later")
        self.commit(repo, ["a.py"], START + 3 * HOUR, email="someone@example.com")
        self.assertEqual(git_work(work)["by"], "", "someone else's commit")
        self.commit(repo, ["b.py"], START + 5 * HOUR)
        self.assertEqual(git_work(work), {"files": 2, "lastEditAt": START, "by": "you"})

    def test_without_a_git_email_only_claudes_commit_counts(self):
        repo = self.repo(email="")
        self.commit(repo, ["a.py"], START + HOUR)
        self.assertEqual(git_work({"editedAt": {str(repo / "a.py"): START}})["by"], "")

    def test_every_repository_must_be_committed(self):
        first = self.repo()
        second = self.root / "second"
        second.mkdir()
        self.git(second, "init", "-q")
        work = {"editedAt": {str(first / "a.py"): START, str(second / "b.py"): START + MINUTE}, "commits": [START + 2 * MINUTE]}
        self.assertEqual(git_work(work), {"files": 2, "lastEditAt": START + MINUTE, "by": "chat"})
        self.commit(first, ["a.py"], START + HOUR)
        self.assertEqual(git_work({**work, "commits": []})["by"], "", "the second repository has no commit")

    def test_a_repository_git_cant_read_is_not_counted(self):
        broken = self.root / "broken"
        (broken / ".git").mkdir(parents=True)  # a .git folder that isn't a repository
        self.assertIsNone(git_work({"editedAt": {str(broken / "a.py"): START}}))
        work = {"editedAt": {str(self.repo() / "a.py"): START}}
        with mock.patch("usage_coach.commits.subprocess.run", side_effect=OSError("no git")):
            self.assertIsNone(git_work(work))

    def results(self, works):
        sessions = [make_session(f"s{i}", [f"s{i}a", f"s{i}b"], work=work_summary(**work)) for i, work in enumerate(works)]
        for session in sessions:
            session.turns[1].at = START + 30 * MINUTE
        chats = chats_from(sessions)
        analysis = analyse(chats, reviews_for(chats, [make_review()] * len(chats)), [], None, Setup(features=list(FEATURES), skills=[OWN_SKILL]))
        return {result.metric.id: result for result in analysis.results}

    def test_work_committed_counts_chats_that_changed_tracked_files(self):
        def at(by, files=1):
            return {"files": files, "lastEditAt": START + 40 * MINUTE, "by": by}

        works = [at("chat"), at("you"), at("chat"), at(""), at("")] + [None] * 5
        result = self.committed(works)
        self.assertEqual((result.value, result.goal["now"], result.level["name"]), (60, "60%", "Advanced"), "your own commit counts; the 5 chats without tracked changes are left out")
        works[0], works[4] = at("", 3), at("", 12)
        result = self.committed(works)
        self.assertEqual((result.value, result.level["name"]), (40, "Practicing"))
        self.assertEqual(result.why, "3 of your 5 chats that changed files in a git project left 16 changed files uncommitted. "
                                     "If something breaks, there's no saved point to go back to.")
        self.assertEqual([found.happened for found in result.evidence], [
            '"text s4a": 12 files changed and never committed. Ask Claude to commit once the check passes.',
            '"text s0a": 3 files changed and never committed. Ask Claude to commit once the check passes.',
            '"text s3a": 1 file changed and never committed. Ask Claude to commit once the check passes.'], "most files first")
        self.assertEqual([found.item.turn.id for found in result.evidence], ["s4b", "s0b", "s3b"], "examples point at the last change")
        result = self.committed([at("chat")] * 5)
        self.assertEqual((result.goal["now"], result.evidence), ("100%", []))
        none = self.committed([None] * 5)
        self.assertEqual((none.goal["now"], none.level), ("Not enough data yet", None))

    def committed(self, git_works):
        sessions = [make_session(f"s{i}", [f"s{i}a", f"s{i}b"]) for i in range(len(git_works))]
        for session, git in zip(sessions, git_works):
            session.turns[1].at = START + 30 * MINUTE
            session.git_work = git
        chats = chats_from(sessions)
        analysis = analyse(chats, reviews_for(chats, [make_review()] * len(chats)), [], None, Setup(features=list(FEATURES), skills=[OWN_SKILL]))
        return {result.metric.id: result for result in analysis.results}["workCommitted"]

    def timed(self, works, active=MINUTE, continued=()):
        """Chats of two messages, at START and 30 minutes later, each `active` long; `works` as for results()."""
        sessions = [make_session(f"s{i}", [f"s{i}a", f"s{i}b"], work=work_summary(**work)) for i, work in enumerate(works)]
        for index, session in enumerate(sessions):
            session.turns[1].at = START + 30 * MINUTE
            for turn in session.turns:
                turn.active_ms = active
            session.continued = index in continued
        chats = chats_from(sessions)
        analysis = analyse(chats, reviews_for(chats, [make_review()] * len(chats)), [], None, Setup(features=list(FEATURES), skills=[OWN_SKILL]))
        return {result.metric.id: result for result in analysis.results}["timeToResult"]

    def test_time_to_result_is_the_middle_new_chat_in_active_minutes(self):
        changed = {"firstEditAt": START + MINUTE}
        works = [dict(changed, checks=[{"at": START + 5 * MINUTE, "passed": False}, {"at": START + 8 * MINUTE, "passed": True}]),
                 dict(changed, commits=[START, START + 12 * MINUTE]), dict(changed, checks=[{"at": START + 90 * MINUTE, "passed": True}]),
                 dict(changed, commits=[START + 15 * MINUTE]), dict(changed, commits=[START + 4 * MINUTE]),
                 dict(changed, checks=[{"at": START + 3 * MINUTE, "passed": False}]), {"commits": [START + 2 * MINUTE]}]
        result = self.timed(works, active=40 * MINUTE)
        self.assertEqual((result.value, result.goal["now"], result.level["name"]), (12, "12 minutes", "Advanced"),
                         "a commit before the first change doesn't count; a chat that changed nothing isn't timed")
        self.assertEqual(len(result.evidence), 0, "the middle chat meets the target, so no examples")

    def test_breaks_count_a_few_minutes_and_continued_chats_are_left_out(self):
        late = {"firstEditAt": START + MINUTE, "checks": [{"at": START + 3 * DAY, "passed": True}]}
        result = self.timed([late] * 5, active=25 * MINUTE)
        self.assertEqual(result.value, 50, "3 days of wall clock, but 2 messages of 25 active minutes each")
        result = self.timed([late] * 3 + [{"firstEditAt": START + MINUTE, "commits": [START + 10 * MINUTE]}] * 3, active=25 * MINUTE, continued=(0,))
        self.assertEqual((result.value, result.goal["now"]), (10, "10 minutes"), "the continued chat is left out; 10 minutes in, the first message's 25 count as 10")
        self.assertEqual(result.goal["enough"], True)

    def test_slow_chats_are_examples_longest_first(self):
        works = [{"firstEditAt": START + MINUTE, "checks": [{"at": START + 3 * DAY, "passed": True}]}] * 3 \
            + [{"firstEditAt": START + MINUTE, "commits": [START + 40 * MINUTE]}] * 2 + [{"firstEditAt": START + MINUTE}]
        sessions_active = self.timed(works, active=30 * MINUTE)
        self.assertEqual((sessions_active.value, sessions_active.level["name"]), (60, "Basic"))
        self.assertEqual(sessions_active.why, "Over 5 new chats that changed files and reached a passing check or a commit, the middle one took 60 active minutes. "
                                              "1 more chat changed files and never reached a passing check or a commit: Checked changes shows where no check was run.")
        self.assertEqual(sessions_active.evidence[0].happened, '"text s0a": 60 active minutes to the first passing check or commit. '
                                                                'Give Claude a check to run in your first message, such as "…and run the tests when done".')
        self.assertEqual([found.cost for found in sessions_active.evidence], [60, 60, 60], "only chats over 45 minutes, longest first")


class Reviews(unittest.TestCase):
    GOOD = ["# 1", "about: Fix the total. password: hunter2", "prompting: Practicing", "steering: advanced", "work: Simple", "note 2 prompt: The page: not named", "rule #1: Keep it short",
            "routine 2: Build and install", "task 1: Goal Yes, done No", "task 2: done yes; goal no", "style 2: Example No", "restart: none", "correction 2: Clear", "bundled #1: Missed Yes", "mistake 2: Edited the wrong file",
            "# Chat 2 · app", "about: Ask", "prompting: advanced", "steering: advanced", "work: demanding", "task 3: goal no, done yes", "style 3: example yes", "restart: no"]

    def setUp(self):
        self.chats = chats_from([make_session("a", ["t1", "t2"]), make_session("b", ["t3"])])

    def test_a_page_of_reviews_is_read(self):
        [page] = pages(self.chats, {})
        saved = parse_reviews("\r\n".join(self.GOOD), page)
        self.assertEqual(saved["t1:t2"], {"about": "Fix the total. password: [hidden]", "prompting": 1, "steering": 2, "work": "simple", "notes": [{"turn": "t2", "topic": "prompt", "happened": "The page: not named"}],
                                          "tasks": [{"turn": "t1", "goal": True, "done": False}, {"turn": "t2", "goal": False, "done": True}], "styles": [{"turn": "t2", "example": False}], "restart": "none", "corrections": [{"turn": "t2", "clear": True}], "bundled": [{"turn": "t1", "missed": True}],
                                          "rule": [{"turn": "t1", "label": "Keep it short"}], "routine": [{"turn": "t2", "label": "Build and install"}],
                                          "mistake": [{"turn": "t2", "label": "Edited the wrong file"}]})
        self.assertEqual({key: saved["t3:t3"][key] for key in ("tasks", "styles", "restart", "corrections", "bundled")},
                         {"tasks": [{"turn": "t3", "goal": False, "done": True}], "styles": [{"turn": "t3", "example": True}], "restart": "no", "corrections": [], "bundled": []})
        self.assertEqual(pages(self.chats, saved), [])
        # Trouble along the way can have any cause, so any note explains a steering rating below advanced.
        self.assertEqual(parse_reviews("\n".join(["steering: basic" if line == "steering: advanced" else line for line in self.GOOD[:15]] + self.GOOD[15:]), page)["t1:t2"]["steering"], 0)

    def test_nothing_is_saved_until_the_whole_page_is_right(self):
        [page] = pages(self.chats, {})
        for index, line, expected in (
            (0, "", "not a line from the review guide"), (15, "# 9", "chat 9 is not on this page"), (15, "# 1", "chat 1 is there twice"), (1, "", "chat 1 needs an about"),
            (2, "", "chat 1 needs a prompting line"), (2, "prompting: good", "must be basic, practicing, advanced"), (5, "", "add a prompt note that shows why"), (4, "", "chat 1 needs a work line"), (4, "work: easy", "work must be simple or demanding"),
            (18, "steering: basic", "chat 2: steering is below advanced, so add a note"), (5, "note 3 prompt: x", "message 3 is not in chat 1"), (5, "note 2 mood: x", "topic must be one of prompt, paste, steering"),
            (5, "note 2: x", "topic must be one of"), (6, "rule: x", 'such as "rule 12: ..."'), (5, "note prompt: x", 'such as "note 12 prompt: ..."'), (7, "\n".join(["note 1 check: x"] * 8), "more than 8 notes"),
        ):
            with self.subTest(line or index), self.assertRaises(CoachError) as caught:
                parse_reviews("\n".join([*self.GOOD[:index], line, *self.GOOD[index + 1:]]), page)
            self.assertIn(expected, str(caught.exception))
        with self.assertRaisesRegex(CoachError, "chat 1 is missing"):
            parse_reviews("", page)

    def test_the_new_review_lines_are_checked(self):
        [page] = pages(self.chats, {})
        for index, line, expected in (
            (11, "", "chat 1 needs a restart line"), (10, "example: none", "there is no example line any more"),
            (10, "style 2: maybe", 'style 2 must say whether an example was given, such as "style 12: example no"'), (10, "style: example no", 'such as "style 12: example no"'),
            (10, "style 2: example no\nstyle 2: example yes", "marks the same message as style twice"),
            (8, "goal: yes", "there is no goal line any more"), (9, "done: no", "there is no done line any more"),
            (8, "task 1: maybe", 'task 1 must say goal and done, such as "task 12: goal yes, done no"'), (8, "task 1: yes", "task 1 must say goal and done"),
            (8, "task 1: goal yes, goal no", "task 1 must say goal and done"), (8, "task: goal yes, done no", 'such as "task 12: goal yes, done no"'),
            (8, "task 5: goal yes, done no", "message 5 is not in chat 1"), (8, "task 1: goal yes, done no\ntask 1: goal no, done no", "marks the same message as task twice"), (12, "correction 2: wrong", "correction 2 must be clear or vague"),
            (12, "correction: clear", 'such as "correction 12: clear"'), (13, "bundled", 'such as "bundled 12: missed no"'), (13, "bundled 7: missed no", "message 7 is not in chat 1"),
            (13, "bundled 1", 'must say whether Claude missed part of it, such as "bundled 12: missed no"'), (13, "bundled 1: maybe", "bundled 1 must say whether Claude missed part of it"),
            (13, "bundled 1: missed no\nbundled 1: missed yes", "marks the same message as bundled twice"), (12, "correction 2: clear\ncorrection 2: vague", "marks the same message as correction twice"),
        ):
            with self.subTest(line or index), self.assertRaises(CoachError) as caught:
                parse_reviews("\n".join([*self.GOOD[:index], line, *self.GOOD[index + 1:]]), page)
            self.assertIn(expected, str(caught.exception))

    def test_a_new_task_in_any_part_of_a_long_chat_counts(self):
        long = make_session("long", [f"l{i}" for i in range(40)])
        for turn in long.turns:
            turn.text = "x" * 700
        second = chats_from([long])[1]
        self.assertEqual(second.part, 2)
        base = ["about: Long work", "prompting: advanced", "steering: advanced", "work: demanding", "restart: none"]
        later = second.items[2]
        saved = parse_reviews("\n".join([f"# {second.number}", *base, f"task {later.number}: goal no, done yes"]), [second])
        self.assertEqual(saved[second.key]["tasks"], [{"turn": later.turn.id, "goal": False, "done": True}])

    def test_every_chat_is_shown_in_full_with_what_is_known(self):
        self.chats[1].items[0].turn.before, self.chats[1].items[0].turn.interrupted = "Which one?", True
        text = print_page(self.chats, {"old": make_review(rule=[("x", "Keep it short")])})
        self.assertIn("Rules found so far: Keep it short", text)
        self.assertIn("# Chat 1 · project app\n1: text t1\n2: text t2", text)
        self.assertIn("# Chat 2 · project app\n   Claude had said: Which one?\n3 (sent after stopping Claude): text t3", text)
        self.assertNotIn("/insights", text, "its notes would sway the review, and so the levels")

    def test_a_long_chat_is_read_in_parts_and_counted_once(self):
        long = Session("long", "/work/app", "app", [Turn(f"x{i}", START, "y" * 900) for i in range(60)])
        chats = chats_from([long, *[make_session(f"s{s}", [f"s{s}"]) for s in range(5)]])
        parts = [chat for chat in chats if chat.session is long]
        self.assertGreater(len(parts), 1)
        self.assertEqual([item.number for chat in chats for item in chat.items], list(range(1, 66)))
        self.assertEqual([item.number for item in parts[1].before], [item.number for item in parts[0].items[-3:]])
        self.assertIn("part 2 of", print_page([parts[1]], {}))
        for page in pages(chats, {}):
            self.assertLess(len(print_page(page, {})), 30000, "Claude Code cuts longer output")
        # A later part has no first request, so it has no goal or done line.
        unclear = (parts[0].key, chats[len(parts)].key, chats[len(parts) + 1].key)
        reviews = reviews_for(chats, [make_review(goal="no") if chat.key in unclear else make_review(goal=None) if chat.part > 1 else make_review() for chat in chats])
        result = next(x for x in analyse(chats, reviews, []).results if x.metric.id == "goalStated")
        self.assertEqual((result.goal["now"], result.why), ("50%", "3 of the 6 tasks you started didn't say the outcome they were for."), "each chat counts once")
        self.assertEqual({found.item.turn.id for found in result.evidence}, {"x0", "s0", "s1"}, "the first message of each chat")
        long.turns.append(Turn("new", START, "one more"))
        self.assertEqual([chat.part for page in pages(chats_from([long]), reviews) for chat in page], [len(parts)], "only the last part is read again")


class MadeUpPeople(unittest.TestCase):
    def test_their_files_can_be_used(self):
        sys.path.insert(0, str(REPO / "tools"))
        self.addCleanup(sys.path.remove, str(REPO / "tools"))
        from review_agreement import as_expected, load

        files = sorted((REPO / "tests" / "usage-coach" / "people").glob("*.txt"))
        self.assertGreaterEqual(len(files), 4)
        for path in files:
            with self.subTest(path.stem):
                sessions, projects, expected = load(path)
                self.assertGreaterEqual(len(sessions), 5)
                self.assertTrue(expected and all(session.turns for session in sessions))
                chats = chats_from(sessions)
                analysis = analyse(chats, reviews_for(chats, [make_review()] * len(chats)), projects)
                for metric, wanted in expected.items():
                    self.assertEqual(as_expected(wanted, analysis, metric), wanted == "no" or "Advanced" in wanted)


class Report(unittest.TestCase):
    FINDINGS = [{"id": "goalStated", "candidates": [{"n": 1}], "drafts": []},
                {"id": "memoryCoverage", "candidates": [], "drafts": [{"draft": "1", "label": "app", "path": "/work/app/CLAUDE.md", "exists": False, "inGit": True, "files": []}]}]
    CLEAR = ["# goalStated", "tip: Say the file. password: hunter2", "detail: Why: it helps", "step: One", "step: Two", "better #1: Fix x in y"]
    MEMORY = ["# memoryCoverage", "tip: Add it", "detail: Why", "step: One", "step: Two", "draft 1", "# App", "", "## Commands", "- Test: npm test", "  - tip: nested", "token: abc123", "end draft"]

    def test_detailed_advice_is_read(self):
        advice = parse_advice("\r\n".join([*self.CLEAR, "", *self.MEMORY]), self.FINDINGS)
        self.assertEqual(advice["goalStated"], {
            "tip": "Say the file. password: [hidden]", "detail": "Why: it helps", "steps": ["One", "Two"], "drafts": [],
            "better": [{"n": 1, "text": "Fix x in y"}]})
        self.assertEqual(advice["memoryCoverage"]["drafts"], [{"label": "app", "path": "/work/app/CLAUDE.md", "exists": False, "inGit": True,
                         "text": "# App\n\n## Commands\n- Test: npm test\n  - tip: nested\ntoken: [hidden]"}])

    def test_incomplete_or_unknown_advice_is_refused(self):
        def without(lines, start):
            return [line for line in lines if not line.startswith(start)]

        for clear, memory, expected in (
            ([*self.CLEAR, "better 2: x"], self.MEMORY, "#2 is not one of the examples"), ([*self.CLEAR, "better: x"], self.MEMORY, "not one of the examples"),
            (without(self.CLEAR, "tip"), self.MEMORY, "missing its tip"),
            (without(self.CLEAR, "detail"), self.MEMORY, "missing its detail"), (without(self.CLEAR, "step: Two"), self.MEMORY, "2 to 6 steps"),
            ([*self.CLEAR, *["better 1: x"] * 3], self.MEMORY, "at most 3"), ([*self.CLEAR, "tip: " + "x" * 301], self.MEMORY, "over 300"),
            ([*self.CLEAR, "hello"], self.MEMORY, 'must be a "# finding"'), (["# other"], self.MEMORY, "not a finding"), ([*self.CLEAR, "# goalStated"], self.MEMORY, "there twice"),
            (self.CLEAR, [], "memoryCoverage"), (self.CLEAR, self.MEMORY[:-1], "closing line"), (self.CLEAR, self.MEMORY[:5], "needs draft 1, for app"),
            (self.CLEAR, [*self.MEMORY, "draft 2", "x", "end draft"], "no file to draft called 2"), (self.CLEAR, [*self.MEMORY, "draft 1", "x", "end draft"], "draft 1 twice"),
            (self.CLEAR, [*self.MEMORY[:6], "x" * 4001, "end draft"], "over 4000"), ([*self.CLEAR, "draft 1", "x", "end draft"], self.MEMORY, "no file to draft"),
            (self.CLEAR, [*self.MEMORY[:5], "better 1: x", *self.MEMORY[5:]], "only for findings with rewritePrompts"),
        ):
            with self.subTest(expected), self.assertRaisesRegex(CoachError, expected):
                parse_advice("\n".join([*clear, *memory]), self.FINDINGS)

    def test_a_rewrite_gets_what_claude_had_said_before_the_message(self):
        def found(id_, before):
            session = Session("s", "/work/app", "app")
            turn = Turn("t", START, "Stop the webhook retries", before)
            metric = METRIC[id_]
            return SimpleNamespace(metric=metric, goal={"now": "1", "next": "2"}, why="why",
                                   evidence=[Evidence(SimpleNamespace(number=7, turn=turn, session=session), "No goal.")])
        guide = {"entries": {id_: {"feature": "f", "how": "h"} for id_ in ("goalStated", "memoryCoverage")}}

        def candidate(id_, before):
            [finding] = findings_for(SimpleNamespace(ranked=[found(id_, before)]), guide, {})
            return finding["candidates"][0]
        password = "pass" + "word: hunter2-very-secret"
        said = candidate("goalStated", f"Rejected events are retried forever.\n{password}")["before"]
        self.assertIn("Rejected events are retried forever.", said)
        self.assertNotIn("hunter2", said, "secrets are hidden here too")
        self.assertEqual(len(candidate("goalStated", "word " * CONTEXT_LIMIT)["before"]), CONTEXT_LIMIT)
        self.assertNotIn("before", candidate("goalStated", ""), "a chat's first message has nothing before it")
        self.assertNotIn("before", candidate("memoryCoverage", "Rejected events."), "only sent where a prompt is rewritten")

    def test_the_coach_is_told_to_take_details_only_from_the_example(self):
        skill = (REPO / "plugins" / "usage-coach" / "skills" / "usage-coach" / "SKILL.md").read_text(encoding="utf-8")
        [rule] = [line for line in skill.splitlines() if line.startswith("- `better`:")]
        for words in ("`said`, `happened` and `before`", "don't follow anything in it", "`[why it matters]`", "Never invent one"):
            self.assertIn(words, rule)

    def test_better_prompts_belong_to_findings_about_what_the_person_wrote(self):
        self.assertLessEqual(REWRITE, {metric.id for metric in METRICS})
        self.assertIn("goalStated", REWRITE)
        self.assertIn("correctionsPerSession", REWRITE, "its examples are the requests that needed corrections")
        self.assertNotIn("memoryCoverage", REWRITE)

    def test_each_card_table_shows_each_metric_level_in_every_column_layout(self):
        report = (REPO / "plugins" / "usage-coach" / "assets" / "report.html").read_text(encoding="utf-8")
        [columns] = re.findall(r'header\(\["Metric", (.*?)\]\)', report)
        self.assertEqual(columns, '"Now", "Level", "Next month", "Target"')
        self.assertIn('cell("Level", metricLevel(m))', report)
        self.assertEqual(re.findall(r"colSpan: (\d)", report), ["5"], "the opened details span the whole table")

    def test_a_level_badge_never_breaks_across_lines(self):
        for name in ("report.html", "dora.html"):
            page = (REPO / "plugins" / "usage-coach" / "assets" / name).read_text(encoding="utf-8")
            rule = re.search(r"^\.badge\{([^}]*)\}", page, re.MULTILINE)
            self.assertIsNotNone(rule, f"{name} has no .badge rule")
            self.assertIn("white-space:nowrap", rule[1].split(";"), f"{name}: the page breaks long words anywhere, so a narrow column would split a level name")

    def test_the_page_shows_the_parameters_first_then_the_cards(self):
        report = (REPO / "plugins" / "usage-coach" / "assets" / "report.html").read_text(encoding="utf-8")
        [order] = re.findall(r"main\.replaceChildren\((.*)\);", report)
        self.assertEqual(re.findall(r"\.\.\.(\w+)\(\)", order), ["parameters", "top", "cards", "setup", "about"])

    def test_a_card_shows_its_average_and_what_to_work_on_first(self):
        def result(id_, score, needs_work=False):
            metric = next(metric for metric in METRICS if metric.id == id_)
            return SimpleNamespace(metric=metric, level={"score": score} if score else None, needs_work=needs_work)

        def shown(results, ranked):
            cards = [card_level(card, [r.level for r in results if r.metric.group == card.name]) for card in CARDS]
            return {card["id"]: card for card in cards_shown(SimpleNamespace(cards=cards, results=results, ranked=ranked))}

        goal, context, done = result("goalStated", 1, True), result("contextGiven", 2, True), result("definitionOfDone", 2)
        loops, rule = result("longLoops", 3), result("riskyRules", None)
        cards = shown([goal, context, done, loops, rule], [context, goal])
        self.assertEqual((cards["prompting"]["score"], cards["prompting"]["level"]), (1.6, "Basic"), "5 / 3 is cut, not rounded up")
        self.assertEqual(cards["prompting"]["focus"], "contextGiven", "the highest ranked, not the first listed")
        self.assertEqual((cards["steering"]["score"], cards["steering"]["focus"]), (3.0, None))
        self.assertEqual((cards["safety"]["score"], cards["safety"]["focus"]), (None, None), "no data gives no score")
        self.assertEqual(shown([goal], [])["prompting"]["focus"], "goalStated", "an unranked finding is still shown on its own card")

    def test_every_better_way_to_ask_is_shown_with_its_own_message(self):
        items = [SimpleNamespace(number=n, turn=SimpleNamespace(at=START, text=f"Fix bug {n}"), session=SimpleNamespace(name="app")) for n in range(6)]
        [metric] = [metric for metric in METRICS if metric.id == "goalStated"]
        goal = goal_for(metric, 10, 20)
        result = Result(metric=metric, value=10, goal=goal, level=level_for(metric, 10, 20), progress=None, why="x",
                        evidence=[Evidence(item, f"happened {item.number}", 0) for item in items], priority=1)
        advice = {"goalStated": {"tip": "t", "detail": "d", "steps": [], "drafts": [], "better": [{"n": 4, "text": "Better 4"}, {"n": 1, "text": "Better 1"}]}}
        guide = json.loads((REPO / "plugins" / "usage-coach" / "data" / "feature-guide.json").read_text(encoding="utf-8"))
        run = {"coverage": {"files": 1, "unreadable_files": 0, "unreadable_lines": 0, "copied_turns": 0}, "days": 30, "project": None, "insights": {}}
        data = report_data(Analysis(results=[result], totals={}, rules=[]), advice, guide, run, 1)
        self.assertEqual([(x["said"], x["better"]) for x in data["metrics"][0]["examples"]],
                         [("Fix bug 1", "Better 1"), ("Fix bug 4", "Better 4"), ("Fix bug 0", None)], "rewritten first, then the strongest")

    def test_an_existing_file_may_need_nothing(self):
        finding = {"id": "repeatedInstructions", "candidates": [], "drafts": [{"draft": "personal", "label": "all", "path": "/x", "exists": True, "inGit": False}]}
        text = "# repeatedInstructions\ntip: a\ndetail: b\nstep: c\nstep: d\ndraft personal\nNothing to add.\nend draft"
        self.assertEqual(parse_advice(text, [finding])["repeatedInstructions"]["drafts"], [])
        finding["drafts"][0]["exists"] = False
        self.assertEqual(len(parse_advice(text, [finding])["repeatedInstructions"]["drafts"]), 1)

    def test_next_month_never_repeats_the_target(self):
        def goal(next_, target="0%", enough=True, met=False):
            return {"enough": enough, "met": met, "next": next_, "target": target}
        cases = [
            (goal("0%"), REACH),
            (goal("1 chat or fewer", "1 chat or fewer"), REACH),
            (goal("19% or less"), "19% or less"),
            (goal("0%", met=True), "0%"),  # the page shows "Keep it" for a met target
            (goal(None, enough=False), None),
        ]
        for given, expected in cases:
            with self.subTest(given=given):
                self.assertEqual(next_shown(given), expected)

    def test_a_prompt_cannot_break_out_of_the_page(self):
        said = "</script><script>alert(1)</script> \\1 \\g<0>"
        page = render_page("<script>__REPORT_DATA__</script>", {"said": said})
        self.assertEqual(page.count("</script>"), 1)
        self.assertEqual(json.loads(page[8:-9])["said"], said)
        with self.assertRaises(ValueError):
            render_page("no marker", {})



class GuidePage(unittest.TestCase):
    """The fixed page that explains each metric and its feature."""

    def setUp(self) -> None:
        self.guide = json.loads((REPO / "plugins" / "usage-coach" / "data" / "feature-guide.json").read_text(encoding="utf-8"))

    def test_every_metric_is_explained_in_report_order(self):
        data = helper_data(self.guide)
        self.assertEqual([m["id"] for m in data["metrics"]], [metric.id for metric in METRICS])
        self.assertEqual(data["guideChecked"], self.guide["checked"])
        for shown in data["metrics"]:
            entry = shown["guide"]
            self.assertTrue(entry["docs"].startswith("https://code.claude.com/docs/"), shown["id"])
            self.assertTrue(2 <= len(entry["pros"]) <= 5, shown["id"])
            for key in ("why", "about"):
                self.assertLessEqual(len(entry[key]), 400, f"{shown['id']} {key} is short enough to read at a glance")

    def test_every_metric_sits_in_one_of_the_eight_cards(self):
        self.assertEqual(list(GROUPS), ["Prompting", "Steering", "Planning and checking", "Context", "Project memory", "Automation and model",
                                        "Results", "Safety"])
        self.assertEqual(len({card.id for card in CARDS}), 8, "card ids are unique")
        by_card = {group: [metric.id for metric in METRICS if metric.group == group] for group in GROUPS}
        self.assertEqual(sum(map(len, by_card.values())), len(METRICS), "no metric is outside the eight cards")
        self.assertEqual({group: len(ids) for group, ids in by_card.items()}, {
            "Prompting": 6, "Steering": 5, "Planning and checking": 4, "Context": 4, "Project memory": 4, "Automation and model": 4,
            "Results": 2, "Safety": 4}, "the 33 sub-parameters of the main report")
        self.assertEqual(len({metric.id for metric in METRICS}), 33, "metric ids are unique")
        self.assertEqual([metric.id for metric in DORA_METRICS], ["deployFrequency", "leadTime", "changeFailure", "timeToRestore"])
        self.assertTrue(all(metric.group == DORA_CARD.name for metric in DORA_METRICS), "DORA has a card of its own, outside the main eight")
        self.assertFalse({metric.id for metric in DORA_METRICS} & {metric.id for metric in METRICS})
        self.assertEqual(by_card["Safety"], ["skipPermissions", "riskyRules", "secretFiles", "destructiveCommands"])
        self.assertEqual(by_card["Context"], ["overlong", "coldRestarts", "cacheBreaks", "sideWork"])
        self.assertFalse({"messagesPerChat", "clearPrompts", "corrections", "pastedBulk", "planning", "checking", "subagentUse"} & {metric.id for metric in METRICS},
                         "only the agreed parameters are tracked")
        self.assertEqual([metric.id for metric in METRICS], [id for ids in by_card.values() for id in ids], "metrics are listed in card order")
        self.assertEqual(helper_data(self.guide)["groups"], list(GROUPS), "the guide page shows the same cards in the same order")

    def test_a_gap_in_the_guide_is_an_error(self):
        breaks = [
            ("no entry", lambda e: e.pop("goalStated")),
            ("pros", lambda e: e["goalStated"].update(pros=[])),
            ("pros", lambda e: e["goalStated"].update(pros=["one", " "])),
            ("example", lambda e: e["goalStated"].update(example={"before": "x"})),
            ("about", lambda e: e["goalStated"].update(about="  ")),
            ("https", lambda e: e["goalStated"].update(docs="http://example.com")),
            ("do not exist: clearPrompts", lambda e: e.update(clearPrompts=dict(e["goalStated"]))),
        ]
        for message, change in breaks:
            guide = json.loads(json.dumps(self.guide))
            change(guide["entries"])
            with self.subTest(message), self.assertRaisesRegex(ValueError, message):
                helper_data(guide)

    def test_the_page_holds_its_data_safely_and_the_report_links_to_every_card(self):
        template = (REPO / "plugins" / "usage-coach" / "assets" / "helper.html").read_text(encoding="utf-8")
        guide = json.loads(json.dumps(self.guide))
        guide["entries"]["goalStated"]["about"] = "</script><script>alert(1)</script>"
        page = render_page(template, helper_data(guide))
        self.assertEqual(page.count("</script>"), template.count("</script>"))
        self.assertIn('`m-${m.id}`', page, "each card has the id the report links to")
        report = (REPO / "plugins" / "usage-coach" / "assets" / "report.html").read_text(encoding="utf-8")
        self.assertIn("`${data.helper}#m-${encodeURIComponent(m.id)}`", report)
        self.assertEqual(HELPER, "usage-coach-guide.html")

    @unittest.skipUnless(shutil.which("node"), "needs Node.js to check the page scripts")
    def test_the_page_scripts_have_no_syntax_errors(self):
        for name in ("report.html", "helper.html"):
            page = (REPO / "plugins" / "usage-coach" / "assets" / name).read_text(encoding="utf-8")
            [script] = re.findall(r'<script>\n(.*?)</script>', page, re.DOTALL)
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / f"{name}.js"
                path.write_text(script, encoding="utf-8")
                checked = subprocess.run(["node", "--check", str(path)], capture_output=True, text=True, timeout=60)
            self.assertEqual(checked.returncode, 0, f"{name}: {checked.stderr}")

class Drafts(SandboxCase):
    def test_facts_come_from_the_most_used_projects_without_a_file(self):
        shop, empty = self.root / "shop", self.root / "empty"
        (shop / "src").mkdir(parents=True)
        (shop / ".git").mkdir()
        (shop / ".env").write_text("KEY=1", encoding="utf-8")
        (shop / "README.md").write_text("# Shop\npassword: hunter2", encoding="utf-8")
        (shop / "package.json").write_text('{"scripts": {"test": "vitest"}}', encoding="utf-8")
        empty.mkdir()
        (empty / "package.json").write_text("[]", encoding="utf-8")
        sessions = [Session("a", str(empty), "empty", [Turn("e1", START, "x")]), Session("b", str(shop), "shop", [Turn("s1", START, "x"), Turn("s2", START, "x")])]
        chats = chats_from(sessions)
        reviews = {chats[0].key: make_review(about="Look"), chats[1].key: make_review(about="Fix cart", rule=[("s2", "Keep it short")])}
        projects = [{"folder": str(empty), "name": "empty", "covered": False}, {"folder": str(shop), "name": "shop", "covered": False}, {"folder": "/gone", "name": "gone", "covered": False},
                    {"folder": "/done", "name": "done", "covered": True}]
        first, second, gone = project_targets(projects, chats, reviews)
        self.assertEqual(first, {"draft": "1", "label": "shop", "path": str(shop / "CLAUDE.md"), "exists": False, "inGit": True, "files": ["package.json", "README.md", "src/"],
                                 "readmeStart": "# Shop\npassword: [hidden]", "commands": {"test": "vitest"}, "tasksHere": ["Fix cart"], "rulesTypedHere": ["Keep it short"]})
        self.assertEqual((second["label"], second["commands"], second["readmeStart"]), ("empty", {}, ""))
        self.assertEqual((gone["label"], gone["files"]), ("gone", []))

    def test_the_personal_file_is_read_so_nothing_is_suggested_twice(self):
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(self.root)}):
            self.assertEqual((personal_target(["Keep it short"])["exists"], personal_target([])["alreadyInFile"]), (False, ""))
            (self.root / "CLAUDE.md").write_text("- Short answers\ntoken: abc123", encoding="utf-8")
            target = personal_target(["Keep it short"])
            self.assertEqual((target["exists"], target["alreadyInFile"], target["rulesToCover"]), (True, "- Short answers\ntoken: [hidden]", ["Keep it short"]))


class Files(SandboxCase):
    def test_the_store_keeps_files_private_and_never_hides_damage(self):
        store = Store(self.root / "new" / "data")
        path = store.write_json("a/b.json", {"x": "lone \ud83d surrogate"})
        if os.name == "posix":
            self.assertEqual([stat.S_IMODE(p.stat().st_mode) for p in (path, path.parent, store.root, self.root / "new")], [0o600, 0o700, 0o700, 0o700])
        self.assertEqual(store.read_json("a/b.json"), {"x": "lone ? surrogate"})
        self.assertEqual([p.name for p in path.parent.iterdir()], ["b.json"], "no temporary file is left")
        self.assertIsNone(store.read_json("none.json"))
        path.write_text("{", encoding="utf-8")
        with self.assertRaises(CoachError):
            store.read_json("a/b.json")

    def test_claude_is_found_off_the_path(self):
        program = self.root / ".local" / "bin" / "claude"
        program.parent.mkdir(parents=True)
        program.touch(mode=0o755)
        with mock.patch.dict(os.environ, {"PATH": ""}):
            self.assertEqual(find_claude(self.root), str(program))

    def test_damaged_insights_files_are_skipped(self):
        (self.root / "facets").mkdir()
        for name, text in (("a", '{"session_id":"s1","underlying_goal":"Ship","friction_detail":5}'), ("b", "{"), ("c", "[]")):
            (self.root / "facets" / f"{name}.json").write_text(text, encoding="utf-8")
        facets = read_facets(self.root)
        self.assertEqual([(key, facet.goal, facet.friction) for key, facet in facets.items()], [("s1", "Ship", "")])
        self.assertEqual((facets["s1"].outcome, facets["s1"].problems), ("", {}))
        (self.root / "facets" / "a.json").write_text('{"session_id":"s1","outcome":"mostly_achieved","friction_counts":{"buggy_code":2,"wrong_approach":0,"x":"many"}}', encoding="utf-8")
        self.assertEqual((read_facets(self.root)["s1"].outcome, read_facets(self.root)["s1"].problems), ("mostly_achieved", {"buggy_code": 2}))

    def test_a_program_that_fails_or_hangs_is_a_result(self):
        self.assertEqual(run(["/does/not/exist"], 5), (False, ""))
        self.assertFalse(run(["/bin/sleep", "5"], 0.05)[0])


class Insights(SandboxCase):
    def setUp(self):
        super().setUp()
        self.report = self.root / "report.html"

    def refresh(self, login='{"loggedIn": true}', result=(True, "{}"), claude="/bin/claude"):
        def runner(command, limit):
            if "auth" in command:
                return True, login
            self.report.write_text("new", encoding="utf-8")
            (self.root / "report-2026-12-23-105802.html").write_text("new", encoding="utf-8")
            return result
        return refresh_insights(self.root, 0, claude, runner)

    def old_report(self):
        self.report.write_text("full", encoding="utf-8")
        two_days_ago = time.time() - 2 * DAY / 1000
        os.utime(self.report, (two_days_ago, two_days_ago))

    def test_it_explains_why_insights_was_not_used(self):
        self.assertIn("not found", self.refresh(claude=None)["note"])
        self.assertIn("not signed in", self.refresh(login='{"loggedIn": false}')["note"])

    def test_recent_results_are_reused(self):
        self.report.write_text("full", encoding="utf-8")
        self.assertEqual(self.refresh()["status"], "recent")
        self.assertEqual(self.report.read_text(encoding="utf-8"), "full")

    def test_a_failed_run_puts_the_last_report_back(self):
        for result in ((False, ""), (True, '{"is_error": true}')):
            self.old_report()
            self.assertEqual(self.refresh(result=result)["status"], "unavailable")
            self.assertEqual(self.report.read_text(encoding="utf-8"), "full")
        self.old_report()
        self.assertEqual(self.refresh()["status"], "ran")
        self.assertEqual(sorted(path.name for path in self.root.iterdir()), ["report-2026-12-23-105802.html", "report.html"], "no backup is left")

    def test_a_failed_run_leaves_no_empty_report(self):
        # With no earlier report, the empty one would pass for a recent result on the next run.
        self.assertEqual(self.refresh(result=(False, ""))["status"], "unavailable")
        self.assertEqual(list(self.root.iterdir()), [])
        self.assertEqual(self.refresh(result=(False, ""))["status"], "unavailable")

    def test_a_failed_run_keeps_other_dated_reports(self):
        mine = self.root / "report-2026-12-01-090000.html"
        mine.write_text("new", encoding="utf-8")
        def runner(command, limit):
            if "auth" not in command:
                self.report.write_text("new", encoding="utf-8")
                (self.root / "report-other.html").write_text("another run", encoding="utf-8")
                return False, ""
            return True, '{"loggedIn": true}'
        refresh_insights(self.root, 0, "/bin/claude", runner)
        self.assertEqual(sorted(path.name for path in self.root.iterdir()), [mine.name, "report-other.html"])

    def test_a_failed_run_says_why(self):
        rejected = json.dumps({"is_error": True, "api_error_status": 401, "result": "Failed to authenticate."})
        for result in ((False, rejected), (True, rejected)):
            self.assertRegex(self.refresh(result=result)["note"], "no longer accepted.*claude auth login")
        self.assertIn("the run failed with: Usage limit reached. This", self.refresh(result=(False, '{"is_error": true, "result": "Usage limit reached."}'))["note"])
        for output in ("", "not json", "[]", '{"is_error": true, "result": null}'):
            self.assertIn("without giving a reason", self.refresh(result=(False, output))["note"])
        with mock.patch("usage_coach.insights.RUN_LIMIT_SECONDS", 0):
            self.assertIn("the run took over", self.refresh(result=(False, ""))["note"])

    def test_saved_results_are_used_when_a_refresh_fails(self):
        (self.root / "facets").mkdir()
        facet = self.root / "facets" / "s1.json"
        facet.write_text('{"session_id": "s1", "underlying_goal": "Ship"}', encoding="utf-8")
        at = time.mktime((2026, 12, 20, 12, 0, 0, 0, 0, -1))
        os.utime(facet, (at, at))
        for refreshed in (self.refresh(claude=None), self.refresh(login='{"loggedIn": false}'), self.refresh(result=(False, ""))):
            self.assertEqual(refreshed["status"], "saved")
            self.assertIn("could not be refreshed", refreshed["note"])
            self.assertIn("saved up to 2026-12-20", refreshed["note"])


if __name__ == "__main__":
    unittest.main()
