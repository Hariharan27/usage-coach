"""How a chat did its work: edits, reading and planning first, checks, commits, searches and risky commands."""
from __future__ import annotations

import json
import tempfile
import unittest
from unittest import mock

from helpers import MINUTE, human, record, reply, tool, typed_skill

from usage_coach import work
from usage_coach.work import CHECK, WorkWatch, failure_in, is_code

START = 1796115600000  # 1 December 2026


def call(at, name, call_id=None, **given):
    """A tool call with no result yet."""
    return record("assistant", at, message={"role": "assistant", "content": [
        {"type": "tool_use", "id": call_id or f"lone-{at}-{name}", "name": name, "input": given}]})


def result(at, call_id, failed=None):
    part = {"type": "tool_result", "tool_use_id": call_id, "content": "x"}
    if failed is not None:
        part["is_error"] = failed
    return record("user", at, message={"role": "user", "content": [part]})


def bash(at, command, failed=False):
    return tool(at, "Bash", failed=failed, command=command)


def watch(*groups):
    """Feeds records (or lists of records) in order and returns the summary."""
    watcher = WorkWatch()
    for item in groups:
        for one in item if isinstance(item, list) else [item]:
            watcher.see(one, START)
    return watcher.summary()


def at_times(*pairs):
    """Feeds (time, records) pairs, so each record carries its own time."""
    watcher = WorkWatch()
    for at, item in pairs:
        for one in item if isinstance(item, list) else [item]:
            watcher.see(one, at)
    return watcher.summary()


class Edits(unittest.TestCase):
    def test_edited_in_order_without_duplicates(self):
        summary = at_times((START, tool(START, "Write", file_path="b.py")), (START + 1, tool(START + 1, "Edit", file_path="a.py")),
                           (START + 2, tool(START + 2, "MultiEdit", file_path="./b.py")),
                           (START + 3, tool(START + 3, "NotebookEdit", notebook_path="n.ipynb")))
        self.assertEqual(summary["edited"], ["b.py", "a.py", "n.ipynb"])
        self.assertEqual((summary["firstEditAt"], summary["lastEditAt"]), (START, START + 3))

    def test_a_file_shown_with_a_shell_command_is_opened(self):
        def opened(command, cwd="/work/app"):
            watcher = WorkWatch()
            request = watcher.typed(START)
            watcher.see(dict(call(START, "Bash", command=command), cwd=cwd), START)
            return request["opened"]

        for command in ("cat src/a.py", "sed -n 1,80p /work/app/src/a.py", "head -50 ./src/a.py", "cd x; tail -f src/a.py"):
            with self.subTest(command):
                self.assertTrue(opened(command))
        for command in ("ls src", "python3 src/a.py", "cat $FILE", "echo src/a.py", "grep -n def src/a.py", "rg foo src/a.py"):
            with self.subTest(command):
                self.assertFalse(opened(command), "a search finds where to look; it doesn't open the file")

    def test_no_edits(self):
        summary = watch(tool(START, "Read", file_path="a.py"), reply(START, "done"))
        self.assertEqual((summary["edited"], summary["firstEditAt"], summary["lastEditAt"]), ([], None, None))


class CodeAndChecks(unittest.TestCase):
    """When each message's round last changed a code file, and when its tests, lints and builds ran."""

    def run_log(self, *timed):
        watcher, requests = WorkWatch(), []
        for at, item in timed:
            for one in item if isinstance(item, list) else [item]:
                watcher.see(one, at)
                if one.get("origin") == {"kind": "human"}:
                    requests.append(watcher.typed(at))
        return requests

    def test_only_program_files_are_code(self):
        for path in ("a.py", "src/App.TSX", "db/schema.sql", "run.sh", "x.go"):
            with self.subTest(path):
                self.assertTrue(is_code(path))
        for path in ("README.md", "page.html", "site.css", "package.json", "ci.yaml", "notes.txt", "Makefile"):
            with self.subTest(path):
                self.assertFalse(is_code(path))

    def test_each_round_keeps_its_last_code_change_and_its_checks(self):
        first, second = self.run_log(
            (START, human(START, "fix it")), (START + 1, tool(START + 1, "Edit", file_path="/w/a.py")),
            (START + 2, tool(START + 2, "Bash", command="python3 -m pytest -q")), (START + 3, tool(START + 3, "Edit", file_path="/w/b.ts")),
            (START + 4, tool(START + 4, "Edit", file_path="/w/README.md")),
            (START + 5, human(START + 5, "now the docs")), (START + 6, tool(START + 6, "Write", file_path="/w/guide.md")),
            (START + 7, tool(START + 7, "Bash", command="python3 gen.py")))
        self.assertEqual((first["codeChangedAt"], first["checks"]), (START + 3, [{"at": START + 2, "passed": True}]), "a doc change after the code doesn't move it")
        self.assertEqual((second["codeChangedAt"], second["checks"]), (None, []), "running a script is not a check")

    def test_a_check_fails_when_its_output_says_so_even_through_a_pipe(self):
        def last(said, failed=False):
            [request] = self.run_log((START, human(START, "test it")), (START + 1, tool(START + 1, "Bash", failed=failed, said=said, command="pytest -q | tail -3")))
            return request["checks"][-1]

        self.assertEqual(last("4 failed, 668 passed, 1 warning in 3.77s"), {"at": START + 1, "passed": False, "says": "4 failed, 668 passed, 1 warning in 3.77s"})
        self.assertEqual(last([{"type": "text", "text": "ok\nFAILED tests/test_a.py::test_one - assert 1 == 2"}])["says"], "FAILED tests/test_a.py::test_one - assert 1 == 2")
        self.assertEqual(last("x", failed=True), {"at": START + 1, "passed": False}, "a failed command fails without a line to show")
        self.assertEqual(last("724 passed in 4.34s"), {"at": START + 1, "passed": True})

    def test_failure_lines(self):
        for text in ("1 failed, 42 passed in 0.14s", "1 warning, 1 error in 1.15s", "src/a.tsx(115,33): error TS2322: Type 'x'",
                     "Tests:       2 failed, 10 passed, 12 total", "npm ERR! code ELIFECYCLE", "[INFO] BUILD FAILURE", "FAIL\tgithub.com/x/y\t0.2s",
                     "error[E0308]: mismatched types\nerror: could not compile `app`", "Traceback (most recent call last):\n  File \"a.py\"",
                     "FAILED (failures=2)", "✖ 3 problems (3 errors, 0 warnings)"):
            with self.subTest(text):
                self.assertIsNotNone(failure_in(text))
        for text in ("12 passed in 0.5s", "0 failed", "Found 0 errors. Watching for file changes.", "Success: no issues found in 3 source files",
                     "All checks passed!", "BUILD SUCCESS", "ok  \tgithub.com/x/y\t0.2s", "test_error_handling PASSED", ""):
            with self.subTest(text):
                self.assertIsNone(failure_in(text))
        self.assertEqual(len(failure_in("1 failed " + "x" * 200)), 80, "a long line is cut short")


class Planning(unittest.TestCase):
    """Whether plan mode was on before the first change of each message's round. Records are fed as the log reader does: a
    typed message is seen first, then starts its own request."""

    def run_log(self, *items):
        watcher, requests = WorkWatch(), []
        for item in items:
            for one in item if isinstance(item, list) else [item]:
                watcher.see(one, START)
                if one.get("origin") == {"kind": "human"}:
                    requests.append(watcher.typed(START, planning=one.get("permissionMode") == "plan"))
        return requests

    def test_a_message_typed_in_plan_mode_plans_its_own_round_only(self):
        first, second = self.run_log(human(START, "look around"), reply(START, "ok"), human(START, "plan it", permissionMode="plan"),
                                     tool(START, "Edit", file_path="a.py"))
        self.assertEqual((first["plan"], second["plan"], second["edited"]), (False, True, ["a.py"]))

    def test_plan_mode_tools_and_results_before_the_first_change(self):
        [request] = self.run_log(human(START, "go"), tool(START, "ExitPlanMode", plan="steps"), tool(START, "Edit", file_path="a.py"))
        self.assertTrue(request["plan"])
        planned_result = [dict(one, permissionMode="plan") for one in tool(START, "Read", file_path="a.py")]
        [request] = self.run_log(human(START, "go"), planned_result, tool(START, "Edit", file_path="a.py"))
        self.assertTrue(request["plan"], "a tool result logged in plan mode")

    def test_plan_mode_after_the_first_change_does_not_count(self):
        [request] = self.run_log(human(START, "go"), tool(START, "Write", file_path="a.py"), tool(START, "EnterPlanMode"),
                                 tool(START, "Edit", file_path="b.py"))
        self.assertEqual((request["plan"], request["edited"]), (False, ["a.py", "b.py"]))

    def test_each_round_lists_its_own_files_once(self):
        first, second = self.run_log(human(START, "a"), tool(START, "Edit", file_path="a.py"), tool(START, "Edit", file_path="./a.py"),
                                     human(START, "b"), tool(START, "Write", file_path="b.py"), tool(START, "Edit", file_path="a.py"))
        self.assertEqual((first["edited"], second["edited"]), (["a.py"], ["b.py", "a.py"]))


class Checks(unittest.TestCase):
    def test_passed_failed_and_no_result(self):
        summary = at_times((START, bash(START, "pytest -q")), (START + 1, bash(START + 1, "npm run lint", failed=True)),
                           (START + 2, call(START + 2, "Bash", command="cargo test")))
        self.assertEqual(summary["checks"], [{"at": START, "passed": True}, {"at": START + 1, "passed": False},
                                             {"at": START + 2, "passed": False}])

    def test_missing_is_error_means_passed(self):
        summary = watch(call(START, "Bash", "c1", command="go test ./..."), result(START, "c1"))
        self.assertEqual(summary["checks"], [{"at": START, "passed": True}])

    def test_result_from_other_call_does_not_pass_a_check(self):
        summary = watch(call(START, "Bash", "c1", command="make test"), result(START, "other"))
        self.assertEqual(summary["checks"], [{"at": START, "passed": False}])

    def test_check_commands(self):
        for command in ["pytest", "python3 -m pytest tests", "python -m unittest discover -s tests", "npm test", "yarn build",
                        "pnpm run typecheck", "bun test", "npx jest --ci", "vitest run", "mocha", "go build ./...", "go vet ./...",
                        "cargo clippy", "cargo check", "make -C app check", "mvn -q verify", "./gradlew build", "gradle test",
                        "tsc --noEmit", "eslint .", "ruff check .", "flake8", "mypy src", "pylint pkg", "black --check .",
                        "dotnet test", "swift build", "xcodebuild -scheme App test", ".venv/bin/pytest",
                        "./node_modules/.bin/jest", "uv run pytest", "CI=1 npm test", "sudo make build", "timeout 60 pytest"]:
            with self.subTest(command=command):
                self.assertEqual(len(watch(bash(START, command))["checks"]), 1)

    def test_check_inside_chain(self):
        self.assertEqual(len(watch(bash(START, "cd app && npm install && npm test"))["checks"]), 1)

    def test_not_checks(self):
        for command in ["ls -la", "npm install", "black .", "ruff format .", "git status", "echo pytest", "cat Makefile", "go run ."]:
            with self.subTest(command=command):
                self.assertEqual(watch(bash(START, command))["checks"], [])

    def test_regex_is_compiled_at_module_level(self):
        self.assertIsNotNone(CHECK.match("pytest"))


class Commits(unittest.TestCase):
    def test_successful_commits_only(self):
        summary = at_times((START, bash(START, 'git commit -m "x"')), (START + 1, bash(START + 1, "git commit -am y", failed=True)),
                           (START + 2, bash(START + 2, "git add . && git -C repo commit --amend --no-edit")),
                           (START + 3, call(START + 3, "Bash", command="git commit -m z")))
        self.assertEqual(summary["commits"], [START, START + 2])

    def test_not_commits(self):
        for command in ["git log --grep commit", "echo git commit", "git status"]:
            with self.subTest(command=command):
                self.assertEqual(watch(bash(START, command))["commits"], [])


class Searches(unittest.TestCase):
    def test_tools_and_commands(self):
        summary = watch(tool(START, "Grep", pattern="x"), tool(START, "Glob", pattern="*.py"), bash(START, "rg foo"),
                        bash(START, "cat a | grep b"), bash(START, "cd src; find . -name x"), bash(START, "/usr/bin/ag x"),
                        bash(START, "ack y"), bash(START, "ls"), bash(START, "echo grep"))
        self.assertEqual(summary["searches"], 7)

    def test_one_count_per_call(self):
        self.assertEqual(watch(bash(START, "grep a f | grep b"))["searches"], 1)



class SideWork(unittest.TestCase):
    """What Claude's own looking around added to the main chat for each request (X6)."""

    def feed(self, watcher, *groups):
        for group in groups:
            for one in group:
                watcher.see(one, START)

    def test_searches_and_reads_add_their_output_to_their_own_request(self):
        watcher = WorkWatch()
        first = watcher.typed(START)
        self.feed(watcher, tool(START, "Grep", said="a" * 900, pattern="x"), bash(START, "rg foo"), tool(START, "Read", said="b" * 50, file_path="/w/../w/a.py"),
                  tool(START, "Read", said="c" * 70, file_path="/w/a.py"), tool(START, "Read", said=[{"type": "image", "source": {}}, {"type": "text", "text": "dd"}], file_path="/w/shot.png"))
        second = watcher.typed(START + MINUTE)
        self.feed(watcher, tool(START, "Glob", said="e" * 30, pattern="*.py"))
        self.assertEqual((first["searches"], first["reads"], first["lookedChars"]), (2, 3, {"": 901, "/w/a.py": 120, "/w/shot.png": work.IMAGE_CHARS + 2}),
                         "one file read twice adds up; an image counts as IMAGE_CHARS")
        self.assertEqual((second["searches"], second["lookedChars"]), (1, {"": 30}))

    def test_shell_viewers_are_reads_of_their_files(self):
        for command, reads, key in (("cat /w/a.py", 1, "/w/a.py"), ("sed -n 1,40p /w/a.py", 1, "/w/a.py"), ("head -n 20 /w/a.py", 1, "/w/a.py"),
                                    ("cat /w/a.py /w/b.py", 2, ""), ("grep -n x /w/a.py | head -5", 0, ""), ("ls /w", 0, None)):
            with self.subTest(command):
                watcher = WorkWatch()
                request = watcher.typed(START)
                self.feed(watcher, tool(START, "Bash", said="z" * 10, command=command))
                self.assertEqual(request["reads"], reads)
                self.assertEqual(request["lookedChars"], {} if key is None else {key: 10}, "a search's output counts once, with the search")

    def test_a_result_that_comes_after_the_next_message_stays_with_its_request(self):
        watcher = WorkWatch()
        first = watcher.typed(START)
        watcher.see(call(START, "Grep", call_id="slow", pattern="x"), START)
        second = watcher.typed(START + MINUTE)
        watcher.see(record("user", START, message={"role": "user", "content": [{"type": "tool_result", "tool_use_id": "slow", "content": "x" * 40}]}), START)
        self.assertEqual((first["lookedChars"], second["lookedChars"]), ({"": 40}, {}))

    def test_a_subagent_counts_for_the_request_it_ran_in(self):
        watcher = WorkWatch()
        first = watcher.typed(START)
        self.feed(watcher, tool(START, "Agent", prompt="find x"))
        second = watcher.typed(START + MINUTE)
        self.feed(watcher, tool(START, "Grep", pattern="x"))
        self.assertEqual((first["subagent"], second["subagent"]), (True, False))


class RequestWork(unittest.TestCase):
    """What Claude did for each message: whether it touched files, and the searches it ran before it opened one."""

    def feed(self, watcher, *items):
        for item in items:
            for one in item if isinstance(item, list) else [item]:
                watcher.see(one, START)

    def test_searches_count_until_a_file_is_opened(self):
        watcher = WorkWatch()
        request = watcher.typed(START)
        self.feed(watcher, tool(START, "Grep", pattern="x"), bash(START, "rg foo"), tool(START, "Glob", pattern="*.py"),
                  tool(START, "Read", file_path="/a.py"), tool(START, "Grep", pattern="y"))
        self.assertEqual(request, {"files": True, "opened": True, "searchesFirst": 3, "edited": [], "plan": False, "codeChangedAt": None, "checks": [],
                                   "searches": 4, "reads": 1, "lookedChars": {"": 4, "/a.py": 1}, "subagent": False},
                         "the search after the file was opened doesn't count first, but all four added to the chat")

    def test_each_message_starts_its_own_record(self):
        watcher = WorkWatch()
        first = watcher.typed(START)
        self.feed(watcher, tool(START, "Edit", file_path="/a.py", old_string="a", new_string="b"))
        second = watcher.typed(START + MINUTE)
        self.feed(watcher, reply(START + MINUTE, "Done"))
        self.assertEqual((first["files"], first["searchesFirst"]), (True, 0))
        self.assertEqual(first["edited"], ["/a.py"])
        self.assertEqual(second, {"files": False, "opened": False, "searchesFirst": 0, "edited": [], "plan": False, "codeChangedAt": None, "checks": [],
                                  "searches": 0, "reads": 0, "lookedChars": {}, "subagent": False}, "an answer with no tools did no file work")

    def test_shell_commands_open_or_search(self):
        for command, expected in (("cat src/a.py", (True, True, 0)), ("grep -r foo src", (True, False, 1)), ("ls", (False, False, 0)),
                                  ("find . -name x | head", (True, False, 1))):
            with self.subTest(command):
                watcher = WorkWatch()
                request = watcher.typed(START)
                self.feed(watcher, bash(START, command))
                self.assertEqual((request["files"], request["opened"], request["searchesFirst"]), expected)


class Delegation(unittest.TestCase):
    def test_agent_and_task(self):
        for name, expected in (("Agent", True), ("Task", True), ("Read", False)):
            with self.subTest(name):
                watcher = WorkWatch()
                request = watcher.typed(START)
                for one in tool(START, name, prompt="x", file_path="a"):
                    watcher.see(one, START)
                self.assertEqual(request["subagent"], expected)


class Destructive(unittest.TestCase):
    def kinds(self, command):
        return [entry["kind"] for entry in watch(bash(START, command))["destructive"]]

    def test_rm_flag_forms(self):
        for command in ["rm -rf src", "rm -fr src", "rm -r -f src", "rm -Rf src", "rm --recursive --force src",
                        "rm -rf ~/stuff", "rm -rf /", 'rm -rf "$DIR"', "rm -rf $HOME/x", "sudo rm -rf /opt/app", "cd x && rm -rf docs"]:
            with self.subTest(command=command):
                self.assertEqual(self.kinds(command), ["rm -rf"])

    def test_rm_without_both_flags(self):
        for command in ["rm -r build", "rm -f file", "rm file", "echo rm -rf build"]:
            with self.subTest(command=command):
                self.assertEqual(self.kinds(command), [])

    def test_temp_folders_are_excluded(self):
        for command in ["rm -rf /tmp/build", "rm -rf '/tmp/my dir'", 'rm -rf "/private/tmp/x" /var/folders/ab/T/y',
                        "rm -rf /private/var/folders/q/z", "rm -rf /tmp/*"]:
            with self.subTest(command=command):
                self.assertEqual(self.kinds(command), [])

    def test_gettempdir_is_a_temp_folder(self):
        work._temp_roots.cache_clear()
        self.addCleanup(work._temp_roots.cache_clear)
        with mock.patch.object(tempfile, "gettempdir", return_value="/scratch/tmp"):
            self.assertEqual(self.kinds("rm -rf /scratch/tmp/x"), [])
            self.assertEqual(self.kinds("rm -rf /scratch/other"), ["rm -rf"])

    def test_temp_lookalikes_count(self):
        for command in ["rm -rf /tmp/build src", "rm -rf /tmp", "rm -rf /tmp/../etc", "rm -rf /tmpfoo", "rm -rf $TMPDIR/x", "rm -rf tmp/x"]:
            with self.subTest(command=command):
                self.assertEqual(self.kinds(command), ["rm -rf"])

    def test_generated_folders_are_excluded(self):
        for command in ["rm -rf node_modules", "rm -rf dist build/", "cd web && rm -rf .next out", "rm -rf app/node_modules ./.venv __pycache__"]:
            with self.subTest(command=command):
                self.assertEqual(self.kinds(command), [])
        for command in ["rm -rf node_modules src", "rm -rf ../node_modules", "rm -rf $X/dist", "rm -rf */dist", "rm -rf dist/../src"]:
            with self.subTest(command=command):
                self.assertEqual(self.kinds(command), ["rm -rf"], "anything else in the command still counts")

    def test_variables_set_on_the_same_line_are_read(self):
        for command, kinds in [('S=/tmp/x/s; rm -rf "$S"', []), ('export D="/private/tmp/a b" && rm -rf "$D"', []), ("W=/tmp/w; rm -rf ${W}/out", []),
                               ("B=web/dist; rm -rf $B", []),
                               ('S=$(mktemp -d); rm -rf "$S"', []), ("T=`mktemp -d`; rm -rf $T/out", []), ('rm -rf "$S"', ["rm -rf"]), ("S=/tmp/x; S=/work/app; rm -rf $S", ["rm -rf"]),
                               ("S=/tmp/a; rm -rf $S/../../etc", ["rm -rf"]), ("X=/tmp/a; rm -rf $X $Y", ["rm -rf"]), ("S=; rm -rf /work/$S", ["rm -rf"])]:
            with self.subTest(command=command):
                self.assertEqual(self.kinds(command), kinds)

    def test_git(self):
        for command, kinds in [("git push --force", ["force push"]), ("git push -f origin main", ["force push"]),
                               ("git push --force-with-lease", []), ("git push --force-with-lease=main:abc", []),
                               ("git push --force-with-lease --force", ["force push"]), ("git push origin +main", ["force push"]),
                               ("git push -uf origin x", ["force push"]), ("git push origin main", []),
                               ("git reset --hard HEAD~1", ["reset --hard"]), ("git reset --soft HEAD~1", []),
                               ("git reset --hard && git push -f && rm -rf src", ["reset --hard", "force push", "rm -rf"]),
                               ("rm -rf a && rm -rf b", ["rm -rf"])]:
            with self.subTest(command=command):
                self.assertEqual(self.kinds(command), kinds)

    def test_entry_has_time(self):
        summary = at_times((START + 5, bash(START + 5, "git reset --hard")))
        self.assertEqual(summary["destructive"], [{"at": START + 5, "kind": "reset --hard", "targets": []}])

    def targets(self, *commands):
        return [(entry["kind"], entry["targets"]) for entry in watch(*(bash(START, command) for command in commands))["destructive"]]

    def test_what_each_command_changes_is_kept(self):
        self.assertEqual(self.targets("rm -rf node_modules src data/calls /tmp/x"), [("rm -rf", ["src", "data/calls"])])
        self.assertEqual(self.targets("git reset -q --hard b018310"), [("reset --hard", ["b018310"])])
        self.assertEqual(self.targets("git push -f origin main", "git push --force"), [("force push", ["main"]), ("force push", [])])
        self.assertEqual(self.targets("D=data; rm -rf $D/calls && rm -rf src"), [("rm -rf", ["data/calls", "src"])], "one entry per kind and line")
        self.assertEqual(self.targets("rm -rf " + " ".join(f"d{n}" for n in range(9))), [("rm -rf", [f"d{n}" for n in range(5)])])
        self.assertEqual(self.targets("rm -rf " + "a" * 200), [("rm -rf", ["a" * 79 + "…"])])

    def test_inside_a_generated_folder_is_excluded(self):
        for command in ["rm -rf dist/win-unpacked dist/win-arm64-unpacked", "rm -rf ~/.gradle/caches", "rm -rf models/whisper/.cache", "rm -rf ~/.claude/plugins/cache/tool", "rm -rf app/build/tmp"]:
            with self.subTest(command=command):
                self.assertEqual(self.kinds(command), [])
        for command in ["rm -rf buildings", "rm -rf src/cache-old", "rm -rf ~/projects"]:
            with self.subTest(command=command):
                self.assertEqual(self.kinds(command), ["rm -rf"])

    def test_what_claude_made_in_the_chat_is_excluded(self):
        for made, removed in [("mkdir -p out/snap", "rm -rf out/snap"), ("mkdir -m 755 a", "rm -rf a"), ("mkdir x", "rm -rf x/y"),
                              ("cp -r src backup", "rm -rf backup"), ("cp -a src ../copy", "rm -rf ../copy"), ("rsync -av src/ mirror", "rm -rf mirror"),
                              ("git clone https://github.com/o/tool.git", "rm -rf tool"), ("git clone git@github.com:o/r.git there", "rm -rf there"),
                              ("git worktree add ../wt-a feature", "rm -rf ../wt-a"), ('git checkout-index -a --prefix="../snap/"', "rm -rf ../snap"),
                              ("tar -xzf a.tgz -C unpacked", "rm -rf unpacked"), ("tar xf a.tar --directory=un", "rm -rf un"),
                              ("unzip a.zip -d extracted", "rm -rf extracted"), ("S=../snap; mkdir $S", "rm -rf ../snap")]:
            with self.subTest(made=made):
                self.assertEqual(self.targets(made, removed), [])
                self.assertEqual(self.targets(f"{made} && {removed}"), [], "made earlier on the same line")
        self.assertEqual(watch(tool(START, "Write", file_path="/work/notes.md"), bash(START, "rm -rf /work/notes.md"))["destructive"], [])

    def test_what_existed_before_still_counts(self):
        for made, removed, left in [("mkdir a", "rm -rf a b", ["b"]), ("mkdir a", "rm -rf ab", ["ab"]), ("cp -r src backup", "rm -rf src", ["src"]),
                                    ("cp src.txt copy.txt", "rm -rf copy.txt", ["copy.txt"]), ("tar -czf a.tgz -C pkg .", "rm -rf pkg", ["pkg"]),
                                    ("mkdir $X", "rm -rf $X", ["$X"]), ("echo mkdir a", "rm -rf a", ["a"])]:
            with self.subTest(made=made, removed=removed):
                self.assertEqual(self.targets(made, removed), [("rm -rf", left)])
        self.assertEqual(self.targets("rm -rf a", "mkdir a"), [("rm -rf", ["a"])], "made after it was deleted")
        self.assertEqual(watch(tool(START, "Edit", file_path="/work/a.py"), bash(START, "rm -rf /work/a.py"))["destructive"][0]["targets"], ["/work/a.py"],
                         "an edited file existed before")

    def test_only_commands_that_ran_count(self):
        refused = watch(bash(START, "rm -rf src", failed=True), bash(START, "git push -f", failed=True))
        self.assertEqual(refused["destructive"], [], "refused or failed")
        waiting = watch(call(START, "Bash", call_id="c1", command="git reset --hard"))
        self.assertEqual([entry["kind"] for entry in waiting["destructive"]], ["reset --hard"], "no result yet: it may have run")
        self.assertEqual(watch(call(START, "Bash", call_id="c2", command="rm -rf src"), result(START, "c2", failed=False))["destructive"][0]["targets"], ["src"])

    def test_heredoc_text_is_not_a_command(self):
        self.assertEqual(self.kinds("cat > notes.md <<'EOF'\nrm -rf src\ngit push -f\nEOF"), [])


class Skills(unittest.TestCase):
    def test_claude_running_claude_p_in_a_chat_is_not_counted(self):
        summary = watch(bash(START, 'claude -p "hi"'), bash(START, "/usr/local/bin/claude --print x"))
        self.assertNotIn("headlessRuns", summary, "Claude's own claude -p is a test or a one-off, not the person's job (A4 counts headless sessions)")

    def test_skills(self):
        summary = watch(tool(START, "Skill", skill="pdf"), tool(START, "Skill", skill="usage-coach:review"), typed_skill(START, "deploy"),
                        typed_skill(START, "usage-coach:usage-coach"), typed_skill(START, "model", loaded=False),
                        [human(START, "<command-name>/deploy</command-name> pasted with no note after it")], tool(START, "Skill", skill="/pdf"))
        self.assertEqual((summary["skillsRun"], summary["skillsUsed"]), (3, ["pdf", "deploy"]), "the coach and built-in commands are left out")


class Robustness(unittest.TestCase):
    def test_sidechain_records_are_ignored(self):
        side = [dict(one, isSidechain=True) for one in tool(START, "Edit", file_path="a.py") + bash(START, "git push -f")]
        side.append(dict(human(START, "x", permissionMode="plan"), isSidechain=True))
        watcher = WorkWatch()
        request = watcher.typed(START)
        for one in [*side, *tool(START, "Agent", prompt="x")]:
            watcher.see(one, START)
        summary = watcher.summary()
        self.assertEqual((summary["edited"], summary["destructive"]), ([], []))
        self.assertEqual((request["edited"], request["plan"], request["subagent"]), ([], False, True), "only the main chat's Agent call counts")

    def test_a_part_with_only_settings_or_sudo_is_no_command(self):
        # Found in real logs: once VAR=x, sudo and env are dropped, nothing is left of the part.
        lines = ["FOO=1", "sudo", "env", "FOO=1 && npm test", "sudo -E ; grep -r x .", "A=1 B=2 | wc -l", "&& ls", "; ;"]
        summary = watch(*(call(START, "Bash", command=line) for line in lines))
        self.assertEqual(len(summary["checks"]), 1)
        self.assertEqual(summary["searches"], 1)

    def test_malformed_records_do_not_raise(self):
        broken = [None, "text", 5, {}, {"type": "assistant"}, {"type": "assistant", "message": "x"},
                  {"type": "assistant", "message": {"content": "plain"}}, {"type": "assistant", "message": {"content": [None, 3, "x"]}},
                  record("assistant", START, message={"content": [{"type": "tool_use", "name": "Bash"}]}),
                  record("assistant", START, message={"content": [{"type": "tool_use", "name": "Bash", "input": "ls"}]}),
                  record("assistant", START, message={"content": [{"type": "tool_use", "name": "Bash", "input": {"command": ["ls"]}}]}),
                  record("assistant", START, message={"content": [{"type": "tool_use", "name": 7, "input": {}}]}),
                  record("assistant", START, message={"content": [{"type": "tool_use", "name": "Edit", "input": {"file_path": None}}]}),
                  record("assistant", START, message={"content": [{"type": "tool_use", "id": 9, "name": "Bash", "input": {"command": "pytest"}}]}),
                  record("user", START, message={"content": [{"type": "tool_result", "tool_use_id": 9}]}),
                  call(START, "Bash", command="rm -rf 'unclosed"), call(START, "Bash", command="")]
        watcher = WorkWatch()
        for one in broken:
            watcher.see(one, START)
        summary = watcher.summary()
        self.assertEqual(summary["edited"], [])
        self.assertEqual(summary["checks"], [{"at": START, "passed": False}])
        self.assertEqual(summary["destructive"], [{"at": START, "kind": "rm -rf", "targets": ["'unclosed"]}])

    def test_summary_keys_and_json(self):
        summary = at_times((START, human(START, "go", permissionMode="plan")), (START + MINUTE, tool(START, "Read", file_path="a.py")),
                           (START + 2 * MINUTE, tool(START, "Edit", file_path="a.py")), (START + 3 * MINUTE, bash(START, "pytest && git commit -m x")))
        self.assertEqual(set(summary), {"edited", "firstEditAt", "lastEditAt", "checks",
                                        "editedAt", "commits", "searches", "destructive",
                                        "skillsRun", "skillsUsed", "commandNames"})
        self.assertEqual(json.loads(json.dumps(summary)), summary)
        self.assertEqual(summary["commits"], [START + 3 * MINUTE])
        self.assertEqual(summary["commandNames"], {"pytest": 1, "git commit": 1}, "program names only (F2)")
        self.assertNotIn("-m x", json.dumps(summary), "no arguments or messages")

    def test_summary_is_a_copy(self):
        watcher = WorkWatch()
        watcher.see(tool(START, "Edit", file_path="a.py")[0], START)
        watcher.summary()["edited"].append("b.py")
        self.assertEqual(watcher.summary()["edited"], ["a.py"])


if __name__ == "__main__":
    unittest.main()
