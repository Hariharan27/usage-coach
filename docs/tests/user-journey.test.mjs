import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { test } from "node:test";
import vm from "node:vm";

const docs = new URL("../", import.meta.url);
const read = name => readFileSync(new URL(name, docs), "utf8");
const html = read("user-journey.html");
const journey = read("user-journey.md");
const requirements = read("requirements-v3.md");

function script(id) {
  const match = html.match(new RegExp(`<script[^>]*id="${id}"[^>]*>([\\s\\S]*?)</script>`));
  assert.ok(match, `script ${id} is missing`);
  return match[1];
}
const { users } = JSON.parse(script("journey-data"));
const { AREAS, levelFor, describe } = vm.runInNewContext(`${script("journey-logic")}\n({AREAS, levelFor, describe})`);
const area = id => AREAS.find(a => a.id === id);
const level = (id, count, total) => levelFor(area(id), { count, total }).level;
const cells = line => line.split("|").slice(1, -1).map(c => c.trim());
const tableRow = (text, name) => cells(text.split("\n").find(l => l.startsWith(`| ${name} |`)) ?? assert.fail(`no row for ${name}`));

test("levels change exactly on the section 2.7 thresholds", () => {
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
  for (const a of AREAS.filter(x => x.id !== "features")) {
    const [, , basic, , advanced] = tableRow(requirements, a.name);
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
    for (const t of u.top) if (t.saving) assert.equal(t.saving[1], t.saving[0] * 3, "a 25-75% range");
    const firstOther = u.top.findIndex(t => !t.safety);
    assert.ok(u.top.slice(firstOther).every(t => !t.safety), "safety comes first");
  }
  assert.equal(users[0].progress.length, 0, "no progress on a first run");
});

test("the levels table in user-journey.md matches the page", () => {
  const section = journey.split("### Levels each user sees")[1];
  for (const a of AREAS) {
    const shown = users.map(u => {
      const r = levelFor(a, u.areas[a.id]);
      return r.level ? r.level + (r.closeTo ? `, close to ${r.closeTo}` : "") : "Not enough data yet";
    });
    assert.deepEqual(tableRow(section, a.name).slice(1), shown, a.name);
  }
});

test("the page is self-contained", () => {
  assert.doesNotMatch(html, /https?:\/\/|\ssrc=|<link\b|@import|url\(/i);
  assert.doesNotMatch(html, /innerHTML|\beval\(/);
});

test("links between the documents work", () => {
  assert.match(requirements, /\]\(user-journey\.md\)/);
  assert.match(requirements, /\]\(user-journey\.html\)/);
  for (const [, file, , id] of journey.matchAll(/\]\(([^)#]+)(#([^)]+))?\)/g)) {
    assert.ok(existsSync(new URL(file, docs)), file);
    if (id) assert.ok(users.some(u => u.id === id), id);
  }
});
