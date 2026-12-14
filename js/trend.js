// Stacked seat-count columns, one per election.
import { esc, canonicalGroup } from "./lib.js";
import { partyColour } from "./palette.js";

const OTHER = "Other";
const OTHER_COLOUR = "#aab4bf";

/** elections: [{year, label, seats, counts: {group: n}}] oldest first. */
export function buildTrend(elections, topN = 10) {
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
  // smaller is pooled so recent minor-but-real forces (PH, PSB) are not lost.
  const share = new Map();
  for (const e of elections) {
    for (const [k, n] of Object.entries(e.counts)) share.set(k, Math.max(share.get(k) || 0, n / (e.seats || 1)));
  }
  const top = [...totals.entries()].filter(([k]) => share.get(k) >= 0.08)
    .sort((a, b) => b[1] - a[1]).slice(0, topN).map(([k]) => k);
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

export function trendSVG({ groups, columns }) {
  const W = 920, H = 360, L = 44, R = 10, T = 12, B = 30;
  const max = Math.max(1, ...columns.map((c) => c.seats));
  const step = niceStep(max);
  const top = Math.ceil(max / step) * step;
  const plotW = W - L - R, plotH = H - T - B;
  const slot = plotW / columns.length, bw = Math.min(54, slot * 0.72);
  const y = (v) => T + plotH - (v / top) * plotH;
  let out = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Seats won by each coalition at each election">`;
  out += `<g class="axis">`;
  for (let v = 0; v <= top; v += step) out += `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/><text x="${L - 6}" y="${y(v) + 4}" text-anchor="end">${v}</text>`;
  out += `</g>`;
  columns.forEach((c, i) => {
    const x = L + slot * i + (slot - bw) / 2;
    let acc = 0;
    const tip = `${c.label}: ` + groups.filter((g) => c.parts[g]).map((g) => `${g} ${c.parts[g]}`).join(", ");
    out += `<g class="col" tabindex="0" role="link" data-year="${esc(c.year)}" aria-label="${esc(tip)}"><title>${esc(tip)}</title>`;
    for (const g of groups) {
      const n = c.parts[g];
      if (!n) continue;
      out += `<rect x="${x}" width="${bw}" y="${y(acc + n)}" height="${Math.max(1, y(acc) - y(acc + n))}" fill="${trendColour(g)}" stroke="var(--surface)" stroke-width="1"/>`;
      acc += n;
    }
    out += `<text x="${x + bw / 2}" y="${H - 10}" text-anchor="middle">${esc(c.year)}</text></g>`;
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
