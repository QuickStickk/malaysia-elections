import test from "node:test";
import assert from "node:assert/strict";
import { pickVintage, boundaryPlan, joinSeats, compareElections, applicableSuccessors, applySuccessors } from "../js/data.js";
import { featureCollection } from "../js/topojson.js";

const poly = (x) => ({ type: "Polygon", coordinates: [[[x, 0], [x + 1, 0], [x + 1, 1], [x, 1], [x, 0]]] });
const feat = (props, x = 0) => ({ type: "Feature", properties: props, geometry: poly(x) });
const layer = (region, features, proxy = false, vintage = 2018) => ({ region, features, proxy, vintage });

test("boundary vintage: newest at or before the election; older-than-all becomes a proxy", () => {
  assert.deepEqual(pickVintage([1958, 1974, 2018], 1999), { year: 1974, proxy: false });
  assert.deepEqual(pickVintage([1958, 1974], 1955), { year: 1958, proxy: true });
  assert.equal(pickVintage([], 2000), null);
});

test("boundary plan: federal uses a layer per region present, no layer without a catalogue entry", () => {
  const meta = {
    catalogue: { kinds: { parliament: { peninsular: { label: "Peninsular", years: [2003, 2018] }, sabah: { label: "Sabah", years: [2003, 2019] } },
      dun: { sarawak: { label: "Sarawak", years: [2015] } } } },
    assets: { assets: { "peninsular_2018_parlimen.topojson": { file: "p.json" }, "sabah_2003_parlimen.topojson": { file: "s.json" } } },
  };
  const rows = [{ state: "SELANGOR" }, { state: "SABAH" }];
  const plan = boundaryPlan({ level: "federal", rows, year: 2018 }, meta);
  assert.deepEqual(plan.map((p) => [p.region, p.vintage, p.url]), [["peninsular", 2018, "data/boundaries/assets/p.json"], ["sabah", 2003, "data/boundaries/assets/s.json"]]);
  assert.deepEqual(boundaryPlan({ level: "state", rows: [], stateName: "Singapore", year: 1963 }, meta), []);
  const missing = boundaryPlan({ level: "state", rows: [], stateName: "Sarawak", year: 2021 }, meta);
  assert.equal(missing[0].url, null);
});

test("boundary plan: Singapore gets its own state layer and a context shape on the 1964 federal map only", () => {
  const meta = {
    catalogue: { kinds: {
      parliament: { peninsular: { label: "Peninsular", years: [1958] }, singapore: { label: "Singapore outline", years: [1964], contextYears: [1964] } },
      dun: { singapore: { label: "Singapore (estimated)", years: [1963] } } } },
    assets: { assets: {} },
  };
  const rows = [{ state: "SELANGOR" }];
  const regions = (year) => boundaryPlan({ level: "federal", rows, year }, meta).map((p) => p.region);
  assert.deepEqual(regions(1964), ["peninsular", "singapore"]);
  assert.deepEqual(regions(1959), ["peninsular"]);
  assert.deepEqual(regions(1969), ["peninsular"]);
  const state = boundaryPlan({ level: "state", rows: [], stateName: "Singapore", year: 1963 }, meta);
  assert.deepEqual(state.map((p) => [p.region, p.vintage, p.proxy]), [["singapore", 1963, false]]);
});

test("federal join: by code within the same region only", () => {
  const rows = [{ code: "P. 001", name: "A", state: "PERLIS" }, { code: "P. 001", name: "B", state: "SABAH" }];
  const layers = [
    layer("peninsular", [feat({ code_parlimen: "P.001", parlimen: "A" })]),
    layer("sabah", [feat({ code_parlimen: "P.001", parlimen: "B" })], false, 2019),
  ];
  const { shapes, matched } = joinSeats({ level: "federal", year: 2022, rows, layers });
  assert.equal(matched, 2);
  assert.equal(shapes[0].row.name, "A");
  assert.equal(shapes[1].row.name, "B");
});

test("federal join: duplicate codes in the results never match", () => {
  const rows = [{ code: "P. 001", name: "A", state: "PERLIS" }, { code: "P.001", name: "A2", state: "PERLIS" }];
  const { matched } = joinSeats({ level: "federal", year: 2022, rows, layers: [layer("peninsular", [feat({ code_parlimen: "P.001" })])] });
  assert.equal(matched, 0);
});

test("1955 name fallback needs a unique exact name on both sides", () => {
  const rows = [{ code: "NO. 1", name: "KUALA KANGSAR", state: "PERAK" }, { code: "NO. 2", name: "TWIN", state: "PERAK" }, { code: "NO. 3", name: "TWIN", state: "PERAK" }];
  const layers = [layer("peninsular", [feat({ code_parlimen: "P.001", parlimen: "Kuala Kangsar" }), feat({ code_parlimen: "P.002", parlimen: "Twin" })], false, 1954)];
  const { shapes, matched, byName } = joinSeats({ level: "federal", year: 1955, rows, layers });
  assert.equal(matched, 1);
  assert.equal(byName, 1);
  assert.equal(shapes[0].method, "name");
  assert.equal(shapes[1].row, null);
});

test("name fallback is off for years without a documented reason", () => {
  const rows = [{ code: "NO. 1", name: "KUALA KANGSAR", state: "PERAK" }];
  const layers = [layer("peninsular", [feat({ code_parlimen: "P.001", parlimen: "Kuala Kangsar" })])];
  assert.equal(joinSeats({ level: "federal", year: 1959, rows, layers }).matched, 0);
});

test("proxy layers are never coloured", () => {
  const rows = [{ code: "N.01", name: "X", state: "Perak" }];
  const layers = [layer("peninsular", [feat({ code_dun: "N.01", dun: "X", state: "PERAK" })], true, 1958)];
  const out = joinSeats({ level: "state", year: 1955, stateName: "Perak", rows, layers });
  assert.equal(out.matched, 0);
  assert.equal(out.proxy, true);
});

test("state join keeps only the chosen state's polygons", () => {
  const rows = [{ code: "N.01", name: "X", state: "Perak" }];
  const layers = [layer("peninsular", [feat({ code_dun: "N.01", dun: "X", state: "PERAK" }), feat({ code_dun: "N.01", dun: "Y", state: "KEDAH" }, 2)])];
  const { shapes, matched } = joinSeats({ level: "state", year: 2018, stateName: "Perak", rows, layers });
  assert.equal(shapes.length, 1);
  assert.equal(matched, 1);
});

test("compare: seat deltas, changed seats by unique name, successor relabelling", () => {
  const now = [{ name: "A", group: "GPS", winnerParty: "PBB" }, { name: "B", group: "PH", winnerParty: "DAP" }, { name: "C", group: "GPS", winnerParty: "PBB" }];
  const before = [{ name: "A", state: "Sarawak", group: "BN", winnerParty: "PBB" }, { name: "B", state: "Sarawak", group: "BN", winnerParty: "SUPP" }, { name: "C", state: "Sarawak", group: "BN", winnerParty: "PBB" }];
  const raw = compareElections("state", now, before);
  assert.deepEqual(raw.changed.map((c) => c.row.name), ["B"]);   // A and C: same party under a renamed coalition
  const succ = applicableSuccessors([{ from: "BN", to: "GPS", since: 2018, scope: { level: "state", state: "Sarawak" }, reason: "x" }],
    { level: "state", stateName: "Sarawak", olderYear: 2016, newerYear: 2021 });
  assert.equal(succ.length, 1);
  const mapped = compareElections("state", now, applySuccessors(before, succ));
  assert.deepEqual(mapped.changed.map((c) => [c.row.name, c.from, c.to]), [["B", "SUPP", "DAP"]]);
  assert.deepEqual(mapped.delta.get("GPS"), { now: 2, before: 3, diff: -1 });
  // scope and dates are respected
  assert.equal(applicableSuccessors([{ from: "BN", to: "GPS", since: 2018, scope: { level: "state", state: "Sarawak" } }], { level: "state", stateName: "Sabah", olderYear: 2016, newerYear: 2021 }).length, 0);
  assert.equal(applicableSuccessors([{ from: "BN", to: "GPS", since: 2018, scope: { level: "any" } }], { level: "state", stateName: "X", olderYear: 2018, newerYear: 2021 }).length, 0);
});

test("direct candidates fall back to the coalition, and a real party switch counts", () => {
  const now = [{ name: "A", group: "GPS", winnerParty: "PBB" }, { name: "B", group: "PH", winnerParty: "DAP" }, { name: "C", group: "GPS", winnerParty: "PBB" }];
  const before = [{ name: "A", group: "BN", winnerParty: "Direct (no party)" }, { name: "B", group: "PH", winnerParty: "Direct (no party)" }, { name: "C", group: "BN", winnerParty: "PKR" }];
  const out = compareElections("state", now, before);
  // A: direct vs PBB and coalition differs -> counts; B: direct vs DAP but same coalition -> does not; C: real switch
  assert.deepEqual(out.changed.map((c) => c.row.name).sort(), ["A", "C"]);
});

test("same seat name twice in one election is never compared", () => {
  const now = [{ name: "A", group: "X" }, { name: "A", group: "X" }];
  const before = [{ name: "A", group: "Y" }];
  assert.equal(compareElections("state", now, before).comparable, 0);
});

test("TopoJSON: delta-encoded arcs, reversed arcs and transforms decode correctly", () => {
  const topo = {
    type: "Topology", transform: { scale: [0.5, 0.5], translate: [100, 1] },
    arcs: [[[0, 0], [2, 0], [0, 2]], [[2, 2], [-2, 0], [0, -2]]],
    objects: { o: { type: "GeometryCollection", geometries: [{ type: "Polygon", arcs: [[0, 1]], properties: { code_dun: "N.01" } }] } },
  };
  const fc = featureCollection(topo);
  assert.deepEqual(fc.features[0].properties, { code_dun: "N.01" });
  assert.deepEqual(fc.features[0].geometry.coordinates[0], [[100, 1], [101, 1], [101, 2], [100, 2], [100, 1]]);
  assert.throws(() => featureCollection({ type: "Nope" }), /Topology/);
  assert.throws(() => featureCollection({ ...topo, objects: { o: { type: "Polygon", arcs: [[9]] } } }), /out of range/);
});

import { compareSelected } from "../js/data.js";

const SARAWAK_SUCCESSOR = [{ from: "BN", to: "GPS", since: 2018, scope: { level: "state", state: "Sarawak" }, reason: "x" }];
const SEATS_2016 = [
  { name: "A", state: "Sarawak", group: "BN", winnerParty: "PBB" }, { name: "B", state: "Sarawak", group: "BN", winnerParty: "SUPP" },
  { name: "C", state: "Sarawak", group: "BN", winnerParty: "PBB" }, { name: "D", state: "Sarawak", group: "PH", winnerParty: "PKR" },
];
const SEATS_2021 = [
  { name: "A", state: "Sarawak", group: "GPS", winnerParty: "PBB" }, { name: "B", state: "Sarawak", group: "PH", winnerParty: "DAP" },
  { name: "C", state: "Sarawak", group: "GPS", winnerParty: "PBB" }, { name: "D", state: "Sarawak", group: "PH", winnerParty: "PKR" },
];
const compareBoth = (opts = {}) => {
  const base = { successors: SARAWAK_SUCCESSOR, useSuccessors: true, ...opts };
  return {
    forward: compareSelected("state", SEATS_2021, SEATS_2016, "group", { selectedYear: 2021, otherYear: 2016, ...base }),
    reverse: compareSelected("state", SEATS_2016, SEATS_2021, "group", { selectedYear: 2016, otherYear: 2021, ...base }),
  };
};

test("comparison gives the same changed seats whichever election is selected", () => {
  const { forward, reverse } = compareBoth();
  assert.equal(forward.changed.length, 1);
  assert.equal(reverse.changed.length, forward.changed.length);
  assert.equal(forward.comparable, 4);
  assert.equal(reverse.comparable, forward.comparable);
});

test("changed seats always read older winner -> newer winner", () => {
  const { forward, reverse } = compareBoth();
  for (const c of [forward.changed[0], reverse.changed[0]]) {
    assert.equal(c.from, "SUPP");
    assert.equal(c.to, "DAP");
    assert.equal(c.fromGroup, "GPS");   // BN relabelled to its successor, chronologically
    assert.equal(c.toGroup, "PH");
  }
});

test("changed[].row and pairs always belong to the selected election", () => {
  const { forward, reverse } = compareBoth();
  assert.ok(SEATS_2021.includes(forward.changed[0].row));
  assert.equal(forward.changed[0].prev.name, "B");   // counterpart seat (a relabelled copy when successors apply)
  assert.equal(forward.changed[0].prev._was, "BN");
  assert.ok(SEATS_2016.includes(reverse.changed[0].row));
  assert.ok(SEATS_2021.includes(reverse.changed[0].prev));
  for (const row of SEATS_2016) assert.ok(reverse.pairs.has(row));
  for (const row of SEATS_2021) assert.ok(forward.pairs.has(row));
  assert.equal(reverse.pairs.get(SEATS_2016[1]), SEATS_2021[1]);
});

test("seat-count deltas are selected-minus-other and line up with the selected election's labels", () => {
  const { forward, reverse } = compareBoth();
  assert.deepEqual(forward.delta.get("GPS"), { now: 2, before: 3, diff: -1 });   // BN counted as GPS
  assert.deepEqual(reverse.delta.get("BN"), { now: 3, before: 2, diff: 1 });     // 2016 bars are labelled BN
  assert.equal(reverse.delta.get("GPS"), undefined);
});

test("successor relabelling can be switched off in either direction", () => {
  const { forward, reverse } = compareBoth({ useSuccessors: false });
  assert.deepEqual(forward.delta.get("GPS"), { now: 2, before: 0, diff: 2 });
  assert.deepEqual(reverse.delta.get("BN"), { now: 3, before: 0, diff: 3 });
  assert.equal(forward.changed.length, reverse.changed.length);
});

import { readFileSync } from "node:fs";

test("the shipped successor list relabels Alliance variants as BN across 1974, and BN as GPS only in Sarawak", () => {
  const list = JSON.parse(readFileSync(new URL("../data/successors.json", import.meta.url))).successors;
  const g = (level, stateName, olderYear, newerYear) => applicableSuccessors(list, { level, stateName, olderYear, newerYear }).map((s) => s.from);
  assert.deepEqual(g("state", "Sarawak", 1969, 1979).sort(), ["ALLIANCE", "SABAH ALLIANCE", "SARAWAK ALLIANCE"]);
  assert.ok(g("federal", "", 1969, 1974).includes("SABAH ALLIANCE"));
  assert.ok(!g("federal", "", 1974, 1982).includes("SARAWAK ALLIANCE"));   // both elections are after the change
  assert.deepEqual(g("state", "Sarawak", 2016, 2021), ["BN"]);
  assert.deepEqual(g("federal", "", 2013, 2018), []);    // GE14 itself was still labelled BN
  assert.deepEqual(g("federal", "", 2018, 2022), ["BN"]);
  assert.deepEqual(g("state", "Selangor", 2013, 2018), []);
});

test("federal 2018 vs 2022 counts only Sarawak BN seats as GPS successors", () => {
  const load = (y) => JSON.parse(readFileSync(new URL(`../data/build/federal/${y}.json`, import.meta.url))).rows;
  const list = JSON.parse(readFileSync(new URL("../data/successors.json", import.meta.url))).successors;
  const successors = applicableSuccessors(list, { level: "federal", stateName: null, olderYear: 2018, newerYear: 2022 });
  assert.deepEqual(successors.map((s) => s.from), ["BN"]);
  const run = (useSuccessors) => compareSelected("federal", load(2022), load(2018), "group", { selectedYear: 2022, otherYear: 2018, successors, useSuccessors });
  const plain = run(false).delta, relabelled = run(true).delta;
  assert.deepEqual(plain.get("BN"), { now: 30, before: 79, diff: -49 });
  assert.deepEqual(plain.get("GPS"), { now: 23, before: 0, diff: 23 });
  // 19 Sarawak BN seats in 2018 move to GPS; the other 60 BN seats stay BN
  assert.deepEqual(relabelled.get("BN"), { now: 30, before: 60, diff: -30 });
  assert.deepEqual(relabelled.get("GPS"), { now: 23, before: 19, diff: 4 });
  // the same comparison read from the older election's side agrees
  const back = compareSelected("federal", load(2018), load(2022), "group", { selectedYear: 2018, otherYear: 2022, successors, useSuccessors: true }).delta;
  // read from 2018, 2022's 23 Sarawak GPS seats count as BN (30 + 23), and Peninsular BN is untouched
  assert.deepEqual(back.get("BN"), { now: 79, before: 53, diff: 26 });
  assert.equal(back.get("GPS"), undefined);
});

test("a state-scoped successor does not relabel a seat whose state is unknown or different", () => {
  const successor = [{ from: "BN", to: "GPS", since: 2018, scope: { level: "any", state: "Sarawak" } }];
  const rows = [
    { name: "A", state: "SARAWAK", group: "BN" }, { name: "B", state: "SELANGOR", group: "BN" }, { name: "C", group: "BN" },
  ];
  assert.deepEqual(applySuccessors(rows, successor).map((r) => r.group), ["GPS", "BN", "BN"]);
});

test("boundary plan: a catalogue exception picks the map that was in force and marks renumbered elections", () => {
  const meta = {
    catalogue: { kinds: { dun: { sabah: { label: "Sabah", years: [1984, 1994], vintageFor: { 1994: 1984 } } },
      parliament: { sarawak: { label: "Sarawak", years: [1996], joinByName: { 2004: true } } } } },
    assets: { assets: {} },
  };
  const state = (year) => boundaryPlan({ level: "state", rows: [], stateName: "Sabah", year }, meta)[0];
  assert.equal(state(1994).vintage, 1984);
  assert.equal(state(1994).proxy, false);
  assert.equal(state(1999).vintage, 1994);
  const federal = (year) => boundaryPlan({ level: "federal", rows: [{ state: "SARAWAK" }], year }, meta)[0];
  assert.equal(federal(2004).joinByName, true);
  assert.equal(federal(1999).joinByName, undefined);
});

test("renumbered elections join by name and never by seat number", () => {
  const rows = [{ code: "P.192", name: "MAS GADING", state: "SARAWAK" }, { code: "P.193", name: "SANTUBONG", state: "SARAWAK" }];
  const shapes = [feat({ code_parlimen: "P.192", parlimen: "P.192 Baram" }, 0), feat({ code_parlimen: "P.165", parlimen: "P.165 Mas Gading" }, 2)];
  const out = joinSeats({ level: "federal", year: 2004, rows, layers: [{ ...layer("sarawak", shapes), joinByName: true }] });
  assert.deepEqual(out.shapes.map((s) => s.row && s.row.name), [null, "MAS GADING"]);
});

test("a documented swap of two seat numbers is undone, in that state only", () => {
  const rows = [{ code: "N.17", name: "KAJANG" }, { code: "N.18", name: "SEMENYIH" }];
  const shapes = [feat({ code_dun: "N.17", dun: "N.17 Semenyih", state: "Selangor" }, 0), feat({ code_dun: "N.18", dun: "N.18 Kajang", state: "Selangor" }, 2)];
  const join = (swapCodes) => joinSeats({ level: "state", year: 1982, stateName: "Selangor", rows, layers: [{ ...layer("peninsular", shapes), swapCodes }] })
    .shapes.map((s) => s.row.name);
  assert.deepEqual(join({ SELANGOR: [["N.17", "N.18"]] }), ["SEMENYIH", "KAJANG"]);
  assert.deepEqual(join({ PERAK: [["N.17", "N.18"]] }), ["KAJANG", "SEMENYIH"]);
});
