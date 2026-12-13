import assert from "node:assert/strict";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { test } from "node:test";
import vm from "node:vm";

const docs = new URL("../", import.meta.url);
const read = name => readFileSync(new URL(name, docs), "utf8");
const html = read("user-journey.html");
const journey = read("user-journey.md");
const requirements = read("requirements-v4.md");
const summary = read("one-page-summary.md");

function script(id) {
  const match = html.match(new RegExp(`<script[^>]*id="${id}"[^>]*>([\\s\\S]*?)</script>`));
  assert.ok(match, `script ${id} is missing`);
  return match[1];
}
const { users, guide } = JSON.parse(script("journey-data"));
const { AREAS, METRICS, levelFor, describe, goalFor, metricFor, savingLabel } = vm.runInNewContext(`${script("journey-logic")}\n({AREAS, METRICS, levelFor, describe, goalFor, metricFor, savingLabel})`);
const metric = id => METRICS.find(m => m.id === id);
const part = heading => (requirements.split(`\n${heading}`)[1] ?? assert.fail(`no section ${heading}`)).split(/\n#{2,3} \d/)[0];
const numbered = text => text.split("\n").filter(l => l.startsWith("|")).map(cells).filter(row => /^\d+$/.test(row[0]));
const area = id => AREAS.find(a => a.id === id);
const level = (id, count, total) => levelFor(area(id), { count, total }).level;
const cells = line => line.split("|").slice(1, -1).map(c => c.trim());
const tableRow = (text, name) => cells(text.split("\n").find(l => l.startsWith(`| ${name} |`)) ?? assert.fail(`no row for ${name}`));

test("levels change exactly on the section 3.3 thresholds", () => {
  const cases = [
    ["prompting", 349, 1000, "Basic"], ["prompting", 35, 100, "Practicing"], ["prompting", 699, 1000, "Practicing"], ["prompting", 70, 100, "Advanced"],
    ["steering", 301, 100, "Basic"], ["steering", 300, 100, "Practicing"], ["steering", 150, 100, "Practicing"], ["steering", 149, 100, "Advanced"],
    ["context", 301, 1000, "Basic"], ["context", 30, 100, "Practicing"], ["context", 10, 100, "Practicing"], ["context", 99, 1000, "Advanced"],
    ["checking", 299, 1000, "Basic"], ["checking", 30, 100, "Practicing"], ["checking", 599, 1000, "Practicing"], ["checking", 60, 100, "Advanced"],
    ["planning", 249, 1000, "Basic"], ["planning", 25, 100, "Practicing"], ["planning", 499, 1000, "Practicing"], ["planning", 50, 100, "Advanced"],
    ["memory", 49, 100, "Basic"], ["memory", 1, 2, "Practicing"], ["memory", 99, 100, "Practicing"], ["memory", 1, 1, "Advanced"],
    ["features", 3, 12, "Basic"], ["features", 4, 12, "Practicing"], ["features", 7, 12, "Practicing"], ["features", 8, 12, "Advanced"],
    ["model", 301, 1000, "Basic"], ["model", 30, 100, "Practicing"], ["model", 10, 100, "Practicing"], ["model", 99, 1000, "Advanced"],
  ];
  for (const [id, count, total, expected] of cases) assert.equal(level(id, count, total), expected, `${id} ${count}/${total}`);
});

test("thresholds in the page match the requirements table", () => {
  const levelsSection = part("### 3.3 ");
  for (const a of AREAS.filter(x => x.id !== "features")) {
    const [, , basic, , advanced] = tableRow(levelsSection, a.name);
    assert.equal(Number.parseFloat(basic.match(/[\d.]+/)[0]), a.practicing, `${a.name} Basic`);
    assert.equal(Number.parseFloat(advanced.match(/[\d.]+/)[0]), a.advanced, `${a.name} Advanced`);
  }
});

test("thin evidence gives no level", () => {
  assert.equal(level("planning", 4, 4), null);
  assert.equal(level("planning", 5, 5), "Advanced");
  assert.equal(level("memory", 0, 0), null);
  assert.equal(describe(area("planning"), { count: 1, total: 2 }).next, "Needs 5");
});

test("percentages within 5 points of a threshold are marked", () => {
  const close = (id, count, total = 100) => levelFor(area(id), { count, total }).closeTo;
  assert.equal(close("prompting", 65), "Advanced");
  assert.equal(close("prompting", 64), null);
  assert.equal(close("prompting", 75), "Practicing");
  assert.equal(close("prompting", 30), "Practicing");
  assert.equal(close("model", 34), "Practicing");
  assert.equal(close("context", 26), "Basic");
  assert.equal(close("memory", 100), null);
});

test("next-level text is readable", () => {
  const next = (id, count, total) => describe(area(id), { count, total }).next;
  assert.equal(next("features", 2, 12), "Practicing at 4 of 12 or more");
  assert.equal(next("features", 6, 12), "Advanced at 8 of 12 or more");
  assert.equal(next("steering", 58, 16), "Practicing at 3.0 or less");
  assert.equal(next("context", 2, 14), "Advanced at under 10%");
  assert.equal(next("memory", 3, 4), "Advanced at 100%");
});

test("invalid counts are rejected", () => {
  for (const bad of [{ count: -1, total: 5 }, { count: 1.5, total: 5 }, { total: 5 }]) {
    assert.throws(() => levelFor(area("prompting"), bad), { name: "RangeError" });
  }
});

test("sample users are complete and believable", () => {
  assert.deepEqual(users.map(u => u.id), ["asha", "ravi", "meera"]);
  for (const u of users) {
    assert.ok(u.sessions >= 10, "fewer than 10 sessions would show the starter report");
    assert.deepEqual(Object.keys(u.areas).sort(), Array.from(AREAS, a => a.id).sort());
    assert.equal(u.areas.context.total, u.sessions);
    assert.ok(u.areas.prompting.total >= u.sessions, "every session has at least one task");
    assert.equal(u.areas.steering.total, u.areas.prompting.total);
    assert.equal(u.top.length, 3);
    for (const t of u.top) {
      assert.ok(savingLabel(t));
      for (const key of ["title", "evidence", "feature", "action", "related", "docs"]) assert.ok(t[key], `${t.title}: ${key}`);
      assert.ok(requirements.includes(`](${t.docs})`), `${t.docs} is not in the feature guide`);
      if (["time", "usage"].includes(t.kind)) assert.equal(t.saving[1], t.saving[0] * 3, "a 25-75% range");
      else assert.equal(t.saving, undefined, "setup and safety show no number");
    }
    const firstOther = u.top.findIndex(t => t.kind !== "safety");
    assert.ok(u.top.slice(firstOther).every(t => t.kind !== "safety"), "safety comes first");
    assert.equal(Boolean(u.firstRun), u.run === "First run");
  }
  assert.equal(users[0].progress.length, 0, "no progress on a first run");
});

test("the levels table in user-journey.md matches the page", () => {
  const section = journey.split("### Levels each user sees")[1].split("\n### ")[0];
  for (const a of AREAS) {
    const shown = users.map(u => {
      const r = levelFor(a, u.areas[a.id]);
      return r.level ? r.level + (r.closeTo ? `, close to ${r.closeTo}` : "") : "Not enough data yet";
    });
    assert.deepEqual(tableRow(section, a.name).slice(1), shown, a.name);
  }
});

test("the page is self-contained", () => {
  assert.doesNotMatch(html, /\ssrc=|<link\b|@import|url\(/i);
  for (const [url] of html.matchAll(/https?:\/\/[^"\s]+/g)) assert.ok(url.startsWith("https://code.claude.com/docs/en/"), url);
  assert.doesNotMatch(html, /innerHTML|\beval\(/);
});

test("saving labels cover every ranked type and reject others", () => {
  assert.equal(savingLabel({ kind: "time", saving: [10, 30] }), "10–30 min a month");
  assert.equal(savingLabel({ kind: "usage", saving: [3, 9] }), "3–9% of usage");
  assert.equal(savingLabel({ kind: "setup" }), "Setup");
  assert.equal(savingLabel({ kind: "safety" }), "Safety");
  assert.throws(() => savingLabel({ kind: "tokens" }), { name: "RangeError" });
});

test("requirement references in the journey exist", () => {
  for (const [id] of journey.matchAll(/\b(?:UC|FR|NFR)\d+\b/g)) assert.ok(requirements.includes(`\n| ${id} |`), id);
});

test("requirement and use case IDs are unique", () => {
  const ids = [...requirements.matchAll(/^\| ((?:UC|FR|NFR|H)\d+) \|/gm)].map(m => m[1]);
  assert.equal(new Set(ids).size, ids.length);
});

test("sharing is never automatic", () => {
  assert.match(requirements, /The skill never sends it/);
  assert.match(journey, /Nothing is sent automatically/);
  assert.match(html, /Nothing is sent automatically/);
});

test("one command runs insights inside, with a fallback", () => {
  for (const id of ["FR35", "FR36", "FR37", "FR38"]) assert.match(requirements, new RegExp(`^\\| ${id} \\|`, "m"));
  assert.match(requirements, /The person runs only `\/usage-coach`/);
  assert.match(journey, /runs `\/insights` internally/);
  assert.match(html, /one command runs Claude's built-in insights/);
});

test("next month's target goes halfway, and finishes small gaps", () => {
  const next = (id, value, options) => goalFor(metric(id), value, options).next;
  assert.equal(next("clearPrompts", 52), "61% or more");
  assert.equal(next("clearPrompts", 59), "65% or more", "rounds towards the target");
  assert.equal(next("clearPrompts", 60), "70% or more", "a 10-point gap is finished");
  assert.equal(next("overlong", 21), "15% or less", "rounds towards the target");
  assert.equal(next("overlong", 20), "Under 10%");
  assert.equal(next("corrections", 2.3), "1.9 or less");
  assert.equal(next("corrections", 1.8), "Under 1.5", "a small gap for an average");
  assert.equal(next("turns", 6, { firstValue: 6 }), "5.4 or less");
  assert.equal(next("powerFeatures", 50, { total: 12 }), "58% or more", "6 to 7 of 12 features");
});

test("one-time fixes and safety go straight to the target", () => {
  for (const id of ["unusedServers", "memoryHealth", "riskyRules", "secretFiles", "skipPermissions"]) assert.equal(goalFor(metric(id), 80).next, "0%", id);
  assert.equal(goalFor(metric("memoryCoverage"), 10).next, "100%");
  assert.equal(goalFor(metric("subagents"), 0).next, "Over 0%");
});

test("met targets are kept, with exact edges", () => {
  const met = (id, value) => goalFor(metric(id), value).met;
  assert.deepEqual([met("clearPrompts", 70), met("clearPrompts", 69.9)], [true, false]);
  assert.deepEqual([met("overlong", 9.9), met("overlong", 10)], [true, false]);
  assert.deepEqual([met("corrections", 1.49), met("corrections", 1.5)], [true, false]);
  assert.deepEqual([met("coldRestarts", 0), met("coldRestarts", 0.4)], [true, false]);
  assert.deepEqual([met("subagents", 0.3), met("subagents", 0)], [true, false]);
  assert.equal(goalFor(metric("powerFeatures"), 800 / 12, { total: 12 }).met, true);
});

test("thin evidence and bad values give no monthly target", () => {
  assert.deepEqual({ ...goalFor(metric("plannedChanges"), null) }, { now: "Not enough data yet", next: "Set when there is enough data", target: "50% or more", met: false });
  for (const bad of [-1, 101, Number.NaN]) assert.throws(() => goalFor(metric("clearPrompts"), bad), { name: "RangeError" });
  assert.throws(() => goalFor(metric("turns"), 5), { name: "RangeError" });
});

test("reaching a target is the same as reaching Advanced", () => {
  for (const m of METRICS.filter(x => x.area)) {
    const a = area(m.area);
    assert.ok(Math.abs(m.target - (a.unit === "share" ? a.advanced * 100 : a.advanced)) < 1e-9, m.name);
    for (const u of users) assert.equal(metricFor(u, m).met, levelFor(a, u.areas[a.id]).level === "Advanced", `${u.name}: ${m.name}`);
  }
});

test("the 26 metrics match in the page, the requirements, the one-pager and the journey", () => {
  const ravi = users.find(u => u.id === "ravi");
  const names = Array.from(METRICS, m => m.name);
  const targets = numbered(part("### 4.2 "));
  assert.equal(names.length, 26);
  for (const heading of ["### 4.2 ", "### 4.3 ", "### 4.4 "]) assert.deepEqual(numbered(part(heading)).map(r => r[1]), names, heading);
  const table = journey.split("### All 26 metrics")[1].split("\n## ")[0];
  const listed = summary.split("## The 26 metrics")[1].split("\n## ")[0].split("\n").filter(l => l.startsWith("| **")).join(", ");
  METRICS.forEach((m, i) => {
    const goal = metricFor(ravi, m);
    const target = m.fromFirst ? "20% below your first report" : goal.target;
    assert.deepEqual([targets[i][2], targets[i][3].replace(" (8 of 12)", ""), targets[i][4], targets[i][5]], [m.measure, target, goal.now, goal.next], m.name);
    assert.ok(listed.toLowerCase().includes(`${m.name} (${target})`.toLowerCase()), `one-pager: ${m.name}`);
    const shown = users.map(u => metricFor(u, m)).map(g => g.met ? `${g.now} → keep` : g.now.startsWith("Not") ? g.now : `${g.now} → ${g.next}`);
    assert.deepEqual(tableRow(table, m.name).slice(1, 4), shown, `journey: ${m.name}`);
  });
});

test("every metric has a saving type, and every ranked one a feature", () => {
  const guide = numbered(part("### 4.4 "));
  const types = new Set(["Time", "Usage", "Setup", "Safety", "Linked", "Headline"]);
  numbered(part("### 4.3 ")).forEach(([, name, source, , type, rule], i) => {
    assert.ok(source && rule && types.has(type), name);
    const [, , feature, how, related, link] = guide[i];
    if (type === "Headline") return assert.equal(feature, "None", name);
    assert.ok(feature && feature !== "None" && how && related, name);
    assert.match(link, /\]\(https:\/\/code\.claude\.com\/docs\/en\/[a-z-]+(#[a-z0-9-]+)?\)$/, name);
  });
  assert.equal(part("## 16. ").split("\n").filter(l => /\| R[23] \|/.test(l)).length, 28);
});

test("each top 3 action shows a goal that is not met yet", () => {
  for (const u of users) for (const t of u.top) {
    assert.ok(metric(t.metric), `${t.title}: ${t.metric}`);
    assert.equal(metricFor(u, metric(t.metric)).met, false, `${u.name}: ${t.title}`);
  }
  for (const u of users) for (const p of u.progress) for (const key of ["habit", "change", "target", "status"]) assert.ok(p[key], `${u.name}: ${key}`);
});

test("requirements form one unbroken table in order", () => {
  for (const [heading, prefix] of [["## 9. ", "FR"], ["## 10. ", "NFR"]]) {
    const lines = part(heading).split("\n").slice(1).join("\n").trim().split("\n");
    assert.ok(lines.every(line => line.startsWith("|")), `a blank line splits ${heading}`);
    const ids = lines.map(line => line.match(new RegExp(`^\\| ${prefix}(\\d+) `))?.[1]).filter(Boolean).map(Number);
    assert.deepEqual(ids, ids.map((_, i) => i + 1));
  }
});

test("section references exist", () => {
  const sections = new Set([...requirements.matchAll(/^#{2,3} (\d+(?:\.\d+)?)/gm)].map(m => m[1]));
  for (const text of [requirements, journey, summary]) for (const [, id] of text.matchAll(/§(\d+(?:\.\d+)?)/g)) assert.ok(sections.has(id), `§${id}`);
});

test("commands match in the one-pager and the requirements", () => {
  const commands = text => [...text.matchAll(/^\| `(\/usage-coach[^`]*)` \|/gm)].map(m => m[1]).sort();
  assert.deepEqual(commands(summary), commands(requirements));
});

test("links between live and archived documents work", () => {
  for (const folder of [docs, new URL("archive/", docs)]) {
    for (const file of readdirSync(folder).filter(name => name.endsWith(".md"))) {
      for (const [, target, id] of readFileSync(new URL(file, folder), "utf8").matchAll(/\]\(((?!https?:|#)[^)#\s]+)(?:#([^)]+))?\)/g)) {
        assert.ok(existsSync(new URL(target, folder)), `${file}: ${target}`);
        if (id && target.endsWith("user-journey.html")) assert.ok(users.some(u => u.id === id), id);
      }
    }
  }
  for (const live of [requirements, journey, summary, html]) assert.doesNotMatch(live, /requirements-v[123]/);
});

test("every metric that needs work opens with examples, and met ones don't", () => {
  for (const u of users) {
    for (const id of Object.keys(u.details)) assert.ok(metric(id), `${u.name}: ${id}`);
    for (const m of METRICS) {
      const goal = metricFor(u, m), detail = u.details[m.id];
      const expected = !goal.met && goal.now !== "Not enough data yet";
      assert.equal(Boolean(detail), expected, `${u.name}: ${m.name}`);
      if (!detail) continue;
      assert.ok(detail.cause && detail.logs.length, `${u.name}: ${m.name}`);
      for (const log of detail.logs) assert.ok(log.when && log.where && log.happened, `${u.name}: ${m.name}`);
      if (detail.better) assert.equal(detail.better.length, 2);
    }
  }
});

test("the feature coach uses the requirements' feature guide word for word", () => {
  const plain = text => text.replaceAll("`", "");
  const rows = numbered(part("### 4.4 ")).filter(row => row[2] !== "None");
  assert.equal(rows.length, 24);
  assert.equal(Object.keys(guide).length, 24);
  for (const [, name, feature, how, related, link] of rows) {
    const entry = guide[METRICS.find(m => m.name === name).id];
    assert.deepEqual(entry, { feature: plain(feature), how: plain(how), related: plain(related), docs: link.match(/\((https[^)]+)\)/)[1] }, name);
  }
});

test("the click-through example in the journey matches the page", () => {
  const { clearPrompts } = users.find(u => u.id === "ravi").details;
  for (const text of [clearPrompts.logs[0].said, clearPrompts.cause, clearPrompts.better[1], guide.clearPrompts.how]) assert.ok(journey.includes(text), text);
});
