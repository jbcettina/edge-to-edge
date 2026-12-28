const test = require("node:test");
const assert = require("node:assert");
const { run } = require("../plugin/src/transform.js");

const work = (id, more) => ({ id, title: "Bridge", artist: "Hiroshige", date: "1857", kind: "print", orientation: "landscape", start: 1857, end: 1857, tags: "bridge river", ...more });
const works = [
  ...Array.from({ length: 10 }, (_, i) => work(`aic-${i}`)),
  work("cma-1", { title: "Yosemite", kind: "photograph", start: 1870, end: 1880, tags: "valley" }),
  work("cma-2", { orientation: "portrait" }),
];
const X = { width: 1872, height: 1404 }, OG = { width: 800, height: 480 };
const go = (settings = {}, device = X, feed = works) => run({ base: "https://a/", works: feed, trmnl: { user: { utc_offset: -18000 }, device, plugin_settings: { custom_fields_values: settings } } });

test("each screen gets its own file", () => {
  assert.match(go().full.url, /^https:\/\/a\/art\/.*-x\.jpg$/);
  assert.match(go({}, OG).full.url, /-og\.jpg$/);
  assert.match(go({ fit: "whole" }, OG).full.url, /-whole\.jpg$/);
  assert.deepEqual([go().fit, go({ fit: "whole" }).fit], ["cover", "contain"]);
});

test("other screens get the file nearest their shape", () => {
  const file = (width, height) => go({}, { width, height }).full.url.match(/-(\w+)\.jpg$/)[1];
  for (const [w, h] of [[800, 600], [600, 800], [648, 480], [600, 448], [400, 300], [1448, 1072]]) assert.equal(file(w, h), "x", `${w}x${h}`);
  for (const [w, h] of [[800, 480], [480, 800], [600, 400], [792, 528], [960, 540], [400, 240]]) assert.equal(file(w, h), "og", `${w}x${h}`);
  assert.match(run({ base: "", works, trmnl: {} }).full.url, /-og\.jpg$/);
});

test("follows how the device is mounted, unless told", () => {
  assert.match(go({}, { width: 1404, height: 1872 }).full.url, /cma-2/);
  assert.match(go({ orientation: "portrait" }).full.url, /cma-2/);
  assert.doesNotMatch(go({ orientation: "landscape" }, { width: 480, height: 800 }).full.url, /cma-2/);
});

test("filters", () => {
  assert.match(go({ style: "photograph" }).full.url, /cma-1/);
  assert.match(go({ search: "YOSEMITE" }).full.url, /cma-1/);
  assert.match(go({ year_from: "1875" }).full.url, /cma-1/);
  assert.match(go({ museum: "cma" }).full.url, /cma-1/);
  assert.match(go({ museum: "aic", year_to: "1860" }).full.url, /aic-/);
});

test("no match shows other art and says so", () => {
  const r = go({ search: "submarine" });
  assert.ok(r.full.url && r.nothing_matched);
  assert.equal(go().nothing_matched, false);
});

test("a search with only upright art still shows it", () => assert.match(go({ museum: "cma", style: "print" }).full.url, /cma-2/));

test("shows everything once before repeating", () => {
  let state = {};
  const urls = Array.from({ length: 10 }, () => {
    const r = run({ base: "", works: works.slice(0, 10), trmnl: { device: X, state } });
    state = r.trmnl_state;
    return r.full.url;
  });
  assert.equal(new Set(urls).size, 10);
  const again = run({ base: "", works: works.slice(0, 10), trmnl: { device: X, state } });
  assert.equal(again.full.url, urls[0]);
});

test("caption is off unless switched on", () => assert.deepEqual([go().caption, go({ caption: "false" }).caption, go({ caption: "true" }).caption], [false, false, true]));

test("an empty feed doesn't crash", () => assert.equal(go({}, X, []).full, null));

test("long titles are cut at a word", () => {
  const one = (title) => go({}, X, [work("aic-1", { title })]).full.title;
  assert.equal(one("Under the Wave off Kanagawa (Kanagawa oki nami ura)"), "Under the Wave off Kanagawa…");
  assert.equal(one("A view of the city and harbor, from the hill above"), "A view of the city and harbor, from…");
  assert.equal(one("Bridge (at night)"), "Bridge (at night)");
  assert.equal(one("[A prospect of the colleges in Cambridge in New England.]"), "A prospect of the colleges in…");
  assert.equal(one("[Bridge] and [river]"), "[Bridge] and [river]");
});
