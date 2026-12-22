import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { displayName } from "../js/lib.js";
import { partyColour } from "../js/palette.js";
import { buildTrend, trendLegend, trendSVG } from "../js/trend.js";
import { joinSeats } from "../js/data.js";
import { packGrid } from "../js/map.js";
import { legendHTML, seatRowsHTML, cardHTML } from "../js/ui.js";

const poly = (x) => ({ type: "Polygon", coordinates: [[[x, 0], [x + 1, 0], [x + 1, 1], [x, 1], [x, 0]]] });

test("displayName turns source capitals into title case and leaves mixed-case names alone", () => {
  assert.equal(displayName("PADANG BESAR"), "Padang Besar");
  assert.equal(displayName("KULIM-BANDAR BAHARU"), "Kulim-Bandar Baharu");
  assert.equal(displayName("BESERI/TITI TINGGI"), "Beseri/Titi Tinggi");
  assert.equal(displayName("BA'KELALAN"), "Ba'kelalan");
  assert.equal(displayName("PENANG (SETTLEMENT OF)"), "Penang (Settlement of)");
  assert.equal(displayName("PJ SELATAN"), "PJ Selatan");
  assert.equal(displayName("Choa Chu Kang"), "Choa Chu Kang");
  assert.equal(displayName(null), "");
});

test("seat and state names are shown in title case, candidate names exactly as supplied", () => {
  const row = { id: "P. 001", code: "P. 001", name: "PADANG BESAR", state: "PERLIS", group: "PN", winner: "PN - PAS", winnerParty: "PAS",
    winnerCandidate: "RUSHDAN BIN RUSMI", candidates: [{ name: "RUSHDAN BIN RUSMI", party: "PAS", coalition: "PN", votes: 10 }] };
  assert.match(seatRowsHTML([row], "group", null, "federal"), /Padang Besar[\s\S]*Perlis/);
  const card = cardHTML(row, { mode: "group", level: "federal", doc: { year: 2022 } });
  assert.match(card, /Padang Besar/);
  assert.match(card, /RUSHDAN BIN RUSMI/);
});

test("PPBM is Bersatu, so it takes Bersatu's colour", () => {
  assert.equal(partyColour("PPBM"), partyColour("BERSATU"));
});

test("every group that ever held 8% of seats keeps its own colour, however many there are", () => {
  const counts = Object.fromEntries("ABCDEFGHIJKL".split("").map((k) => [k, 8]));
  const { groups } = buildTrend([{ year: 2000, label: "2000", seats: 100, counts: { ...counts, TINY: 4 } }]);
  assert.equal(groups.length, 13);
  assert.equal(groups.at(-1), "Other");
});

test("the trend legend joins a renamed group's two labels into one entry", () => {
  assert.deepEqual(trendLegend(["BN", "ALLIANCE", "PH", "PMIP", "PAS", "Other"]).map((g) => g.label),
    ["ALLIANCE / BN", "PH", "PMIP / PAS", "Other"]);
  assert.deepEqual(trendLegend(["BN", "PAS"]).map((g) => g.label), ["BN", "PAS"]);
});

test("the trend chart marks a majority on every column and the selected election", () => {
  const trend = buildTrend([{ year: 2018, label: "a", seats: 222, counts: { PH: 222 } }, { year: 2022, label: "b", seats: 222, counts: { PH: 222 } }]);
  const svg = trendSVG(trend, { width: 900, selected: 2022 });
  assert.equal(svg.match(/class="tick"/g).length, 2);
  assert.equal(svg.match(/aria-current="true"/g).length, 1);
  assert.match(svg, /viewBox="0 0 900 /);
  assert.match(svg, /majority 112/);
});

test("Labuan's shape sits in the Peninsular layer but belongs with Sabah, and only Labuan's row can match it", () => {
  const rows = [{ code: "P. 166", name: "LABUAN", state: "WILAYAH PERSEKUTUAN LABUAN" }, { code: "P. 167", name: "KUDAT", state: "SABAH" }];
  const layers = [
    { region: "peninsular", vintage: 2018, proxy: false, features: [
      { properties: { code_parlimen: "P.166", parlimen: "P.166 Labuan", state: "W.P. Labuan" }, geometry: poly(115) }] },
    { region: "sabah", vintage: 2019, proxy: false, features: [{ properties: { code_parlimen: "P.167", parlimen: "Kudat", state: "Sabah" }, geometry: poly(116) }] },
  ];
  const { shapes, matched } = joinSeats({ level: "federal", year: 2022, rows, layers });
  assert.equal(matched, 2);
  assert.deepEqual(shapes.map((s) => [s.region, s.row.name]), [["sabah", "LABUAN"], ["sabah", "KUDAT"]]);
  const other = joinSeats({ level: "federal", year: 2022, rows: [{ code: "P. 166", name: "X", state: "SABAH" }], layers });
  assert.equal(other.matched, 0);
});

test("the seat grid fills its frame: 222 seats in 16 blocks get tiles of at least 24px on a desktop map", () => {
  const sizes = [3, 15, 14, 8, 13, 24, 14, 22, 11, 1, 8, 6, 26, 1, 25, 31];
  const plan = packGrid(sizes, 936, 640, { labels: true });
  assert.ok(plan.tile * plan.scale >= 24, `tile is ${(plan.tile * plan.scale).toFixed(1)}px`);
  assert.equal(plan.blocks.length, sizes.length);
  for (const b of plan.blocks) assert.ok(b.x >= 0 && b.y >= 0);
});

test("the map legend separates unselected seats from seats with no result", () => {
  const result = { entries: [{ key: "PH", count: 2 }, { key: "PN", count: 1 }] };
  assert.doesNotMatch(legendHTML(result, new Set(), { unjoined: false }), /No result|Not selected/);
  assert.match(legendHTML(result, new Set(["PH"]), { unjoined: true }), /Not selected[\s\S]*No result joined/);
});

test("the automatic and the chosen dark theme define the same values", () => {
  const css = readFileSync(new URL("../css/style.css", import.meta.url), "utf8");
  const vars = (block) => block.match(/--[\w-]+:\s*[^;]+;/g).map((s) => s.replace(/\s+/g, " "));
  const auto = /:root:not\(\[data-theme="light"\]\)\s*\{([^}]*)\}/.exec(css), chosen = /:root\[data-theme="dark"\]\s*\{([^}]*)\}/.exec(css);
  assert.ok(auto && chosen);
  assert.deepEqual(vars(auto[1]), vars(chosen[1]));
});
