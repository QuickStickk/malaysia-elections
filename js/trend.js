// Stacked seat-count columns, one per election.
import { esc, canonicalGroup, majorityOf } from "./lib.js";
import { partyColour } from "./palette.js";

const OTHER = "Other";
const OTHER_COLOUR = "#b3ada0";

/** elections: [{year, label, seats, counts: {group: n}}] oldest first. */
export function buildTrend(elections) {
  const totals = new Map();
  // Work on copies: callers keep their own election objects untouched.
  elections = elections.map((e) => {
    const merged = {};
    for (const [label, n] of Object.entries(e.counts)) {
      const key = canonicalGroup(label);
      merged[key] = (merged[key] || 0) + n;
    }
    for (const [k, n] of Object.entries(merged)) totals.set(k, (totals.get(k) || 0) + n);
    return { ...e, counts: merged };
  });
  // A group earns its own colour if it ever held 8% of the seats; everything
  // smaller is pooled. There is no cap on how many groups qualify: a cap once hid
  // PKR in 2008 and GPS in 2022 inside "Other".
  const share = new Map();
  for (const e of elections) {
    for (const [k, n] of Object.entries(e.counts)) share.set(k, Math.max(share.get(k) || 0, n / (e.seats || 1)));
  }
  const top = [...totals.entries()].filter(([k]) => share.get(k) >= 0.08)
    .sort((a, b) => b[1] - a[1]).map(([k]) => k);
  const groups = [...top];
  const columns = elections.map((e) => {
    let other = 0;
    const parts = {};
    for (const [k, n] of Object.entries(e.counts)) {
      if (top.includes(k)) parts[k] = n; else other += n;
    }
    if (other) parts[OTHER] = other;
    return { year: e.year, label: e.label, seats: e.seats, parts };
  });
  if (columns.some((c) => c.parts[OTHER])) groups.push(OTHER);
  return { groups, columns };
}

export const trendColour = (key) => (key === OTHER ? OTHER_COLOUR : partyColour(key));

/** One organisation, two labels: the earlier name first. They share a colour, so they share a legend entry. */
const RENAMED = [["ALLIANCE", "BN"], ["PMIP", "PAS"]];

export function trendLegend(groups) {
  const out = [];
  for (const g of groups) {
    const pair = RENAMED.find((p) => p.includes(g) && p.every((x) => groups.includes(x)));
    const label = pair ? pair.join(" / ") : g;
    if (!out.some((e) => e.label === label)) out.push({ label, colour: trendColour(g) });
  }
  return out;
}

/** Drawn at its real pixel width, so text keeps its size on every screen. */
export function trendSVG({ groups, columns }, { width = 920, selected = null } = {}) {
  const W = Math.max(640, Math.round(width)), H = 400, L = 40, R = 0, T = 12, B = 36;
  const max = Math.max(1, ...columns.map((c) => c.seats));
  const step = niceStep(max);
  const top = Math.ceil(max / step) * step;
  const plotW = W - L - R, plotH = H - T - B;
  const slot = plotW / columns.length, bw = Math.min(56, slot * 0.68);
  const y = (v) => T + plotH - (v / top) * plotH;
  let out = `<svg viewBox="0 0 ${W} ${H}" role="group" aria-label="Seats won by each coalition at each election">`;
  out += `<g class="axis">`;
  for (let v = 0; v <= top; v += step) out += `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/><text x="${L - 8}" y="${y(v) + 4}" text-anchor="end">${v}</text>`;
  out += `</g>`;
  columns.forEach((c, i) => {
    const x = L + slot * i + (slot - bw) / 2;
    const majority = majorityOf(c.seats);
    const current = Number(c.year) === Number(selected);
    let acc = 0;
    const tip = `${c.label}: ` + groups.filter((g) => c.parts[g]).map((g) => `${g} ${c.parts[g]}`).join(", ") + ` (majority ${majority})`;
    out += `<g class="col" tabindex="0" role="link" data-year="${esc(c.year)}"${current ? ' aria-current="true"' : ""} aria-label="${esc(tip)}"><title>${esc(tip)}</title>`;
    out += `<rect class="hit" x="${L + slot * i}" y="${T}" width="${slot}" height="${H - T}"/>`;
    for (const g of groups) {
      const n = c.parts[g];
      if (!n) continue;
      out += `<rect class="part" x="${x}" width="${bw}" y="${y(acc + n)}" height="${Math.max(1, y(acc) - y(acc + n))}" fill="${trendColour(g)}"/>`;
      acc += n;
    }
    const m = y(majority);
    out += `<line class="tick-back" x1="${x - 6}" x2="${x + bw + 6}" y1="${m}" y2="${m}"/><line class="tick" x1="${x - 6}" x2="${x + bw + 6}" y1="${m}" y2="${m}"/>`;
    out += `<text x="${x + bw / 2}" y="${H - 14}" text-anchor="middle">${esc(c.year)}</text>`;
    if (current) out += `<line class="now" x1="${x + bw / 2 - 18}" x2="${x + bw / 2 + 18}" y1="${H - 4}" y2="${H - 4}"/>`;
    out += `</g>`;
  });
  return out + `</svg>`;
}

function niceStep(max) {
  const raw = max / 5;
  const pow = 10 ** Math.floor(Math.log10(raw));
  const f = raw / pow;
  return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10) * pow;
}

export function trendTableHTML({ groups, columns }) {
  return `<table><thead><tr><th>Election</th>${groups.map((g) => `<th>${esc(g)}</th>`).join("")}<th>Seats</th></tr></thead><tbody>${
    columns.map((c) => `<tr><td>${esc(c.year)}</td>${groups.map((g) => `<td>${c.parts[g] || ""}</td>`).join("")}<td>${c.seats}</td></tr>`).join("")
  }</tbody></table>`;
}
