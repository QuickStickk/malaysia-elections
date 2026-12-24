// App shell: URL state, pickers, and wiring between data, map and panels.
import { esc, tally, tallyKey, normalizeName, migrateSeatId, parseSort, displayName } from "./lib.js";
import {
  loadIndex, loadElection, loadSuccessors, applicableSuccessors, loadTrends, loadStateTrends, loadUnelected, loadBoundaryMeta, boundaryPlan, loadLayers,
  joinSeats, compareSelected,
} from "./data.js";
import { createMap } from "./map.js";
import { partyColour, inkOn } from "./palette.js";
import {
  statsHTML, barsHTML, coalitionHTML, legendHTML, changedHTML, unelectedHTML, seatRowsHTML, cardHTML, tooltipHTML,
} from "./ui.js";
import { buildTrend, trendLegend, trendSVG, trendTableHTML } from "./trend.js";

const $ = (id) => document.getElementById(id);
/** Seats are identified by their internal id (the source code when it is unique, otherwise "row-N"). */
const rowById = (id) => (id ? S.rows.find((r) => r.id === id) || S.rows.find((r) => r.code === id) : null);
const S = {
  level: "federal", slug: null, year: null, cmp: null,
  mode: "group", view: "map", layout: "compact", tab: "results",
  sel: null, groups: new Set(), q: "", sort: "code", showAll: false,
  index: null, doc: null, rows: [], result: null, compare: null, compareRows: null,
  join: null, mapKind: "grid", boundaryNote: "", meta: null, succ: true, successors: [], successorList: null,
};
let loadToken = 0, mapView = null, lastHash = null, opener = null, searchTimer = 0;

// ------------------------------------------------------------------ URL state

function parseHash() {
  const raw = location.hash.replace(/^#\/?/, "");
  const [path, query = ""] = raw.split("?");
  const parts = path.split("/").filter(Boolean);
  const params = new URLSearchParams(query);
  const level = parts[0] === "state" ? "state" : "federal";
  const out = { level, slug: null, year: null };
  if (level === "state") { out.slug = parts[1] || null; out.year = Number(parts[2]) || null; }
  else out.year = Number(parts[1]) || null;
  out.cmp = Number(params.get("cmp")) || null;
  out.mode = params.get("mode") === "party" ? "party" : "group";
  out.view = params.get("view") === "grid" ? "grid" : "map";
  out.layout = params.get("layout") === "true" ? "true" : "compact";
  out.tab = params.get("tab") === "trend" ? "trend" : "results";
  out.sel = migrateSeatId(params.get("sel"));
  out.groups = new Set((params.get("g") || "").split("~").filter(Boolean));
  out.succ = params.get("succ") !== "0";
  out.q = params.get("q") || "";
  out.sort = parseSort(params.get("sort"));
  return out;
}

function buildHash() {
  const path = S.level === "federal" ? `/federal/${S.year}` : `/state/${S.slug}/${S.year}`;
  const p = new URLSearchParams();
  if (S.cmp) p.set("cmp", S.cmp);
  if (S.mode !== "group") p.set("mode", S.mode);
  if (S.view !== "map") p.set("view", S.view);
  if (S.layout !== "compact") p.set("layout", S.layout);
  if (S.tab !== "results") p.set("tab", S.tab);
  if (S.sel) p.set("sel", S.sel);
  if (S.groups.size) p.set("g", [...S.groups].join("~"));
  if (!S.succ) p.set("succ", "0");
  if (S.q) p.set("q", S.q);
  if (S.sort !== "code") p.set("sort", S.sort);
  const q = p.toString();
  return "#" + path + (q ? "?" + q : "");
}

/** push = a new election/page (adds a history entry); otherwise just refresh the URL. */
function commit(push) {
  const next = buildHash();
  if (next === location.hash) return;
  lastHash = next;
  if (push) location.hash = next; else history.replaceState(null, "", next);
}

// -------------------------------------------------------------------- pickers

const entriesOf = () => {
  if (!S.index) return [];
  if (S.level === "federal") return S.index.federal;
  const st = S.index.states.find((s) => s.slug === S.slug);
  return st ? st.elections : [];
};
const stateOf = () => S.index.states.find((s) => s.slug === S.slug);
const currentEntry = () => entriesOf().find((e) => e.year === S.year);

function fillPickers() {
  document.querySelectorAll("[data-level]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.level === S.level)));
  $("stateField").hidden = S.level !== "state";
  if (S.level === "state") {
    $("stateSelect").innerHTML = S.index.states.map((s) =>
      `<option value="${esc(s.slug)}"${s.slug === S.slug ? " selected" : ""}>${esc(s.slug === "singapore" ? "Singapore (1963)" : s.name)}</option>`).join("");
  }
  const entries = entriesOf();
  $("yearSelect").innerHTML = [...entries].reverse().map((e) =>
    `<option value="${e.year}"${e.year === S.year ? " selected" : ""}>${esc(e.label)}</option>`).join("");
  $("compareSelect").innerHTML = `<option value="">No comparison</option>` + [...entries].reverse().filter((e) => e.year !== S.year).map((e) =>
    `<option value="${e.year}"${e.year === S.cmp ? " selected" : ""}>${esc(e.year)}</option>`).join("");
  document.querySelectorAll("[data-mode]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.mode === S.mode)));
  document.querySelectorAll("[data-tab]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.tab === S.tab)));
  document.querySelectorAll("[data-view]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.view === S.view)));
  $("sortSelect").value = S.sort;
  $("search").value = S.q;
  $("layoutToggle").checked = S.layout === "compact";
}

// ----------------------------------------------------------------------- load

async function route() {
  if (!S.index) S.index = await loadIndex();
  const h = parseHash();
  S.level = h.level;
  if (S.level === "state") {
    if (!S.index.states.some((s) => s.slug === h.slug)) h.slug = S.index.states[0].slug;
    S.slug = h.slug;
  }
  const entries = entriesOf();
  if (!entries.some((e) => e.year === h.year)) h.year = entries[entries.length - 1].year;
  Object.assign(S, { year: h.year, cmp: entries.some((e) => e.year === h.cmp) && h.cmp !== h.year ? h.cmp : null,
    mode: h.mode, view: h.view, layout: h.layout, tab: h.tab, sel: h.sel, groups: h.groups, q: h.q, sort: h.sort, succ: h.succ });
  fillPickers();
  // Compare with what was last asked for, not what last finished: a slow download the reader has
  // since left must be superseded even when they go back to the election still on screen.
  if (requestKey() !== S.requested) await load();
  else if (!S.loading) {
    refresh();
    if (S.tab === "trend") renderTrend(loadToken);
  }
  commit(false);   // rewrite the URL if it named an election that does not exist
}

const requestKey = () => [S.level, S.level === "state" ? S.slug : "", S.year, S.cmp].join("|");

async function load() {
  const token = ++loadToken;
  S.requested = requestKey();
  S.loading = true;
  const entry = currentEntry();
  $("heroTitle").textContent = "Loading…";
  $("bars").innerHTML = `<li class="empty">Loading results…</li>`;
  try {
    const doc = await loadElection(entry.file);
    let before = null;
    const cmpEntry = S.cmp && entriesOf().find((e) => e.year === S.cmp);
    if (cmpEntry) before = (await loadElection(cmpEntry.file)).rows;
    if (token !== loadToken) return;
    if (!S.successorList) S.successorList = (await loadSuccessors()).successors;
    if (token !== loadToken) return;
    S.doc = doc; S.rows = doc.rows; S.compareRows = before;
    S.loading = false;
    S.join = null; S.mapKind = "grid";
    if (mapView) mapView.clear();   // never show the previous election's shapes under new results
    $("map").classList.add("loading");
    refresh();
    if (S.tab === "trend") renderTrend(token);
    prepareMap(token);
  } catch (error) {
    if (token !== loadToken) return;
    S.loading = false;
    S.requested = null;      // so that asking again retries
    $("heroTitle").textContent = "Could not load this election";
    $("bars").innerHTML = `<li class="empty">${esc(error.message)}</li>`;
  }
}

// -------------------------------------------------------------------- render

function heroText() {
  const entry = currentEntry();
  if (S.level === "federal") return { eyebrow: "Federal · Dewan Rakyat", title: entry.label };
  const st = stateOf();
  const where = st.slug === "singapore" ? "Singapore Legislative Assembly" : `${st.name} · Dewan Undangan Negeri`;
  return { eyebrow: `State · ${where}`, title: st.slug === "singapore" ? entry.label : `${st.name} ${entry.year}` };
}

function refresh() {
  const { eyebrow, title } = heroText();
  $("heroEyebrow").textContent = eyebrow;
  $("heroTitle").textContent = title;
  document.title = `${title} · Malaysia Election Atlas`;
  $("heroStats").innerHTML = statsHTML(S.doc, S.rows);
  $("resultsView").hidden = S.tab !== "results";
  $("trendView").hidden = S.tab !== "trend";

  S.result = tally(S.rows, S.mode);
  const keys = new Set(S.result.entries.map((e) => e.key));
  S.groups = new Set([...S.groups].filter((k) => keys.has(k)));
  S.successors = [];
  if (S.compareRows && S.mode === "group") {
    S.successors = applicableSuccessors(S.successorList, {
      level: S.level, stateName: S.level === "state" ? stateOf().name : null,
      olderYear: Math.min(S.year, S.cmp), newerYear: Math.max(S.year, S.cmp) });
  }
  S.compare = S.compareRows
    ? compareSelected(S.level, S.rows, S.compareRows, S.mode, {
      selectedYear: S.year, otherYear: S.cmp, successors: S.successors, useSuccessors: S.succ })
    : null;
  renderBars();
  renderList();
  paintMap();
  openFromState();
}

function renderBars() {
  const data = { result: S.result, selected: S.groups, compare: S.compare, mode: S.mode, showAll: S.showAll };
  $("bars").classList.toggle("enter", S.barsFor !== S.doc);     // bars grow once per election, not on every click
  S.barsFor = S.doc;
  $("bars").innerHTML = barsHTML(data);
  $("moreBars").hidden = S.result.entries.length <= 8;
  $("moreBars").textContent = S.showAll ? "Show fewer" : `Show all ${S.result.entries.length}`;
  const box = $("coalition");
  box.innerHTML = coalitionHTML(data);
  box.hidden = !S.groups.size;
  const unrecorded = S.result.unrecorded;
  $("barsHint").textContent = (S.mode === "party"
    ? "Counting by the individual party of each winner. "
    : "Counting by coalition where the source records one. ")
    + "Select bars to build a coalition, or drag one bar onto another."
    + (S.cmp ? ` Arrows show the change compared with ${S.cmp}.` : "")
    + (unrecorded ? ` ${unrecorded} seat${unrecorded > 1 ? "s have" : " has"} no recorded winner.` : "");
  const ch = $("changed");
  ch.hidden = !S.compare;
  ch.innerHTML = S.compare ? changedHTML(S.compare, S.mode, [S.year, S.cmp], S.successors, S.succ) : "";
  renderLegend();
  renderUnelected();
}

function renderLegend() {
  const unjoined = !!S.join && S.view === "map" && S.join.shapes.some((s) => !s.row);
  $("legend").innerHTML = legendHTML(S.result, S.groups, { unjoined });
}

/** Only 1964 had MPs from states that did not vote. */
async function renderUnelected() {
  const box = $("unelected");
  const wanted = () => S.level === "federal" && Number(S.year) === 1964;
  box.hidden = !wanted() || !box.firstChild;
  if (!wanted() || box.firstChild) return;
  try {
    const data = await loadUnelected(1964);
    box.innerHTML = unelectedHTML(data);
    box.hidden = !wanted();
  } catch (error) {
    console.error(error);
  }
}

function visibleRows() {
  const q = normalizeName(S.q);
  let rows = S.rows.filter((r) => {
    if (S.groups.size && !S.groups.has(tallyKey(r, S.mode))) return false;
    if (!q) return true;
    const hay = normalizeName([r.name, r.code, r.state, r.parentName, r.winnerCandidate, r.winnerParty, r.group,
      ...(r.candidates || []).flatMap((c) => [c.name, c.party, c.coalition])].join(" "));
    return hay.includes(q);
  });
  const num = (v) => (v == null ? -Infinity : Number(v));
  const sorters = {
    code: null,
    name: (a, b) => a.name.localeCompare(b.name),
    "majority-desc": (a, b) => num(b.majority) - num(a.majority),
    "majority-asc": (a, b) => (a.majority == null) - (b.majority == null) || num(a.majority) - num(b.majority),
    "turnout-desc": (a, b) => num(b.turnout) - num(a.turnout),
  };
  const sorter = Object.hasOwn(sorters, S.sort) ? sorters[S.sort] : null;
  return sorter ? [...rows].sort(sorter) : rows;
}

function renderList() {
  const rows = visibleRows();
  $("seatList").innerHTML = seatRowsHTML(rows, S.mode, S.sel, S.level);
  $("listTitle").textContent = rows.length === S.rows.length ? `All seats (${rows.length})` : `Seats (${rows.length} of ${S.rows.length})`;
  const note = $("filterNote");
  const bits = [];
  if (S.groups.size) bits.push(`won by ${[...S.groups].join(" + ")}`);
  if (S.q) bits.push(`matching “${S.q}”`);
  note.hidden = !bits.length;
  note.textContent = bits.length ? `Showing seats ${bits.join(" and ")}.` : "";
}

// ------------------------------------------------------------------------ map

function ensureMap() {
  if (!mapView) {
    mapView = createMap($("map"), {
      onSelect: (entry) => { if (entry.row) openCard(entry.row, { from: null }); },
      tooltip: (entry) => tooltipHTML(entry, S.mode),
      onRelayout: () => { if (S.doc) drawMap(); },
    });
  }
  return mapView;
}

/** Singapore's shapes are estimates, and they are not CC0: say so and credit the source. */
function singaporeNote(plan) {
  if (!plan.some((p) => p.region === "singapore")) return "";
  return S.level === "federal"
    ? " Singapore is an estimated outline for context: it did not vote in April 1964. Its 15 unelected seats are listed under Seats won."
    : " Borders are estimates, traced from FelipeRev's 1963 results map on Wikimedia Commons (CC BY-SA 4.0); city-centre seats are rescaled from its inset.";
}

async function prepareMap(token) {
  $("mapNote").classList.remove("error");
  $("mapNote").textContent = "Loading boundaries…";
  try {
    S.meta = S.meta || await loadBoundaryMeta();
    const stateName = S.level === "state" ? stateOf().name : null;
    const plan = boundaryPlan({ level: S.level, rows: S.rows, stateName, year: S.year }, S.meta);
    if (!plan.length) {
      S.join = null;
      S.boundaryNote = "No boundary layer is published for this election. Showing one tile per seat instead.";
    } else {
      const { layers, failures } = await loadLayers(plan);
      if (token !== loadToken) return;
      const join = layers.length ? joinSeats({ level: S.level, year: S.year, stateName, rows: S.rows, layers }) : null;
      if (!join || !join.matched) {
        S.join = null;
        const proxy = plan.some((p) => p.proxy);
        S.boundaryNote = proxy
          ? `The earliest digitised boundary layer (${plan[0].vintage}) is newer than this election, so results are not projected onto it. Showing one tile per seat instead.`
          : failures.length ? `Boundary files are not available in this build (${failures[0]}). Showing one tile per seat instead.`
          : "No result could be joined to a boundary shape for this election. Showing one tile per seat instead.";
        if (failures.length) $("mapNote").classList.add("error");
      } else {
        S.join = join;
        const rowsJoined = new Set(join.shapes.map((s) => s.row).filter(Boolean)).size;
        const vint = plan.map((p) => `${p.label} ${p.vintage}`).join(" · ");
        S.boundaryNote = `Boundaries: ${vint}. ${rowsJoined} of ${S.rows.length} results joined to a shape`
          + (join.byName ? ` (${join.byName} by exact seat name)` : "")
          + (rowsJoined < S.rows.length ? `; ${S.rows.length - rowsJoined === 1 ? "1 seat is" : `${S.rows.length - rowsJoined} seats are`} only in the list.` : ".")
          + (failures.length ? ` Not loaded: ${failures.join("; ")}.` : "")
          + singaporeNote(plan);
      }
    }
  } catch (error) {
    if (token !== loadToken) return;
    S.join = null;
    S.boundaryNote = `Could not load boundaries (${error.message}). Showing one tile per seat instead.`;
    $("mapNote").classList.add("error");
  }
  if (token !== loadToken) return;
  drawMap();
}

function drawMap() {
  const map = ensureMap();
  const useBoundaries = S.view === "map" && S.join;
  document.querySelectorAll("[data-view]").forEach((b) => {
    b.setAttribute("aria-pressed", String(b.dataset.view === (useBoundaries ? "map" : "grid")));
    if (b.dataset.view === "map") { b.disabled = !S.join; b.title = S.join ? "" : "No boundaries for this election"; }
  });
  let note = S.boundaryNote;
  const multi = S.join && new Set(S.join.shapes.map((s) => s.region)).size > 1;
  $("layoutField").hidden = !(useBoundaries && multi);
  if (useBoundaries) {
    const { compacted } = map.showBoundaries(S.join.shapes, { layout: S.layout });
    if (compacted) note += " Peninsular Malaysia is moved closer to Borneo so both fit; untick “Compact layout” for true positions.";
  } else {
    const byState = S.level === "federal";
    map.showGrid(S.rows, byState ? (r) => displayName(r.state).replace(/^Wilayah Persekutuan /, "W.P. ") : null);
    if (S.join) note = "Seat grid: one tile per seat, numbered by seat code. Switch to Boundaries for the map.";
  }
  $("mapNote").textContent = note;
  $("map").classList.remove("loading");
  $("mapTitle").textContent = useBoundaries ? "Map" : "Seats";
  renderLegend();
  paintMap();
}

/** `only`: a group being pointed at in the bars or legend; its seats show alone for as long as that lasts. */
function paintMap(only = null) {
  if (!mapView) return;
  const shown = (key) => (only ? key === only : !S.groups.size || S.groups.has(key));
  mapView.paint((entry) => {
    const row = entry.row;
    if (!row) return { fill: "url(#nodata-hatch)", dim: false };
    const key = tallyKey(row, S.mode);
    const colour = partyColour(key);
    return shown(key) ? { fill: colour, dim: false, ink: inkOn(colour) } : { fill: "var(--map-ground)", dim: true, ink: "var(--muted)" };
  });
  if (only) return;
  const row = rowById(S.sel);
  if (row) mapView.select(row);
}

// ----------------------------------------------------------------------- card

function openCard(row, { from, zoom } = {}) {
  S.sel = row.id;
  opener = from || document.activeElement;
  const prev = S.compare && S.compare.pairs.get(row);
  $("cardBody").innerHTML = cardHTML(row, { mode: S.mode, level: S.level, doc: S.doc, prev, prevYear: S.cmp });
  $("card").hidden = false;
  $("seatList").querySelectorAll(".seat-row").forEach((b) => b.setAttribute("aria-current", String(b.dataset.id === S.sel)));
  if (mapView) mapView.select(row, { zoom });
  $("cardTitle").tabIndex = -1;
  $("cardTitle").focus({ preventScroll: true });
  commit(false);
}

function openFromState() {
  const row = rowById(S.sel);
  if (row) {
    const prev = S.compare && S.compare.pairs.get(row);
    $("cardBody").innerHTML = cardHTML(row, { mode: S.mode, level: S.level, doc: S.doc, prev, prevYear: S.cmp });
    $("card").hidden = false;
  } else { S.sel = null; $("card").hidden = true; }
}

function closeCard() {
  $("card").hidden = true;
  S.sel = null;
  if (mapView) mapView.select(null);
  $("seatList").querySelectorAll(".seat-row").forEach((b) => b.setAttribute("aria-current", "false"));
  commit(false);
  if (opener && document.contains(opener)) opener.focus();
}

// ---------------------------------------------------------------------- trend

async function renderTrend(token) {
  const host = $("trendChart");
  host.innerHTML = `<p class="empty">Loading…</p>`;
  try {
    let elections;
    let note = "";
    if (S.level === "federal") {
      const t = await loadTrends();
      elections = t.elections.map((e) => ({ year: e.year, label: e.label, seats: e.seatCount, counts: { ...e.seatsByGroup } }));
      note = t.note;
      $("trendTitle").textContent = "Federal seats won over time";
    } else {
      const t = await loadStateTrends(stateOf().slug);
      elections = t.elections.map((e) => ({ year: e.year, label: e.label, seats: e.seatCount, counts: { ...e.seatsByGroup } }));
      note = t.note;
      $("trendTitle").textContent = `${stateOf().name} seats won over time`;
    }
    if (token !== undefined && token !== loadToken) return;
    const trend = buildTrend(elections);
    S.trend = trend;
    drawTrend();
    $("trendLegend").innerHTML = trendLegend(trend.groups).map((g) => `<li><i style="background:${g.colour}"></i>${esc(g.label)}</li>`).join("")
      + `<li><i class="tick-key"></i>Majority</li>`;
    $("trendNote").textContent = note;
    $("trendTable").innerHTML = trendTableHTML(trend);
  } catch (error) {
    host.innerHTML = `<p class="empty">Could not load the history (${esc(error.message)}).</p>`;
  }
}

function drawTrend() {
  const host = $("trendChart");
  S.trendWidth = host.clientWidth;       // 0 while the tab is hidden, so showing it again redraws
  if (!S.trend || !S.trendWidth) return;
  host.innerHTML = trendSVG(S.trend, { width: host.clientWidth, selected: S.year });
  const now = host.querySelector("[aria-current] .hit");      // on a narrow screen, open at the selected election
  if (now) host.scrollLeft = Number(now.getAttribute("x")) + Number(now.getAttribute("width")) / 2 - host.clientWidth / 2;
}

// ---------------------------------------------------------------------- theme

function showTheme() {
  const dark = window.atlasTheme.isDark();
  $("themeToggle").setAttribute("aria-pressed", String(dark));
  $("themeToggle").title = dark ? "Use the light theme" : "Use the dark theme";
}

// --------------------------------------------------------------------- events

function navigate(patch) {
  Object.assign(S, patch);
  commit(true);
  route();
}

function toggleGroup(key, force) {
  const on = force == null ? !S.groups.has(key) : force;
  if (on) S.groups.add(key); else S.groups.delete(key);
  const hadFocus = $("bars").contains(document.activeElement);
  renderBars(); renderList(); paintMap(); commit(false);
  if (hadFocus) [...$("bars").querySelectorAll("button.bar")].find((b) => b.dataset.key === key)?.focus({ preventScroll: true });
}

function wire() {
  document.addEventListener("click", (e) => {
    const level = e.target.closest("[data-level]");
    if (level) {
      const lv = level.dataset.level;
      if (lv === S.level) return;
      S.sel = null; S.groups = new Set(); S.cmp = null;
      if (lv === "state") { S.level = "state"; S.slug = S.slug || S.index.states[0].slug; const en = entriesOf(); S.year = en[en.length - 1].year; }
      else { S.level = "federal"; S.year = S.index.federal[S.index.federal.length - 1].year; }
      commit(true); route();
    }
  });
  $("stateSelect").addEventListener("change", (e) => {
    const st = S.index.states.find((s) => s.slug === e.target.value);
    const years = st.elections.map((x) => x.year);
    const keep = years.includes(S.year) ? S.year : years[years.length - 1];
    S.sel = null; S.groups = new Set(); S.cmp = null;
    navigate({ slug: st.slug, year: keep });
  });
  $("yearSelect").addEventListener("change", (e) => { S.sel = null; S.groups = new Set(); navigate({ year: Number(e.target.value), cmp: S.cmp === Number(e.target.value) ? null : S.cmp }); });
  $("compareSelect").addEventListener("change", (e) => navigate({ cmp: Number(e.target.value) || null }));
  document.querySelectorAll("[data-tab]").forEach((b) => b.addEventListener("click", () => {
    S.tab = b.dataset.tab;
    commit(false); fillPickers();
    $("resultsView").hidden = S.tab !== "results"; $("trendView").hidden = S.tab !== "trend";
    if (S.tab === "trend") renderTrend(loadToken);
  }));
  document.querySelectorAll("[data-mode]").forEach((b) => b.addEventListener("click", () => {
    S.mode = b.dataset.mode; S.groups = new Set(); S.showAll = false;
    commit(false); fillPickers(); refresh();
  }));
  document.querySelectorAll("[data-view]").forEach((b) => b.addEventListener("click", () => {
    if (b.disabled) return;
    S.view = b.dataset.view; commit(false); drawMap();
  }));
  $("layoutToggle").addEventListener("change", (e) => { S.layout = e.target.checked ? "compact" : "true"; commit(false); drawMap(); });
  $("sortSelect").addEventListener("change", (e) => { S.sort = e.target.value; commit(false); renderList(); });
  $("search").addEventListener("input", (e) => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => { S.q = e.target.value.trim(); commit(false); renderList(); }, 120);
  });
  $("moreBars").addEventListener("click", () => { S.showAll = !S.showAll; renderBars(); });

  $("themeToggle").addEventListener("click", () => { window.atlasTheme.toggle(); showTheme(); });
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", showTheme);
  showTheme();
  new ResizeObserver(() => { if (S.trend && $("trendChart").clientWidth !== S.trendWidth) drawTrend(); }).observe($("trendChart"));

  // point at a bar or legend entry to see that group's seats alone (near-identical party colours, such as PN and BN)
  for (const id of ["bars", "legend"]) {
    const box = $(id);
    const preview = (e) => {
      if (e.pointerType === "touch") return;
      paintMap(e.target.closest("[data-key]")?.dataset.key || null);
    };
    box.addEventListener("pointerover", preview);
    box.addEventListener("pointerleave", () => paintMap());
  }

  // bars: click to select, drag one onto another to combine
  const bars = $("bars");
  let dragKey = null;
  bars.addEventListener("click", (e) => {
    const b = e.target.closest("button.bar");
    if (b) toggleGroup(b.dataset.key);
  });
  bars.addEventListener("dragstart", (e) => {
    const b = e.target.closest("button.bar");
    if (!b) return;
    dragKey = b.dataset.key;
    e.dataTransfer.setData("text/plain", dragKey);
    e.dataTransfer.effectAllowed = "link";
  });
  bars.addEventListener("dragover", (e) => {
    const b = e.target.closest("button.bar");
    if (b && dragKey && b.dataset.key !== dragKey) { e.preventDefault(); b.classList.add("drop"); }
  });
  bars.addEventListener("dragleave", (e) => e.target.closest("button.bar")?.classList.remove("drop"));
  bars.addEventListener("drop", (e) => {
    const b = e.target.closest("button.bar");
    if (!b || !dragKey) return;
    e.preventDefault();
    S.groups.add(dragKey); S.groups.add(b.dataset.key);
    dragKey = null;
    renderBars(); renderList(); paintMap(); commit(false);
  });
  bars.addEventListener("dragend", () => { dragKey = null; bars.querySelectorAll(".drop").forEach((n) => n.classList.remove("drop")); });
  $("coalition").addEventListener("click", (e) => {
    if (e.target.closest("[data-action='clear-coalition']")) { S.groups = new Set(); renderBars(); renderList(); paintMap(); commit(false); }
  });

  $("seatList").addEventListener("click", (e) => {
    const b = e.target.closest(".seat-row");
    if (!b) return;
    const row = S.rows.find((r) => r.id === b.dataset.id);
    if (row) openCard(row, { from: b });
  });
  $("changed").addEventListener("click", (e) => {
    const b = e.target.closest("[data-changed]");
    if (b) openCard(S.compare.changed[Number(b.dataset.changed)].row, { from: b });
  });

  $("changed").addEventListener("change", (e) => {
    if (e.target.matches("[data-action='successors']")) { S.succ = e.target.checked; commit(false); refresh(); }
  });
  $("cardClose").addEventListener("click", closeCard);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("card").hidden) closeCard(); });
  $("card").addEventListener("click", async (e) => {
    const action = e.target.closest("[data-action]")?.dataset.action;
    const row = rowById(S.sel);
    if (!action || !row) return;
    if (action === "zoom") {
      if (S.view === "map" && !S.join) S.view = "grid";
      if (window.innerWidth < 1100) closeCardKeepSel();
      mapView?.select(row, { zoom: true, cover: coveredByCard() });   // no map yet while boundaries load
      $("map").scrollIntoView({ block: "nearest", behavior: "smooth" });
    } else if (action === "copy") {
      try { await navigator.clipboard.writeText(location.href); e.target.textContent = "Link copied"; } catch { e.target.textContent = "Copy failed"; }
      setTimeout(() => { e.target.textContent = "Copy link"; }, 1600);
    }
  });
  $("trendChart").addEventListener("click", (e) => {
    const col = e.target.closest(".col");
    if (col) { S.tab = "results"; navigate({ year: Number(col.dataset.year), cmp: null }); }
  });
  $("trendChart").addEventListener("keydown", (e) => {
    if (e.key === "Enter") e.target.closest(".col")?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
  });
  window.addEventListener("hashchange", () => {
    if (location.hash === lastHash) return;
    lastHash = location.hash;   // noted now, not after loading, so going back mid-download is seen as a change
    route();
  });
}

/** How many px of the map's right side sit under the open seat card. */
function coveredByCard() {
  if ($("card").hidden) return 0;
  const map = $("map").getBoundingClientRect(), card = $("card").getBoundingClientRect();
  return Math.max(0, map.right - card.left);
}

function closeCardKeepSel() { $("card").hidden = true; }

(async function start() {
  wire();
  try {
    if (!location.hash) history.replaceState(null, "", "#/federal");
    await route();
    lastHash = location.hash;
    commit(false);
  } catch (error) {
    $("heroTitle").textContent = "The data could not be loaded";
    $("bars").innerHTML = `<li class="empty">${esc(error.message)}. If you opened this file directly, serve the folder over HTTP (for example <code>python3 -m http.server</code>).</li>`;
  }
})();
