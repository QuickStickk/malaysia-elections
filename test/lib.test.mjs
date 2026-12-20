import test from "node:test";
import assert from "node:assert/strict";
import { tally, majorityOf, seatGroup, seatParty, normalizeCode, normalizeName, canonicalState, regionOfState, candidateShare, auditMessages, parseSort, SORT_KEYS } from "../js/lib.js";
import { partyColour, inkOn, NEUTRAL, WIKIPEDIA } from "../js/palette.js";
import { buildTrend } from "../js/trend.js";

const row = (group, party, extra = {}) => ({ group, winner: group + " - " + party, winnerParty: party, ...extra });

test("majority is more than half the seats", () => {
  assert.equal(majorityOf(222), 112);
  assert.equal(majorityOf(82), 42);
  assert.equal(majorityOf(51), 26);
});

test("tally counts by group or party, biggest first, and keeps unrecorded seats separate", () => {
  const rows = [row("PH", "PKR"), row("PH", "DAP"), row("BN", "UMNO"), { group: "", winner: "", winnerParty: "" }];
  const byGroup = tally(rows, "group");
  assert.deepEqual(byGroup.entries.map((e) => [e.key, e.count]), [["PH", 2], ["BN", 1]]);
  assert.equal(byGroup.unrecorded, 1);
  assert.equal(byGroup.majority, 3);
  assert.deepEqual(tally(rows, "party").entries.map((e) => e.key).sort(), ["DAP", "PKR", "UMNO"]);
});

test("independent labels are merged whatever the case", () => {
  assert.equal(seatGroup({ group: "INDEPENDENT" }), "Independent");
  assert.equal(seatGroup({ group: "Independent" }), "Independent");
  assert.equal(seatParty({ winnerParty: "BEBAS" }), "Independent");
  assert.equal(seatGroup({ winner: "PN - PAS" }), "PN");
});

test("seat codes and names normalise the same way the build does", () => {
  assert.equal(normalizeCode("N. 1"), "N.01");
  assert.equal(normalizeCode("P.001"), "P.001");
  assert.equal(normalizeCode("P. 12"), "P.012");
  assert.equal(normalizeName("Kangkong-Bukit  Raya"), "KANGKONG BUKIT RAYA");
  assert.equal(canonicalState("Penang (Settlement of)"), "PULAU PINANG");
});

test("regions follow the boundary layer families", () => {
  assert.equal(regionOfState("SABAH"), "sabah");
  assert.equal(regionOfState("W.P. LABUAN"), "sabah");
  assert.equal(regionOfState("Sarawak"), "sarawak");
  assert.equal(regionOfState("Selangor"), "peninsular");
});

test("vote share uses valid votes and refuses nonsense", () => {
  assert.equal(candidateShare({ votes: 25 }, { validVotes: 100 }), 25);
  assert.equal(candidateShare({ votes: null }, { validVotes: 100 }), null);
  assert.equal(candidateShare({ votes: 5 }, { validVotes: 0 }), null);
});

test("audit flags become readable sentences", () => {
  const msgs = auditMessages({ auditFlags: [{ type: "negative_majority", sourceMajority: -4 }, { type: "something_new" }] });
  assert.equal(msgs.length, 2);
  assert.match(msgs[0], /negative/);
});

test("colours: known labels fixed, unknown labels stable, text contrast sensible", () => {
  assert.equal(partyColour("PH"), partyColour("ph"));
  assert.equal(partyColour("SOME NEW PARTY"), partyColour("SOME NEW PARTY"));
  assert.equal(partyColour("Not recorded"), NEUTRAL);
  assert.equal(inkOn("#ffffff"), "#14202b");
  assert.equal(inkOn("#2f4b9a"), "#ffffff");
});

test("trend pools only groups that never reached 8% of seats", () => {
  const e = (year, counts) => ({ year, label: String(year), seats: 100, counts });
  const { groups, columns } = buildTrend([e(2000, { BN: 80, PR: 15, TINY: 5 }), e(2005, { BN: 70, PR: 27, TINY: 3 })]);
  assert.deepEqual(groups, ["BN", "PR", "Other"]);
  assert.equal(columns[0].parts.Other, 5);
});

test("palette uses Wikipedia colours for the main coalitions", () => {
  assert.equal(partyColour("BN"), "#000080");
  assert.equal(partyColour("PH"), "#D7282F");
  assert.equal(partyColour("pn"), "#031E61");
  assert.equal(partyColour("GPS"), "#FF6060");
  assert.equal(partyColour("Independent"), "#DCDCDC");
  for (const v of Object.values(WIKIPEDIA)) assert.match(v, /^#[0-9A-F]{6}$/);
});

import { relativeLuminance, contrastRatio, KNOWN_COLOURS } from "../js/palette.js";
import { safeUrl, bareSeatName, codeText, migrateSeatId } from "../js/lib.js";

test("inkOn picks a text colour with at least 4.5:1 contrast on every known colour", () => {
  for (const [name, colour] of Object.entries(KNOWN_COLOURS)) {
    const ratio = contrastRatio(inkOn(colour), colour);
    assert.ok(ratio >= 4.5, `${name} ${colour} -> ${inkOn(colour)} only ${ratio.toFixed(2)}:1`);
  }
});

test("inkOn is accessible on the hash-derived fallback colours for every hue", () => {
  for (let h = 0; h < 360; h++) {
    const colour = `hsl(${h} 38% 46%)`;
    assert.ok(contrastRatio(inkOn(colour), colour) >= 4.5, colour);
  }
});

test("contrast maths matches WCAG reference values", () => {
  assert.equal(Math.round(relativeLuminance("#ffffff") * 1000) / 1000, 1);
  assert.equal(relativeLuminance("#000000"), 0);
  assert.equal(Math.round(contrastRatio("#000000", "#ffffff")), 21);
  assert.equal(contrastRatio("nonsense", "#fff"), null);
  assert.equal(inkOn("not a colour"), "#ffffff");
});

test("every defined party colour is a valid hex and unknown parties get the documented fallback", () => {
  for (const colour of Object.values(KNOWN_COLOURS)) assert.match(colour, /^#[0-9a-f]{6}$/i);
  assert.match(partyColour("Some Brand New Party"), /^hsl\(\d+ 38% 46%\)$/);
  assert.equal(partyColour("Some Brand New Party"), partyColour("some brand new party"));
  assert.equal(partyColour("Not recorded"), NEUTRAL);
});

test("safeUrl only lets http(s) through", () => {
  assert.equal(safeUrl("https://example.org/a?b=1"), "https://example.org/a?b=1");
  assert.equal(safeUrl("http://example.org"), "http://example.org/");
  assert.equal(safeUrl("javascript:alert(1)"), "");
  assert.equal(safeUrl("JaVaScRiPt:alert(1)"), "");
  assert.equal(safeUrl("data:text/html;base64,AAAA"), "");
  assert.equal(safeUrl("//example.org"), "");
  assert.equal(safeUrl("not a url"), "");
  assert.equal(safeUrl(null), "");
  assert.equal(safeUrl(undefined), "");
});

test("bareSeatName strips single-letter and legacy NO. prefixes like the Python build does", () => {
  assert.equal(bareSeatName("N.12 TASIK BIRU"), "TASIK BIRU");
  assert.equal(bareSeatName("P. 7 LANGKAWI"), "LANGKAWI");
  assert.equal(bareSeatName("NO. 12 WELLESLEY NORTH"), "WELLESLEY NORTH");
  assert.equal(bareSeatName("No 3 KANGAR"), "KANGAR");
  assert.equal(bareSeatName("KOTA SENTOSA"), "KOTA SENTOSA");
});

test("regionOfState puts the Federal Territories in the right boundary family", () => {
  assert.equal(regionOfState("W.P. KUALA LUMPUR"), "peninsular");
  assert.equal(regionOfState("KUALA LUMPUR"), "peninsular");
  assert.equal(regionOfState("W.P. PUTRAJAYA"), "peninsular");
  assert.equal(regionOfState("PUTRAJAYA"), "peninsular");
  assert.equal(regionOfState("W.P. LABUAN"), "sabah");
  assert.equal(regionOfState("LABUAN"), "sabah");
  assert.equal(regionOfState("Sarawak"), "sarawak");
  assert.equal(regionOfState("Singapore"), "singapore");
});

test("seats without a source code read as 'no code' and legacy Seat N ids migrate", () => {
  assert.equal(codeText({ code: null, id: "row-3" }), "no code");
  assert.equal(codeText({ code: "N.01" }), "N.01");
  assert.equal(migrateSeatId("Seat 3"), "row-3");
  assert.equal(migrateSeatId("N.01"), "N.01");
  assert.equal(migrateSeatId(null), null);
});

test("buildTrend does not mutate the elections it is given", () => {
  const input = [
    { year: 2016, label: "2016", seats: 10, counts: { BN: 7, "INDEPENDENT - KEY": 1, Independent: 2 } },
    { year: 2021, label: "2021", seats: 10, counts: { GPS: 9, PH: 1 } },
  ];
  const snapshot = JSON.parse(JSON.stringify(input));
  const out = buildTrend(input);
  assert.deepEqual(input, snapshot);
  assert.equal(out.columns[0].parts.Independent, 3);   // merged in the copy only
  assert.notEqual(out.columns, input);
});

test("parseSort accepts only the supported modes, including hostile prototype names", () => {
  for (const key of SORT_KEYS) assert.equal(parseSort(key), key);
  for (const bad of ["__proto__", "constructor", "toString", "hasOwnProperty", "", null, undefined, "NAME", "name "]) {
    assert.equal(parseSort(bad), "code", String(bad));
  }
});
