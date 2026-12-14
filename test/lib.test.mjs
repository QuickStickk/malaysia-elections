import test from "node:test";
import assert from "node:assert/strict";
import { tally, majorityOf, seatGroup, seatParty, normalizeCode, normalizeName, canonicalState, regionOfState, candidateShare, auditMessages } from "../js/lib.js";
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
