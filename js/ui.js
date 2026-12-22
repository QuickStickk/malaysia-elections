// HTML renderers. Everything that comes from data goes through esc().
import {
  esc, fmt, pct, tallyKey, seatGroup, seatParty, auditMessages, candidateShare, majorityOf, safeUrl, codeText, displayName,
} from "./lib.js";
import { partyColour, inkOn } from "./palette.js";

const chip = (label) => `<span class="chip"><i style="background:${partyColour(label)}"></i>${esc(label)}</span>`;

export function statsHTML(doc, rows) {
  const flagged = rows.filter((r) => Array.isArray(r.auditFlags) && r.auditFlags.length).length;
  const uncontested = rows.filter((r) => r.uncontested).length;
  const items = [
    ["Seats", fmt(rows.length)],
    ["For a majority", fmt(majorityOf(rows.length))],
    ["Won unopposed", fmt(uncontested)],
  ];
  const html = items.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join("");
  return html + (flagged
    ? `<div class="flag"><dt>Seats with source flags</dt><dd>${fmt(flagged)}</dd></div>` : "");
}

export function barsHTML({ result, selected, compare, mode, showAll }) {
  const { entries, seats, majority } = result;
  const limit = showAll ? entries.length : 8;
  const left = (majority / seats) * 100;
  const items = entries.slice(0, limit).map((entry, i) => {
    const colour = partyColour(entry.key);
    const d = compare && compare.delta.get(entry.key);
    const delta = d
      ? `<span class="delta ${d.diff > 0 ? "up" : d.diff < 0 ? "down" : "flat"}" title="${esc(`${d.before} seats in the comparison election`)}">${d.diff > 0 ? "▲ +" : d.diff < 0 ? "▼ −" : "● "}${Math.abs(d.diff)}</span>` : "";
    const marker = i === 0 ? `<span class="majority-label" style="left:${left}%">Majority ${majority}</span>` : "";
    return `<li><button type="button" class="bar" draggable="true" data-key="${esc(entry.key)}" aria-pressed="${selected.has(entry.key)}"
      aria-label="${esc(entry.key)}: ${entry.count} of ${seats} seats">
      <span class="bar-count">${entry.count}</span>
      <span class="bar-body">
        <span class="bar-name"><span>${esc(entry.key)}</span>${delta}</span>
        <span class="track">${marker}<span class="fill" style="width:${(entry.count / seats) * 100}%;background:${colour}"></span><span class="majority-line" style="left:${left}%"></span></span>
      </span></button></li>`;
  });
  // droppedOut: groups in the comparison election that won nothing now
  if (compare) {
    for (const [key, d] of compare.delta) {
      if (d.now === 0 && d.before > 0 && showAll) {
        items.push(`<li><div class="bar" aria-label="${esc(key)}: no seats now"><span class="bar-count">0</span><span class="bar-body"><span class="bar-name"><span>${esc(key)}</span><span class="delta down">▼ −${d.before}</span></span><span class="track"><span class="majority-line" style="left:${left}%"></span></span></span></div></li>`);
      }
    }
  }
  return items.join("");
}

export function coalitionHTML({ result, selected }) {
  if (!selected.size) return "";
  const chosen = result.entries.filter((e) => selected.has(e.key));
  const total = chosen.reduce((n, e) => n + e.count, 0);
  const short = result.majority - total;
  const verdict = short <= 0
    ? `<p class="verdict ok">Reaches a majority with ${total - result.majority} to spare (${result.majority} needed).</p>`
    : `<p class="verdict">${short} short of a majority (${result.majority} of ${result.seats} needed).</p>`;
  const at = (n) => (n / result.seats) * 100;
  return `<div><span class="hint">Coalition</span><br><strong>${total}</strong> seats</div>
    <div class="track" aria-hidden="true">${chosen.map((e) => `<span class="fill" style="width:${at(e.count)}%;background:${partyColour(e.key)}"></span>`).join("")}<span class="majority-line" style="left:${at(result.majority)}%"></span></div>
    <div class="chips">${chosen.map((e) => chip(e.key)).join("")}</div>${verdict}
    <button type="button" class="link" data-action="clear-coalition">Clear selection</button>`;
}

/** `unjoined`: some shapes on the map have no result. */
export function legendHTML(result, selected, { unjoined = true } = {}) {
  const shown = result.entries.filter((e) => !selected.size || selected.has(e.key)).slice(0, 14);
  return shown.map((e) => `<li data-key="${esc(e.key)}"><i style="background:${partyColour(e.key)}"></i>${esc(e.key)} <b>${e.count}</b></li>`).join("")
    + (selected.size ? `<li><i class="unselected"></i>Not selected</li>` : "")
    + (unjoined ? `<li><i class="nodata"></i>No result joined</li>` : "");
}

export function changedHTML(compare, mode, years, successors = [], useSuccessors = true) {
  if (!compare) return "";
  const list = compare.changed;
  const succ = mode === "group" && successors.length
    ? `<label class="check"><input type="checkbox" data-action="successors"${useSuccessors ? " checked" : ""}> Count ${successors.map((x) => `${esc(x.from)} as ${esc(x.to)}`).join(" and ")} (successor)</label>
       <span class="hint">${successors.map((x) => esc(x.reason)).join(" ")}</span>` : "";
  const head = `${succ}<p><strong>${list.length} seats won by a different party</strong> between ${esc(Math.min(...years))} and ${esc(Math.max(...years))}</p>
    <span class="hint">among ${compare.comparable} seats whose name appears once in both elections. Seat boundaries may differ, so this is a guide, not a count.</span>`;
  if (!list.length) return head;
  return head + `<ul>${list.slice(0, 120).map((c, i) => `<li><button type="button" data-changed="${i}">
    <b>${esc(displayName(c.row.name))}</b><span title="${esc(`${c.from} (${c.fromGroup})`)}">${chip(c.from)}</span><span aria-label="to">→</span><span title="${esc(`${c.to} (${c.toGroup})`)}">${chip(c.to)}</span></button></li>`).join("")}</ul>`;
}

export function seatRowsHTML(rows, mode, selectedCode, level) {
  if (!rows.length) return `<li class="empty">No seats match</li>`;
  return rows.map((row) => {
    const key = tallyKey(row, mode);
    const flagged = Array.isArray(row.auditFlags) && row.auditFlags.length;
    const sub = level === "state"
      ? (row.parentName ? `${esc(displayName(row.parentName))} (${esc(row.parentCode)})` : "")
      : esc(displayName(row.state));
    return `<li><button type="button" class="seat-row" data-id="${esc(row.id)}" aria-current="${row.id === selectedCode}">
      <span class="code${row.code ? "" : " missing"}"${row.code ? "" : ' title="The source has no constituency code for this seat"'}>${esc(codeText(row))}</span>
      <span class="name">${esc(displayName(row.name))}${flagged ? `<span class="flag-badge" title="Source data flagged" aria-label="Source data flagged">!</span>` : ""}
        <span class="sub">${sub}</span></span>
      <span class="maj">${chip(key)}<br>${row.majority != null ? fmt(row.majority) : row.uncontested ? "unopposed" : "—"}</span>
    </button></li>`;
  }).join("");
}

export function cardHTML(row, { mode, level, doc, prev, prevYear }) {
  const key = tallyKey(row, mode);
  const colour = partyColour(seatGroup(row));
  const ink = inkOn(colour);
  const cands = Array.isArray(row.candidates) ? [...row.candidates].sort((a, b) => (b.votes ?? -1) - (a.votes ?? -1)) : [];
  const top = Math.max(1, ...cands.map((c) => c.votes || 0));
  const winnerName = String(row.winnerCandidate || "").trim().toUpperCase();
  const messages = auditMessages(row);
  const notes = Array.isArray(row.correctionNotes) ? row.correctionNotes : [];
  const parent = level === "state" && row.parentName ? ` · in parliamentary seat ${esc(displayName(row.parentName))} (${esc(row.parentCode)})` : "";
  return `
    <p class="sub">${esc(codeText(row))} · ${esc(displayName(row.state || doc.state))} · ${esc(doc.year)}${parent}</p>
    <h2 id="cardTitle">${esc(displayName(row.name))}</h2>
    <div class="winner" style="background:${colour};color:${ink}">
      <small>${row.uncontested ? "Won unopposed" : "Winner"}</small>
      <strong>${esc(row.winnerCandidate || "Not recorded")}</strong>
      <small>${esc(seatParty(row))}${seatGroup(row) !== seatParty(row) ? " · " + esc(seatGroup(row)) : ""}</small>
    </div>
    <dl class="facts">
      <div><dt>Majority</dt><dd>${fmt(row.majority)}</dd></div>
      <div><dt>Turnout</dt><dd>${row.turnout != null ? pct(Number(row.turnout)) : "—"}</dd></div>
      <div><dt>Valid votes</dt><dd>${fmt(row.validVotes)}</dd></div>
      <div><dt>Electorate</dt><dd>${fmt(row.electorate)}</dd></div>
    </dl>
    ${cands.length ? `<h3 class="hint">Candidates</h3><ul class="cands">${cands.map((c) => {
      const label = c.coalition || c.party || "—";
      const share = candidateShare(c, row);
      const isWinner = winnerName && String(c.name || "").trim().toUpperCase() === winnerName;
      return `<li class="cand"><div class="row"><span class="who">${esc(c.name)}${isWinner ? '<span class="win">Won</span>' : ""}</span>
        <span>${c.votes != null ? fmt(c.votes, 0) : "—"}</span></div>
        <div class="meta"><i class="swatch" style="background:${partyColour(label)}"></i>${esc(c.party || label)}${c.coalition && c.coalition !== c.party ? " · " + esc(c.coalition) : ""}${share != null ? ` · ${pct(share, 2)}` : ""}</div>
        <div class="track"><div class="fill" style="width:${((c.votes || 0) / top) * 100}%;background:${partyColour(label)}"></div></div></li>`;
    }).join("")}</ul>` : ""}
    ${prev ? `<p class="samename">In ${esc(prevYear)}, a seat with the same name was won by <b>${esc(seatParty(prev))}</b> (${esc(prev._was || seatGroup(prev))})${prev.winnerCandidate ? ` (${esc(prev.winnerCandidate)})` : ""}. Boundaries may have changed, so treat this as a pointer.</p>` : ""}
    ${messages.length ? `<div class="audit" role="note"><strong>Source-data audit</strong><ul>${messages.map((m) => `<li>${esc(m)}</li>`).join("")}</ul>
      <p>Values are shown exactly as the source supplies them; nothing is silently corrected.</p></div>` : ""}
    ${notes.length ? `<div class="correction" role="note"><strong>Documented correction</strong>${notes.map((n) => `<p>${esc(n.description || "")}</p>${
      (n.sources || []).length ? `<ul>${n.sources.map((s) => {
        const href = safeUrl(s.url);
        const label = esc(s.label || s.url || "");
        return `<li>${href ? `<a href="${esc(href)}" target="_blank" rel="noopener noreferrer">${label}</a>` : label}</li>`;
      }).join("")}</ul>` : ""}`).join("")}</div>` : ""}
    <div class="card-actions">
      <button type="button" class="btn primary" data-action="zoom">Show on map</button>
      <button type="button" class="btn" data-action="copy">Copy link</button>
    </div>`;
}

/** MPs who sat in a parliament without being elected at this general election (1964). */
export function unelectedHTML(data) {
  const member = (m) => `<li><b>${esc(m.name)}</b> <span>${esc(m.party || "party not recorded")}${m.from ? ` · from ${esc(m.from)}` : ""}${m.until ? ` · until ${esc(m.until)}` : ""}</span></li>`;
  const total = data.states.reduce((sum, s) => sum + s.seats, 0);
  const members = data.states.reduce((sum, s) => sum + s.members.length, 0);
  return `<summary>${total} seats not elected in ${esc(data.year)}, held by ${members} members over the term</summary>
    <p>${esc(data.note)} Names, parties and dates as listed by <a href="${esc(data.sourceUrl)}" rel="noopener">${esc(data.source)}</a>, including mid-term replacements.</p>
    ${data.states.map((s) => `<h3>${esc(s.name)} · ${esc(s.seats)} seats</h3><ul>${s.members.map(member).join("")}</ul>`).join("")}`;
}

export function tooltipHTML(entry, mode) {
  const row = entry.row;
  if (!row) return `<b>${esc(entry.label)}</b><span>${esc(entry.code || "")}</span><span>No result joined to this shape</span>`;
  return `<b>${esc(displayName(row.name))}</b><span>${esc(codeText(row))} · ${esc(tallyKey(row, mode))}</span>`
    + `<span>${row.winnerCandidate ? esc(row.winnerCandidate) : ""}${row.majority != null ? " · majority " + fmt(row.majority) : ""}</span>`;
}
