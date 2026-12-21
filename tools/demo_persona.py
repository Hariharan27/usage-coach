"""A made-up developer whose month fills every card of the report: the demo persona.

For development and demos only; it is not part of the plugin. All names, code and logs are made up.

The developer works in three projects (two Node services and a Python service) over the last 30 days, in 18 sessions.
The sessions are written so that each of the 43 metrics has enough data, and the 9 cards land on a mix of levels:

    Prompting Practicing · Steering Basic · Planning and checking Basic · Context Practicing
    Project memory Basic · Automation and model Practicing · Results Advanced · Safety Practicing (with a skip-permissions
    finding at the top) · Delivery (DORA) Practicing

The git history covers the last 90 days, so the DORA card has releases, lead times, failures and restores.
"""
from __future__ import annotations

from pathlib import Path

from demo_builder import DAY_MS, HOUR_MS, MINUTE_MS, ChatLog, GitRepo, set_changed, write_json, write_text

SONNET, OPUS, HAIKU = "claude-sonnet-5-5", "claude-opus-5-5", "claude-haiku-5-5"
SHOP, ADMIN, BILLING = "shop-api", "admin-panel", "billing-service"
PNPM_RULE = "Use pnpm, not npm"
NPM_MISTAKE = "Used npm instead of pnpm"
PR_ROUTINE = "Run lint and tests, then open a pull request"

NODE_PACKAGE = {"name": "", "private": True, "packageManager": "pnpm@9.12.0",
                "scripts": {"dev": "node src/server.js", "test": "vitest run", "lint": "eslint src", "build": "tsc -p .", "bench": "node bench/search.js"}}
ADMIN_PACKAGE = {"name": ADMIN, "private": True, "packageManager": "pnpm@9.12.0",
                 "scripts": {"dev": "vite", "test": "vitest run", "lint": "eslint src", "build": "vite build", "typecheck": "tsc --noEmit"}}

SKELETONS = {
    SHOP: {
        "README.md": "# shop-api\n\nThe store's order, checkout and payments API. Node 22, Express, PostgreSQL.\n\n"
                     "Run `pnpm dev` to start it and `pnpm test` to run the tests.\n",
        "src/server.js": "// The HTTP server\n", "src/routes/orders.js": "// Order routes\n", "src/checkout/total.js": "// Cart totals\n",
        "src/checkout/coupon.js": "// Coupons\n", "src/payments/client.js": "// Payments provider client\n", "src/search/index.js": "// Product search\n",
        "test/orders.test.js": "// Order tests\n", ".env": "PORT=3000\nDATABASE_URL=postgres://localhost/shop\n",
    },
    ADMIN: {
        "README.md": "# admin-panel\n\nThe back-office app for support and finance. React 19, Vite, TypeScript.\n",
        "src/pages/Orders.tsx": "// Orders page\n", "src/pages/Dashboard.tsx": "// Dashboard\n", "src/api/client.ts": "// API client\n",
        "src/styles/theme.ts": "// Brand colours\n",
    },
    BILLING: {
        "README.md": "# billing-service\n\nCreates invoices and tax reports. Python 3.12, FastAPI.\n\nTests: `pytest`. Lint: `ruff check .`\n",
        "pyproject.toml": "[project]\nname = \"billing-service\"\nversion = \"1.7.0\"\n", "billing/__init__.py": "",
        "billing/tax.py": "# Tax rules\n", "billing/invoices/service.py": "# Invoices\n", "tests/test_tax.py": "# Tax tests\n",
    },
}


def _admin_claude_md() -> str:
    """A CLAUDE.md that grew too long and says one rule twice, so its health check has something to show."""
    lines = ["# admin-panel", "", "## Commands", "- Use pnpm for everything: pnpm dev, pnpm test, pnpm build", "",
             "## Rules", "- Keep components small and typed; no any.", "- Use the colours in src/styles/theme.ts only."]
    lines += [f"- Page {number}: follow the layout in the design file for this page." for number in range(1, 216)]
    lines += ["- Keep components small and typed; no any.", ""]
    return "\n".join(lines)


def build_projects(root: Path, now: int) -> dict[str, Path]:
    """The three project folders, each a real git repository with 90 days of history."""
    folders = {}
    for name, files in SKELETONS.items():
        folder = root / "projects" / name
        for relative, text in files.items():
            write_text(folder / relative, text)
        if name != BILLING:
            write_json(folder / "package.json", {**(ADMIN_PACKAGE if name == ADMIN else NODE_PACKAGE), "name": name})
        write_text(folder / ".gitignore", ".env\nnode_modules/\n")
        folders[name] = folder
    _history_shop(GitRepo(folders[SHOP], root).init(now - 95 * DAY_MS), now)
    _history_admin(GitRepo(folders[ADMIN], root).init(now - 95 * DAY_MS), now)
    _history_billing(GitRepo(folders[BILLING], root).init(now - 95 * DAY_MS), now)
    # Written after the history, so git doesn't change its time: nobody touched it for four months.
    claude_md = write_text(folders[ADMIN] / "CLAUDE.md", _admin_claude_md())
    set_changed(claude_md, now - 120 * DAY_MS)
    return folders


def _ago(now: int, days: float, hour: int = 0) -> int:
    return now - int(days * DAY_MS) + hour * HOUR_MS


def _history_shop(repo: GitRepo, now: int) -> None:
    """About 3 releases a week. Three of them fail and are fixed a few hours later."""
    for index, day in enumerate(range(88, 1, -2)):
        merged = _ago(now, day)
        repo.feature(f"shop-{index}", merged - (20 + index % 4 * 6) * HOUR_MS, merged)
        if day in (70, 44, 18):
            repo.direct("Hotfix: restore the order total rounding" if day != 44 else "Revert \"Speed up the cart query\"", merged + (2 + day % 5) * HOUR_MS)


def _history_admin(repo: GitRepo, now: int) -> None:
    """About 1.5 releases a week, one of which is reverted."""
    for index, day in enumerate(range(86, 1, -4)):
        merged = _ago(now, day)
        repo.feature(f"admin-{index}", merged - (30 + index % 3 * 10) * HOUR_MS, merged)
        if day == 34:
            repo.direct("Revert \"New orders table\"", merged + 5 * HOUR_MS)


def _history_billing(repo: GitRepo, now: int) -> None:
    """Under one release a week; one needs a hotfix the next day."""
    for index, day in enumerate(range(84, 1, -8)):
        merged = _ago(now, day)
        repo.feature(f"billing-{index}", merged - (40 + index % 2 * 24) * HOUR_MS, merged, commits=3)
        if day == 52:
            repo.direct("Hotfix: VAT for EU invoices", merged + 30 * HOUR_MS)


def build_setup(root: Path, claude: Path, folders: dict[str, Path]) -> None:
    """Claude Code's own settings: allow rules, a hook, MCP servers (one never used) and a skill of the person's."""
    write_json(claude / "settings.json", {
        "permissions": {"allow": ["Bash(pnpm test:*)", "Bash(pnpm lint)", "Bash(git status)", "Bash(git diff:*)", "Read(src/**)"],
                        "deny": []},
        "hooks": {"PostToolUse": [{"matcher": "Edit|Write", "hooks": [{"type": "command", "command": "pnpm prettier --write \"$CLAUDE_FILE_PATHS\""}]}]},
    })
    write_json(claude / ".claude.json", {"mcpServers": {"github": {"command": "github-mcp"}, "postgres": {"command": "postgres-mcp"},
                                                        "figma": {"command": "figma-mcp"}}, "projects": {}})
    write_text(claude / "skills" / "release-notes" / "SKILL.md",
               "---\nname: release-notes\ndescription: Draft release notes from the merged pull requests\n---\n\n# Steps\n1. Read the git log since the last tag.\n")


def _start(now: int, days: float, hour: int) -> int:
    """A session's start: `days` ago, at `hour` o'clock since midnight UTC of that day."""
    day = now - int(days * DAY_MS)
    return day - day % DAY_MS + hour * HOUR_MS


def build_chats(now: int, folders: dict[str, Path]) -> list[ChatLog]:
    shop, admin, billing = folders[SHOP], folders[ADMIN], folders[BILLING]
    chats: list[ChatLog] = []

    def chat(id: str, folder: Path, days: float, hour: int, model: str = SONNET, **options: str) -> ChatLog:
        log = ChatLog(id, folder, _start(now, days, hour), model, **options)
        chats.append(log)
        return log

    def fresh(after: ChatLog, id: str, minutes: int = 4) -> ChatLog:
        """A new chat in the same project, `minutes` after `after` ended: how /clear or a new chat look in the logs."""
        log = ChatLog(id, after.folder, after.at + minutes * MINUTE_MS, after.model, mode=after.mode, entrypoint=after.entrypoint)
        chats.append(log)
        return log

    # 1. A clear first request, checked and committed: the good example.
    (chat("s01-rate-limit", shop, 28, 9)
     .say("Add rate limiting to @src/routes/orders.js so one client can't send more than 100 order requests a minute and slow the API "
          "down for everyone. Done when `pnpm test -- orders` passes.")
     .read("src/routes/orders.js", "src/middleware/index.js").write("src/middleware/rateLimit.js")
     .edit("src/routes/orders.js", "src/middleware/index.js").write("test/rateLimit.test.js")
     .bash("pnpm test -- orders").reply("Rate limiting is in place and the order tests pass.")
     .say("Also send a Retry-After header with the 429 so the mobile app knows when to try again.", wait=3)
     .edit("src/middleware/rateLimit.js").bash("pnpm test -- orders").bash("git add -A && git commit -m 'Rate limit order requests'")
     .reply("Done, committed.")
     .reviewed("Rate limit the order requests", "advanced", "advanced", "demanding", "yes", "yes"))

    # 2. A vague first request, then a long loop of corrections; Claude reaches for npm.
    (chat("s02-coupon-total", shop, 27, 13)
     .say("fix the bug in checkout",
          notes=[("prompt", "The bug wasn't named, so Claude searched the whole checkout before it could start.")],
          better={"goalStated": "Fix the order total when a coupon is used, so customers are charged the price they saw. In @src/checkout/coupon.js "
                                "the 10% coupon is applied after tax. Done when `pnpm test -- checkout` passes.",
                  "definitionOfDone": "Fix the coupon total in @src/checkout/coupon.js. Done when `pnpm test -- checkout` passes and the cart in "
                                      "test/fixtures/cart.json totals 90.00."})
     .grep("checkout", "total", "coupon", "discount", "applyCoupon", "tax").read("src/checkout/total.js")
     .edit("src/checkout/total.js", "src/checkout/coupon.js").reply("I fixed the rounding of the cart total.")
     .say("still wrong", correction="vague")
     .edit("src/checkout/coupon.js").bash("pnpm test -- checkout", failed=True).reply("One test fails; I changed the coupon order.")
     .say("The coupon must apply before tax, not after. The cart in test/fixtures/cart.json should total 90.00.", correction="clear")
     .edit("src/checkout/coupon.js").bash("pnpm test -- checkout", failed=True).reply("Still one failure in the tax test.")
     .say("no, still broken", correction="vague",
          notes=[("loop", "The coupon total needed three corrections before it was right.")])
     .edit("src/checkout/coupon.js").bash("npm test", failed=True).reply("npm can't find the lockfile.")
     .say("We always use pnpm here, not npm. Run pnpm test.", correction="clear", rule=PNPM_RULE, mistake=NPM_MISTAKE)
     .bash("pnpm test -- checkout").bash("git commit -am 'Apply coupons before tax'").reply("Tests pass and it's committed.")
     .reviewed("Fix the coupon total at checkout", "basic", "basic", "demanding", "no", "no", restart="no"))

    # 3. A short question to the top model: quick, simple work.
    (chat("s03-hook-question", admin, 26, 10, OPUS)
     .say("What does the useOrders hook in @src/hooks/useOrders.ts return?")
     .read("src/hooks/useOrders.ts").reply("It returns the orders, a loading flag and a refetch function.")
     .reviewed("Explain what a React hook returns", "advanced", "advanced", "simple", "yes", "no"))

    # 4. Plan mode before a big change: the planned example. A cold restart after lunch.
    log = (chat("s04-invoice-job", billing, 25, 9, mode="plan")
           .say("Plan first: move invoice PDF generation out of the request path into a background job, so /invoices answers in under 300 ms. "
                "Read @billing/invoices/ first. Done when `pytest tests/invoices` passes.")
           .read("billing/invoices/service.py", "billing/invoices/routes.py", "billing/invoices/pdf.py").plan_done()
           .reply("Plan: a job queue, a worker, and the route returns 202 with a job id.").set_mode(None)
           .say("Good plan, go ahead.", wait=4)
           .edit("billing/invoices/service.py", "billing/invoices/routes.py", "billing/invoices/pdf.py", "billing/settings.py", "billing/main.py")
           .write("billing/invoices/worker.py").bash("pytest tests/invoices").bash("git commit -am 'Generate invoice PDFs in a background job'")
           .reply("Done, the tests pass and it's committed."))
    (log.wait(75).say("Also retry when the PDF service times out, at most 3 times.", wait=0)
     .edit("billing/invoices/worker.py").bash("pytest tests/invoices").bash("git commit -am 'Retry PDF generation'").reply("Added and committed.")
     .reviewed("Move invoice PDFs to a background job", "advanced", "advanced", "demanding", "yes", "yes"))

    # 5. Release notes in a style shown by example; the model is changed partway, which breaks the cache.
    (chat("s05-release-notes", shop, 24, 15)
     .say("Write the release notes for v2.4 in the same style as @docs/releases/v2.3.md",
          notes=[("prompt", "The notes' readers and purpose weren't given, so the first draft was too long for the store team.")])
     .bash("git log v2.3..HEAD --oneline").read("docs/releases/v2.3.md").write("docs/releases/v2.4.md").reply("Here are the v2.4 notes.")
     .use_model(OPUS)
     .say("Make them shorter and group them by feature.", wait=3)
     .edit("docs/releases/v2.4.md").reply("Shorter, grouped by feature.")
     .reviewed("Write the release notes for version 2.4", "practicing", "advanced", "simple", "no", "no", example="yes"))

    # 6. A 17-file rename without a plan; stopped with Esc; the build breaks; a long loop.
    (chat("s06-rename-account", admin, 22, 10)
     .say("Rename customerId to accountId everywhere in the admin panel",
          notes=[("prompt", "The API contract wasn't mentioned, so Claude renamed the field the server still sends."),
                 ("plan", "A 17-file rename started without a plan, and the API mapping had to be redone.")],
          better={"planFirst": "Plan first, don't edit yet: rename customerId to accountId in the admin panel. The API keeps sending customerId, "
                               "so map it once in @src/api/client.ts. Show me the list of files before you change them."})
     .grep("customerId", "customer_id", "CustomerId", "customerID", "customer.id")
     .read("src/api/client.ts", "src/pages/Orders.tsx", "src/pages/Customers.tsx")
     .edit(*[f"src/{name}.tsx" for name in ("pages/Orders", "pages/Customers", "pages/Refunds", "pages/Invoices", "pages/Dashboard",
                                           "components/OrderRow", "components/CustomerCard", "components/RefundForm", "components/Filters",
                                           "components/SearchBox", "hooks/useOrders", "hooks/useCustomer", "hooks/useRefunds",
                                           "utils/format", "utils/routes", "state/session")])
     .stop()
     .say("Wait. The API still sends customerId; keep that field and map it to accountId once in src/api/client.ts.", correction="clear", wait=1)
     .edit("src/api/client.ts").bash("pnpm build", failed=True).reply("The build fails in two pages.")
     .say("still fails", correction="vague")
     .edit("src/pages/Refunds.tsx", failed=True).edit("src/pages/Refunds.tsx").bash("pnpm build", failed=True).reply("One type error left.")
     .say("The Refunds page reads row.customerId in the table columns; use row.accountId there too.", correction="clear",
          notes=[("loop", "The rename needed three corrections before the build passed.")])
     .edit("src/pages/Refunds.tsx").bash("pnpm build").bash("pnpm lint", failed=True).bash("git commit -am 'Rename customerId to accountId'")
     .reply("The build passes; lint still reports two unused imports.")
     .reviewed("Rename a field across the admin panel", "practicing", "practicing", "demanding", "no", "no", restart="no"))

    # 7. Upgrading Express with all permission checks off; Claude opens .env; after two corrections, a fresh restart in a new chat.
    express = (chat("s07-express-upgrade", shop, 20, 11, mode="bypassPermissions")
     .say("Upgrade express to v5 and fix whatever breaks. Use pnpm, not npm.", rule=PNPM_RULE,
          notes=[("prompt", "No check was named, so Claude changed four files before it ran a single test.")],
          better={"definitionOfDone": "Upgrade express to v5 in shop-api. Run `pnpm test` after each file you change, and stop when it passes."})
     .bash("pnpm add express@5").grep("req.query", "app.del", "res.send(", "express.Router", "req.param").read(".env")
     .read("src/server.js", "src/routes/orders.js")
     .edit("src/server.js", "src/routes/orders.js", "src/middleware/sanitize.js", "src/routes/products.js")
     .bash("pnpm test", failed=True).reply("Several tests fail after the upgrade.")
     .say("tests are failing", correction="vague")
     .edit("src/middleware/sanitize.js").bash("pnpm test", failed=True).reply("Still failing in sanitize.")
     .say("req.query is read-only in Express 5; copy it before changing it in @src/middleware/sanitize.js.", correction="clear",
          notes=[("steering", "Two corrections still left the tests red, because the first one only said they failed.")])
     .edit("src/middleware/sanitize.js").bash("pnpm test", failed=True).reply("One test still fails in products.")
     .reviewed("Upgrade the web framework to version 5", "basic", "practicing", "demanding", "no", "no", restart="yes"))
    (fresh(express, "s07-express-restart")
     .say("Upgrade express to v5 in shop-api one file at a time. First undo the half-done upgrade with git checkout -- src. "
          "Run pnpm test after each file you change, and stop when it passes.")
     .bash("git checkout -- src").bash("pnpm add express@5").edit("src/server.js", "src/middleware/sanitize.js").bash("pnpm test")
     .bash("git commit -am 'Upgrade to Express 5'").reply("Done one file at a time; the tests pass.")
     .reviewed("Upgrade the web framework to version 5, from a fresh start", "advanced", "advanced", "demanding", "no", "yes"))

    # 8. A long pasted traceback instead of the log file; a bundled ask; the last check fails.
    trace = "\n".join(["Traceback (most recent call last):"] + [
        f'  File "/app/billing/{name}.py", line {10 + number}, in {name}_{number}\n    total = round(amount * rate, 2)'
        for number, name in enumerate(["tax", "invoices/service", "api/routes", "tax", "rules"] * 7)] + ["decimal.InvalidOperation: [<class 'decimal.ConversionSyntax'>]"])
    (chat("s08-tax-crash", billing, 19, 14)
     .say(f"This is from production, what's wrong?\n{trace}",
          notes=[("paste", "A 70-line traceback was pasted instead of pointing Claude at the log file."),
                 ("prompt", "The request didn't say when it happened or what the invoice should have shown.")])
     .mcp("postgres", "query").read("billing/tax.py").edit("billing/tax.py").bash("pytest tests/test_tax.py")
     .reply("A rate was stored as text. Fixed, and the tax tests pass.")
     .say("Commit it, also update the README, bump the version in pyproject and check the Dockerfile still builds.", bundled=True)
     .edit("README.md", "pyproject.toml").read("Dockerfile", failed=True).bash("pytest", failed=True)
     .bash("git commit -am 'Fix tax rates stored as text'").reply("Committed. One version test fails, and there is no Dockerfile.")
     .reviewed("Fix a tax calculation crash from production", "practicing", "advanced", "demanding", "no", "no"))

    # 9. A clear request with an example to follow; stopped once; a cold restart after a long break.
    log = (chat("s09-csv-export", admin, 17, 9)
           .say("Add a CSV export button to the orders table in @src/pages/Orders.tsx so support can send order lists to finance. Make it work "
                "like the export in @src/pages/Customers.tsx. Done when `pnpm test` and `pnpm build` pass.")
           .read("src/pages/Orders.tsx", "src/pages/Customers.tsx").edit("src/pages/Orders.tsx").write("src/utils/csv.ts", "src/utils/csv.test.ts")
           .stop().bash("pnpm test").bash("pnpm build").reply("The button is there; tests and build pass."))
    (log.wait(95).say("Put the date range in the file name too.", wait=0)
     .edit("src/utils/csv.ts").bash("pnpm test").bash("git commit -am 'Export orders as CSV'").reply("Done and committed.")
     .reviewed("Add a CSV export to the orders table", "advanced", "advanced", "demanding", "yes", "yes", example="yes"))

    # 10. A wide search handed to a subagent; then the pull request routine through the GitHub MCP server.
    (chat("s10-payment-timeouts", shop, 15, 10)
     .say("Find every place we call the payments provider and list which ones don't handle timeouts.",
          notes=[("prompt", "The list was asked for without saying it was to fix checkout hangs, so a second message was needed.")])
     .agent("Find calls to the payments provider").grep("payments", "stripe", "provider.", "fetch(", "axios", "timeout")
     .reply("Three calls have no timeout: charge, refund and the webhook check.")
     .say("Add a 5 s timeout to those three in @src/payments/client.js so checkout never hangs.", wait=3)
     .read("src/payments/client.js").edit("src/payments/client.js", "src/payments/refund.js", "src/payments/webhook.js")
     .bash("pnpm test").reply("Timeouts added; tests pass.")
     .say("Run lint and tests, then open a pull request.", routine=PR_ROUTINE)
     .bash("pnpm lint").bash("pnpm test").bash("git commit -am 'Time out payment calls after 5 s'").mcp("github", "create_pull_request")
     .reply("Lint and tests pass; the pull request is open.")
     .reviewed("Add timeouts to the payment provider calls", "practicing", "advanced", "demanding", "no", "no"))

    # 11. A small, clear change on the everyday model.
    (chat("s11-rename-tax", billing, 13, 16)
     .say("Rename calc_tax in @billing/tax.py to compute_tax and update its callers, so the name matches the other compute_ functions. "
          "Done when pytest passes.")
     .read("billing/tax.py").edit("billing/tax.py", "billing/invoices/service.py").bash("pytest").bash("git commit -am 'Rename calc_tax'")
     .reply("Renamed, tests pass, committed.")
     .reviewed("Rename a tax function", "advanced", "advanced", "simple", "yes", "yes"))

    # 12. A typo fix on the top model.
    (chat("s12-typo", admin, 11, 12, OPUS)
     .say("Fix the typo 'Recieved' in @src/components/OrderStatus.tsx")
     .read("src/components/OrderStatus.tsx").edit("src/components/OrderStatus.tsx").bash("pnpm lint").bash("git commit -am 'Fix typo'")
     .reply("Fixed and committed.")
     .reviewed("Fix a typo in a label", "advanced", "advanced", "simple", "yes", "no"))

    # 13. Search speed: vague start, stopped with Esc, five corrections, the chat is compacted, npm again, ends red.
    (chat("s13-search-speed", shop, 9, 9)
     .say("Make the product search faster",
          notes=[("prompt", "The slow query and the target time weren't given, so Claude added a cache that wasn't needed.")],
          better={"goalStated": "Product search takes 2 s for 'red shoe' on the seed data; customers give up. Make @src/search/query.js answer in "
                                "under 200 ms using the full-text index. Done when `pnpm bench` shows under 200 ms and `pnpm test` passes."})
     .grep("search", "LIKE", "products", "query(", "ILIKE").read("src/search/query.js")
     .edit("src/search/index.js", "src/search/query.js").write("src/db/indexes.sql", "src/search/cache.js")
     .stop()
     .say("Don't add a cache; the slow part is the LIKE query. Use the full-text index.", correction="clear", wait=1)
     .edit("src/search/query.js").bash("pnpm test", failed=True).reply("The query uses the index now; one test fails.")
     .say("still slow", correction="vague")
     .edit("src/search/query.js").reply("I tuned the ranking.")
     .say("nope", correction="vague", notes=[("loop", "Search speed needed three corrections, two of which didn't say what was expected.")])
     .compact()
     .edit("src/search/query.js").bash("pnpm test", failed=True).reply("Still one failing test.")
     .say("Search for 'red shoe' must return in under 200 ms on the seed data. Measure it.", correction="clear")
     .bash("npm run bench", failed=True).reply("npm can't run here.")
     .say("Use pnpm, not npm.", correction="clear", rule=PNPM_RULE, mistake=NPM_MISTAKE)
     .bash("pnpm bench").edit("src/search/query.js").bash("pnpm test", failed=True).reply("It's 140 ms now, but one ranking test still fails.")
     .reviewed("Speed up the product search", "basic", "basic", "demanding", "no", "no", restart="no"))

    # 14. Running the person's own release-notes skill; a headless claude -p run; the pull request routine again.
    (chat("s14-billing-notes", billing, 7, 15)
     .skill("release-notes")
     .say("Write the notes for billing v1.8 for the finance team, in the same format as last time.",
          notes=[("prompt", "\"The same format as last time\" didn't point to the file, so Claude had to guess the format.")])
     .bash("claude -p 'List the pull requests merged since v1.7' --output-format json").write("docs/releases/v1.8.md")
     .reply("Here are the v1.8 notes.")
     .say("Run lint and tests, then open a pull request.", routine=PR_ROUTINE)
     .bash("ruff check .").bash("pytest").bash("git commit -am 'Release notes for v1.8'").mcp("github", "create_pull_request")
     .reply("Lint and tests pass; the pull request is open.")
     .reviewed("Write the billing release notes", "practicing", "advanced", "simple", "yes", "no", example="no"))

    # 15. "Make it look nicer": no example, no check, two corrections, then a clear restart in a new chat that isn't committed.
    dashboard = (chat("s15-dashboard", admin, 4, 10)
     .say("Make the dashboard look nicer",
          notes=[("prompt", "No example or goal was given, so Claude redesigned the whole page.")],
          better={"exampleShown": "Managers should see today's revenue at a glance. Show it big at the top of @src/pages/Dashboard.tsx like "
                                  "the mock in @docs/mock-dashboard.png, using the colours in @src/styles/theme.ts. Done when pnpm build passes."})
     .edit("src/pages/Dashboard.tsx", "src/styles/dashboard.css").write("src/components/StatCard.tsx").read("src/pages/Layout.tsx")
     .edit("src/pages/Layout.tsx").reply("I gave the dashboard a new layout with cards.")
     .say("I don't like it", correction="vague")
     .edit("src/pages/Dashboard.tsx", "src/styles/dashboard.css").reply("I made the cards smaller and changed the colours.")
     .say("Keep the current layout; only use the brand colours from @src/styles/theme.ts and make the numbers bigger.", correction="clear",
          notes=[("steering", "The first correction only said no, so a second round was needed to say what was wanted.")])
     .edit("src/pages/Dashboard.tsx", "src/styles/dashboard.css").reply("Brand colours and bigger numbers.")
     .reviewed("Restyle the admin dashboard", "basic", "practicing", "demanding", "no", "no", example="no", restart="yes"))
    (fresh(dashboard, "s15-dashboard-restart")
     .say("Managers should see today's revenue at a glance: change only StatCard in @src/components/StatCard.tsx to show revenue big, "
          "like the mock in @docs/mock-dashboard.png.")
     .edit("src/components/StatCard.tsx").reply("StatCard shows today's revenue in large type.")
     .reviewed("Show today's revenue on the dashboard", "advanced", "advanced", "demanding", "yes", "no"))

    # 16. A headless run that summarises the error log.
    (chat("s16-standup-summary", shop, 2, 8, entrypoint="sdk-cli")
     .say("Summarise yesterday's errors in @logs/errors.log as 5 bullet points for the stand-up.")
     .read("logs/errors.log").reply("- 12 timeouts from the payments provider\n- ...")
     .reviewed("Summarise the error log for the stand-up", "advanced", "advanced", "simple", "yes", "no", example="no"))

    return chats


def build(root: Path, now: int) -> list[ChatLog]:
    """Writes the whole demo person under `root`: a home folder with Claude's settings and logs, and three git projects."""
    claude = root / "claude"
    folders = build_projects(root, now)
    build_setup(root, claude, folders)
    chats = build_chats(now, folders)
    for log in chats:
        if log.at >= now:
            raise ValueError(f"Session {log.id} ends in the future; start it earlier")
        log.save(claude)
    return chats


# ---------- the advice Claude would write for each finding ----------
# One entry for each metric that can be a finding. Each has a tip, a detail and 2 to 6 steps, as the report asks.

ADVICE: dict[str, dict[str, object]] = {
    "skipPermissions": {
        "tip": "Turn off skip-permissions mode and use allow rules for the commands you trust.",
        "detail": "In the Express upgrade, every permission check was off, and Claude read your .env file without asking. Nothing went wrong this "
                  "time, but in that mode Claude could also have deleted files or pushed code. Allow rules give you the same speed for the commands "
                  "you run all the time, such as pnpm test, while anything else still asks first.",
        "steps": ["Start Claude Code without --dangerously-skip-permissions.",
                  "When Claude asks to run a command you trust, choose \"Yes, and don't ask again\" to add an allow rule.",
                  "Check your rules with /permissions and keep them exact, such as Bash(pnpm test:*)."]},
    "secretFiles": {
        "tip": "Add a deny rule so Claude never opens your .env files.",
        "detail": "Claude opened shop-api/.env during the Express upgrade to check the port. That file holds your database address and could hold "
                  "keys. A deny rule keeps Claude out of secret files in every chat, even when you forget to say so.",
        "steps": ["Open ~/.claude/settings.json.", "Add \"Read(./.env)\" and \"Read(./.env.*)\" to permissions.deny.",
                  "Ask Claude to read .env once to see that it is now refused."]},
    "goalStated": {
        "tip": "Start each chat with the outcome you want and why, not only the task.",
        "detail": "Half of your chats opened with a short task such as fix the bug in checkout or make the product search faster. Claude then guessed "
                  "the goal: in the search chat it added a cache when the slow part was the query. One extra sentence about what you want to "
                  "achieve lets Claude pick the right part of the code the first time.",
        "steps": ["Before you press Enter, read your first message and ask: does it say what this is for?",
                  "Add a sentence that starts with \"so that\", such as \"so that search answers in under 200 ms\".",
                  "For a bug, say what you see now and what you expected instead."]},
    "contextGiven": {
        "tip": "Point Claude at the file with @ instead of making it search.",
        "detail": "Several of your first messages didn't say where the work was, so Claude spent its first steps searching. When you named the file, as "
                  "in the CSV export chat, it went right in one message.",
        "steps": ["Type @ in the chat box and pick the file.", "Name the function too if the file is large.",
                  "If you don't know the file, ask Claude which file does it first, then ask for the change."]},
    "definitionOfDone": {
        "tip": "End your first message with how Claude should check the result.",
        "detail": "In most chats you found the failing test yourself, which cost another round each time. When the first message says how to check, "
                  "as in the invoice job chat (Done when pytest tests/invoices passes), Claude runs the check before it says it is finished.",
        "steps": ["Add a last line that starts with \"Done when\", such as \"Done when pnpm test -- checkout passes\".",
                  "For visible work, say what to look at, such as \"the total for test/fixtures/cart.json is 90.00\".",
                  "If Claude says it is done without checking, reply: run the check and show me the result."]},
    "exampleShown": {
        "tip": "When you ask for a look or a format, point to an example to copy.",
        "detail": "\"Make the dashboard look nicer\" and \"the same format as last time\" left Claude to guess, and the dashboard was redesigned twice. "
                  "When you pointed to the v2.3 notes, the v2.4 notes were right the first time.",
        "steps": ["Find a file or screenshot that already looks the way you want.", "Add it with @, such as \"like @docs/releases/v2.3.md\".",
                  "Say what to keep from it: the layout, the tone or the headings."]},
    "bundledAsks": {
        "tip": "Send one request per message, or number them.",
        "detail": "One message asked to commit, update the README, bump the version and check the Dockerfile at once. Claude did some of it and the "
                  "last check failed unnoticed.",
        "steps": ["Split unrelated asks into separate messages.", "If they belong together, write them as a numbered list.",
                  "Ask Claude to confirm each item when it finishes."]},
    "longPastes": {
        "tip": "Point Claude at the log file instead of pasting it.",
        "detail": "A 70-line traceback was pasted into the billing chat. Claude reads it again with every later answer, which uses up your plan faster "
                  "and makes long chats slower.",
        "steps": ["Save the output to a file, such as logs/prod-error.txt.", "Write: check @logs/prod-error.txt for the tax crash at 10:00.",
                  "Paste only the last few lines if a file isn't possible."]},
    "correctionsPerSession": {
        "tip": "A clearer first message prevents most corrections.",
        "detail": "Your corrections come from tasks that started with a short request. The tasks that named the file, the goal and the check needed none.",
        "steps": ["Name the goal, the file and the check in the first message.", "When Claude is wrong, say what is wrong and what you expect."]},
    "correctionQuality": {
        "tip": "When Claude gets it wrong, say what is wrong and what you expect.",
        "detail": "Messages such as still wrong, nope and I don't like it gave Claude nothing to go on, so it tried something else at random. Your "
                  "clear corrections, such as \"the coupon must apply before tax\", fixed things in one step.",
        "steps": ["Name what is wrong: \"the total is 99.00\".", "Say what you expect: \"it should be 90.00 for test/fixtures/cart.json\".",
                  "If you don't know why, ask Claude to explain what it changed before it tries again."]},
    "freshRestart": {
        "tip": "After two corrections that don't work, start fresh with one better request.",
        "detail": "In the checkout and search chats you sent a third and fourth correction, and each round added more confusion to the chat. When you "
                  "restarted the Express upgrade with a clear plan, it worked straight away.",
        "steps": ["After two misses, stop and write down what you learned.", "Type /clear or start a new chat.",
                  "Send one request with the goal, the file and the check."]},
    "longLoops": {
        "tip": "Never send a third correction; start again with what you learned.",
        "detail": "Three tasks needed three or more corrections before they were right.",
        "steps": ["After two misses, /clear.", "Write one request with the goal, the file and the check."]},
    "earlyStops": {
        "tip": "Press Esc as soon as Claude heads the wrong way.",
        "detail": "In some chats you let Claude finish a wrong approach before correcting it.",
        "steps": ["Watch the first tool calls.", "Press Esc and say what to do instead."]},
    "planFirst": {
        "tip": "Use plan mode before any change that touches four or more files.",
        "detail": "Five of your six big changes started without a plan. The 17-file rename broke the API mapping and took three corrections. The "
                  "invoice job, which you planned first, went through without a single correction.",
        "steps": ["Press Shift+Tab until the mode shows plan.", "Read the plan and correct it before any file changes.",
                  "Approve it, then let Claude edit."]},
    "exploreFirst": {
        "tip": "Ask Claude to read the code before it changes it.",
        "detail": "Claude changed more than half of the existing files without reading them first, such as the 16 pages in the rename. Changes made "
                  "without reading are the ones that break the build.",
        "steps": ["Start bigger work with: read @src/search/ and explain how it works.", "Then ask for the change.",
                  "Add \"read a file before you edit it\" to your CLAUDE.md."]},
    "changeSize": {
        "tip": "Split big changes into steps you can review.",
        "detail": "The rename changed 17 files at once, which is hard to review and hard to undo.",
        "steps": ["Ask for a plan with numbered steps.", "Say: do step 1 only, then stop.", "Review and commit each step."]},
    "checkedChanges": {
        "tip": "Ask Claude to run the tests after its last change.",
        "detail": "Some chats ended with changes that no test, lint or build had checked.",
        "steps": ["End your request with: then run the tests and show me.", "Add a hook that runs the tests after edits."]},
    "endedGreen": {
        "tip": "Don't finish on a failing check: ask Claude to fix it first.",
        "detail": "Three chats ended with a failing test, lint or build: the rename left lint errors, the billing chat a failing version test, and the "
                  "search chat a failing ranking test. Each one is work waiting for you later.",
        "steps": ["Before you close a chat, look at the last check Claude ran.", "If it failed, say: fix this before we finish.",
                  "If it can't be fixed now, write it down as a task."]},
    "toolErrors": {
        "tip": "Put your project's commands in CLAUDE.md so Claude stops guessing them.",
        "detail": "Many tool calls failed, mostly test runs and the npm commands in a pnpm project. A CLAUDE.md that says use pnpm and names the test "
                  "command removes most of them.",
        "steps": ["Add a Commands section to each project's CLAUDE.md.", "List pnpm test, pnpm lint and pnpm build, or pytest and ruff.",
                  "Ask Claude to read the CLAUDE.md and confirm the commands."]},
    "overlong": {
        "tip": "Use /clear between tasks so chats don't grow until Claude has to shorten them.",
        "detail": "The search chat grew so long that Claude compacted it by itself and lost some of what you had said.",
        "steps": ["When a task is done, type /clear.", "Use /compact yourself at a natural stop in long work."]},
    "coldRestarts": {
        "tip": "Use /compact before a long break, or start fresh after it.",
        "detail": "Twice you went on after a break of more than an hour, and Claude had to read the whole chat again, which uses up your plan.",
        "steps": ["Before lunch or a meeting, type /compact.", "After a long break, start a new chat with a short summary."]},
    "cacheBreaks": {
        "tip": "Choose the model at the start of a chat, not partway.",
        "detail": "In the release notes chat you switched models partway, so Claude had to read the whole chat again.",
        "steps": ["Pick the model with /model before your first message.", "If you need another model, start a new chat."]},
    "cacheEfficiency": {
        "tip": "Keep one model per chat and avoid long idle gaps.",
        "detail": "Some of your chats had to be read again from scratch.",
        "steps": ["Pick the model at the start.", "Use /compact before a break."]},
    "unusedServers": {
        "tip": "Turn off the MCP servers you don't use.",
        "detail": "The figma server was connected all month and never used. Every connected server adds its tools to every chat, which uses up context.",
        "steps": ["Type /mcp in Claude Code.", "Turn off figma.", "Turn it on again only for design work."]},
    "sideWork": {
        "tip": "Hand wide searches to a subagent.",
        "detail": "In four chats Claude searched five or more times by itself for one request, which filled the chat with search results. When you "
                  "asked for a subagent in the payments chat, only the answer came back.",
        "steps": ["When you need to find something across the code, say: use a subagent to find where X is handled.",
                  "Ask for a short list back, not the whole search."]},
    "memoryCoverage": {
        "tip": "Add a CLAUDE.md to shop-api and billing-service.",
        "detail": "Two of your three projects have no CLAUDE.md, so Claude starts every chat there without knowing your commands. That is why it used "
                  "npm in shop-api twice. The drafts below are based on your own chats.",
        "steps": ["Create the file shown below at the path given.", "Trim anything that isn't true for your project.",
                  "Start a new chat and ask Claude which command runs the tests."]},
    "memoryHealth": {
        "tip": "Trim the admin-panel CLAUDE.md to under 200 lines.",
        "detail": "The admin-panel CLAUDE.md has over 220 lines and says \"Keep components small and typed\" twice. A long file is read in every chat "
                  "and the important rules get lost in it.",
        "steps": ["Delete the per-page lines and link to the design file once.", "Remove the repeated rule.",
                  "Move long procedures into a skill."]},
    "memoryFresh": {
        "tip": "Update the admin-panel CLAUDE.md when you correct Claude.",
        "detail": "The admin-panel CLAUDE.md hasn't changed in four months, while the project has moved on.",
        "steps": ["When you correct Claude twice for the same thing, press # and add the rule.",
                  "Read the file once a month and remove what is no longer true."]},
    "repeatedInstructions": {
        "tip": "Put \"use pnpm, not npm\" in your personal CLAUDE.md once.",
        "detail": "You told Claude to use pnpm in three chats. Claude doesn't remember earlier chats, so the rule had to be typed again each time. "
                  "Your personal CLAUDE.md is read at the start of every chat in every project.",
        "steps": ["Create the file shown below.", "Start a new chat and ask: which package manager do I use?",
                  "Stop typing the reminder and watch that Claude still uses pnpm."]},
    "repeatedMistakes": {
        "tip": "Write a \"don't\" rule so Claude stops running npm.",
        "detail": "Claude ran npm in a pnpm project in two chats, and each time a test run failed before you corrected it.",
        "steps": ["Add \"Never run npm or npx; use pnpm\" to your CLAUDE.md.", "If it must never happen, add a deny rule for Bash(npm:*)."]},
    "powerFeatures": {
        "tip": "Try worktrees and /compact.",
        "detail": "You use most of Claude Code's power features already.",
        "steps": ["Use a worktree for work you want to keep apart.", "Use /compact at a natural stop."]},
    "pastedProcedures": {
        "tip": "Turn \"lint, test, then open a pull request\" into a skill.",
        "detail": "You asked for the same three steps in two chats. A skill runs them the same way every time with one short command.",
        "steps": ["Create ~/.claude/skills/ship/SKILL.md with the three steps.", "Type /ship at the end of a task."]},
    "skillsAndHooks": {
        "tip": "Use a skill for repeated steps and a hook for checks that must always run.",
        "detail": "Skills and hooks save the same instructions every time.",
        "steps": ["Write a skill for your release steps.", "Add a hook that runs the tests."]},
    "headlessRuns": {
        "tip": "Run your weekly summaries with claude -p on a schedule.",
        "detail": "You ran claude -p twice this month, for the stand-up summary and the merged pull requests. Both are jobs that could run by "
                  "themselves every morning.",
        "steps": ["Save the prompt you used in a script.", "Run it with claude -p from a scheduled task.",
                  "Have it write the result to a file you read at the stand-up."]},
    "modelFit": {
        "tip": "Use the everyday model for quick, simple work.",
        "detail": "A typo fix and a question about a hook ran on Opus. Sonnet does that kind of work just as well and leaves more of your plan for "
                  "the hard problems.",
        "steps": ["Type /model at the start of a chat and pick Sonnet for small work.", "Switch to Opus in a new chat for hard problems."]},
    "workCommitted": {
        "tip": "Finish each task with a small commit.",
        "detail": "Some chats ended with changes that were never committed.",
        "steps": ["When the check passes, ask Claude to commit.", "Keep each commit to one task."]},
    "timeToResult": {
        "tip": "A clear first message and a check to run shorten the path to a result.",
        "detail": "Your slowest chats were the ones that started vague.",
        "steps": ["Name the goal, file and check.", "Ask Claude to run the check itself."]},
    "riskyRules": {
        "tip": "Replace wide allow rules with exact ones.",
        "detail": "A rule such as Bash(*) lets Claude run any command without asking.",
        "steps": ["Open /permissions.", "Replace the wide rule with the exact commands you use."]},
    "destructiveCommands": {
        "tip": "Add deny rules for commands that can't be undone.",
        "detail": "Claude ran a command that can't be undone.",
        "steps": ["Add deny rules for rm -rf, git push --force and git reset --hard.", "Use --force-with-lease when you must force push."]},
    "deployFrequency": {
        "tip": "Ship smaller changes more often.",
        "detail": "Your typical repository releases between once a week and once a day. Smaller changes, planned in steps, are faster to review and "
                  "release.",
        "steps": ["Plan big work in steps and merge each step.", "Turn your release steps into a skill."]},
    "leadTime": {
        "tip": "Smaller branches reach main sooner.",
        "detail": "The typical change took more than a day from its first commit to main. Clear prompts and fewer corrections shorten it, and so do "
                  "smaller branches that are quicker to review.",
        "steps": ["Keep a branch to one task.", "Open the pull request as soon as the check passes."]},
    "changeFailure": {
        "tip": "Check changes before they ship.",
        "detail": "Some releases were followed by a revert or a hotfix.",
        "steps": ["End each chat on a passing check.", "Add a test hook."]},
    "timeToRestore": {
        "tip": "Make a team /incident skill to fix failed releases faster.",
        "detail": "After a failed release, the fix typically landed a few hours later. A skill that reads the error logs, lists the recent releases "
                  "and proposes a rollback gets you there in minutes.",
        "steps": ["Write the steps your team follows in an incident.", "Save them as a skill in the repository.",
                  "Try it on the next revert."]},
}

DRAFTS = {
    "shop-api": "# shop-api\n\nThe store's order, checkout and payments API. Node 22, Express 5, PostgreSQL.\n\n## Commands\n"
                "- Use pnpm, never npm or npx.\n- Tests: `pnpm test` (one area: `pnpm test -- checkout`)\n- Lint: `pnpm lint`\n- Benchmark search: `pnpm bench`\n\n"
                "## Rules\n- Read a file before you change it.\n- Run the tests after your last change and show the result.\n- Never open .env files.",
    "billing-service": "# billing-service\n\nCreates invoices and tax reports. Python 3.12, FastAPI.\n\n## Commands\n- Tests: `pytest`\n- Lint: `ruff check .`\n\n"
                       "## Rules\n- Money is Decimal, never float.\n- Run pytest after your last change and show the result.",
    "all your projects": "# My rules for every project\n\n- Use pnpm in Node projects, never npm or npx.\n- Read a file before you change it.\n"
                         "- Run the project's tests after your last change, and show me the result.",
}
