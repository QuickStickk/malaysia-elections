import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { unelectedHTML } from "../js/ui.js";

const data = JSON.parse(readFileSync(new URL("../data/federal/unelected-1964.json", import.meta.url), "utf8"));
const state = (name) => data.states.find((s) => s.name === name);

test("1964 unelected members: allotted seats per state and Singapore's 12/3 split", () => {
  assert.deepEqual(data.states.map((s) => [s.name, s.seats]), [["Singapore", 15], ["Sabah", 16], ["Sarawak", 24]]);
  // Singapore has one mid-term replacement (Barker for Ho See Beng), so 16 names for 15 seats.
  const first = state("Singapore").members.filter((m) => !m.from);
  assert.equal(first.length, 15);
  assert.equal(first.filter((m) => m.party === "PAP").length, 12);
  assert.equal(first.filter((m) => m.party === "Barisan Sosialis").length, 3);
});

test("1964 unelected members: the list says they were not elected, keeps unknown parties unknown and escapes text", () => {
  const html = unelectedHTML(data);
  assert.match(html, /not elected/i);
  assert.match(html, /55 seats not elected in 1964, held by 62 members/);
  assert.match(html, /Lee Kuan Yew/);
  assert.match(html, /party not recorded/);
  assert.match(unelectedHTML({ ...data, states: [{ name: "X", seats: 1, members: [{ name: "<b>", party: null }] }] }), /&lt;b&gt;/);
});
