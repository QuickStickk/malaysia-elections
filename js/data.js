// Data loading, boundary selection, seat-to-polygon joins and election comparison.
import { featureCollection } from "./topojson.js";
import {
  canonicalState, regionOfState, normalizeCode, normalizeName, bareSeatName, seatGroup, seatParty, tally,
} from "./lib.js";

const cache = new Map();

export function fetchJSON(url) {
  if (!cache.has(url)) {
    const promise = fetch(url).then((response) => {
      if (!response.ok) throw new Error(`${url} (${response.status})`);
      return response.json();
    });
    promise.catch(() => cache.delete(url));
    cache.set(url, promise);
  }
  return cache.get(url);
}

export const loadIndex = () => fetchJSON("data/build/index.json");
export const loadElection = (file) => fetchJSON("data/build/" + file);
export const loadTrends = () => fetchJSON("data/build/federal/trends.json");
export const loadStateTrends = (slug) => fetchJSON(`data/build/states/${slug}/trends.json`);
export const loadUnelected = (year) => fetchJSON(`data/federal/unelected-${year}.json`);
export const loadSuccessors = () => fetchJSON("data/successors.json").catch(() => ({ successors: [] }));

/** Successor entries that apply when comparing an older election with a newer one. */
export function applicableSuccessors(list, { level, stateName, olderYear, newerYear }) {
  return (list || []).filter((s) => {
    const scope = s.scope || { level: "any" };
    if (scope.level !== "any" && scope.level !== level) return false;
    // At state level the selected state decides. At federal level a state-scoped entry applies
    // to the seats of that state only; applySuccessors() checks each row.
    if (scope.state && level === "state" && canonicalState(scope.state) !== canonicalState(stateName)) return false;
    // The old label was used up to `lastOld` (default: the year before `since`) and the new one after it.
    const lastOld = s.lastOld != null ? s.lastOld : s.since - 1;
    return olderYear <= lastOld && newerYear > lastOld;
  });
}

/** A state-scoped successor only relabels seats known to be in that state; a row with no state is left alone. */
function inScope(row, successor) {
  const state = successor.scope && successor.scope.state;
  return !state || (Boolean(row.state) && canonicalState(row.state) === canonicalState(state));
}

/** Copy of the older election's rows with successor labels applied (group view only). */
export function applySuccessors(rows, successors) {
  if (!successors.length) return rows;
  return rows.map((row) => {
    const hit = successors.find((s) => seatGroup(row) === s.from && inScope(row, s));
    return hit ? { ...row, group: hit.to, _was: hit.from } : row;
  });
}

/** Boundary catalogue + asset manifest. The asset manifest only exists after
 *  scripts/build_boundaries.py has run (the deploy workflow does this). */
export async function loadBoundaryMeta() {
  const catalogue = await fetchJSON("data/boundaries/catalogue.json");
  let assets = null;
  try { assets = await fetchJSON("data/boundaries/assets-manifest.json"); } catch { assets = null; }
  return { catalogue, assets };
}

// ------------------------------------------------------------- boundaries

/** The newest digitised boundary vintage in force at or before the election.
 *  Earlier elections only get the oldest layer as a neutral reference (proxy). */
export function pickVintage(years, electionYear) {
  const sorted = [...years].sort((a, b) => a - b);
  if (!sorted.length) return null;
  const eligible = sorted.filter((y) => y <= electionYear);
  return eligible.length ? { year: eligible[eligible.length - 1], proxy: false } : { year: sorted[0], proxy: true };
}

export function boundaryPlan({ level, rows, stateName, year }, meta) {
  if (!meta || !meta.catalogue) return [];
  const kind = level === "federal" ? "parliament" : "dun";
  const type = level === "federal" ? "parlimen" : "dun";
  const regions = level === "federal"
    ? [...new Set(rows.map((r) => regionOfState(r.state)))]
    : [regionOfState(stateName)];
  // Shapes drawn for context in certain years although no result row belongs to them.
  if (level === "federal") {
    for (const [region, entry] of Object.entries(meta.catalogue.kinds[kind] || {})) {
      if ((entry.contextYears || []).includes(Number(year)) && !regions.includes(region)) regions.push(region);
    }
  }
  const plan = [];
  for (const region of regions.sort()) {
    const entry = meta.catalogue.kinds[kind] && meta.catalogue.kinds[kind][region];
    if (!entry) continue;
    // Catalogue exceptions for elections the general rules get wrong (see map-boundaries.md).
    const inForce = entry.vintageFor?.[year];
    const vintage = inForce ? { year: inForce, proxy: false } : pickVintage(entry.years, year);
    if (!vintage) continue;
    const key = `${region}_${vintage.year}_${type}.topojson`;
    const asset = meta.assets && meta.assets.assets && meta.assets.assets[key];
    plan.push({
      region, kind, label: entry.label, vintage: vintage.year, proxy: vintage.proxy,
      url: asset && asset.file ? "data/boundaries/assets/" + asset.file : null,
      ...(entry.joinByName?.[year] && { joinByName: true }),
      ...(entry.swapCodes?.[year] && { swapCodes: entry.swapCodes[year] }),
    });
  }
  return plan;
}

const decoded = new Map();

export async function loadLayers(plan) {
  const layers = [];
  const failures = [];
  for (const item of plan) {
    if (!item.url) { failures.push(`${item.label} ${item.vintage}: boundary file not built`); continue; }
    try {
      if (!decoded.has(item.url)) decoded.set(item.url, featureCollection(await fetchJSON(item.url)).features);
      layers.push({ ...item, features: decoded.get(item.url) });
    } catch (error) {
      failures.push(`${item.label} ${item.vintage}: ${error.message}`);
    }
  }
  return { layers, failures };
}

// ----------------------------------------------------------------- joins

const props = (f) => f.properties || {};
function featureCode(f, level) {
  const p = props(f);
  return normalizeCode(level === "federal"
    ? p.code_parlimen || p.parliamentary_code || p.parlimen_code
    : p.code_dun || p.dun_code);
}
function featureName(f, level) {
  const p = props(f);
  const raw = level === "federal" ? p.parlimen || p.parliamentary_name || p.name : p.dun || p.dun_name || p.name;
  return raw || featureCode(f, level);
}

function nameFallbackAllowed(level, year, stateName) {
  if (level === "federal") return Number(year) === 1955;
  if ([1959, 1964, 1969].includes(Number(year))) return true;
  return canonicalState(stateName) === "SABAH" && [1967, 1971].includes(Number(year));
}

function uniqueIndex(items, keyOf) {
  const seen = new Map();
  for (const item of items) {
    const key = keyOf(item);
    if (!key) continue;
    seen.set(key, seen.has(key) ? null : item);
  }
  return seen;
}

/**
 * Pair every boundary polygon with at most one result row.
 * Rules (see methodology/map-boundaries.md): direct code match; a strict,
 * unique exact-name fallback only for the documented legacy years; name only
 * where a layer numbers its seats differently from the results; proxy
 * (older-than-election) layers are never coloured; unmatched polygons stay neutral.
 * Federal rows are only matched to polygons of the same region, because
 * Sabah/Sarawak vintages reuse P.xxx numbers.
 */
export function joinSeats({ level, year, stateName, rows, layers }) {
  const shapes = [];
  const fallback = nameFallbackAllowed(level, year, stateName);
  for (const layer of layers) {
    let features = layer.features;
    if (level === "state") {
      const target = canonicalState(stateName);
      features = features.filter((f) => canonicalState(props(f).state) === target);
    }
    const regionRows = level === "federal" ? rows.filter((r) => regionOfState(r.state) === layer.region) : rows;
    const byCode = uniqueIndex(regionRows, (r) => normalizeCode(r.code));
    const rowNames = uniqueIndex(regionRows, (r) => normalizeName(bareSeatName(r.name)));
    const featureNames = uniqueIndex(features, (f) => normalizeName(bareSeatName(featureName(f, level))));
    // The Peninsular parliamentary files from 1984 on also carry Labuan, which lies off Sabah.
    // Its shape joins Labuan's own row only, and is laid out with Borneo.
    const swapped = new Map();
    for (const [a, b] of layer.swapCodes?.[canonicalState(stateName)] || []) {
      swapped.set(normalizeCode(a), normalizeCode(b)).set(normalizeCode(b), normalizeCode(a));
    }
    const labuanByCode = uniqueIndex(level === "federal" ? rows.filter((r) => canonicalState(r.state) === "LABUAN") : [],
      (r) => normalizeCode(r.code));
    for (const feature of features) {
      const code = featureCode(feature, level);
      const name = featureName(feature, level);
      const labuan = level === "federal" && layer.region === "peninsular" && canonicalState(props(feature).state) === "LABUAN";
      let row = null, method = null;
      if (!layer.proxy) {
        const direct = code && !layer.joinByName ? (labuan ? labuanByCode : byCode).get(swapped.get(code) || code) : null;
        if (direct) { row = direct; method = "code"; }
        else if (fallback || layer.joinByName) {
          const key = normalizeName(bareSeatName(name));
          const candidate = key ? rowNames.get(key) : null;
          if (candidate && featureNames.get(key) === feature) { row = candidate; method = "name"; }
        }
      }
      shapes.push({ feature, region: labuan ? "sabah" : layer.region, code, name, state: props(feature).state || "", row, method, proxy: layer.proxy, vintage: layer.vintage });
    }
  }
  const matched = shapes.filter((s) => s.row).length;
  return {
    shapes,
    matched,
    byName: shapes.filter((s) => s.method === "name").length,
    proxy: shapes.some((s) => s.proxy),
  };
}

// ------------------------------------------------------------- comparison

function seatKey(row, level) {
  const name = normalizeName(bareSeatName(row.name));
  return name ? (level === "federal" ? canonicalState(row.state) + "|" + name : name) : "";
}

const DIRECT = "Direct (no party)";

/** A seat "changed hands" when a different party won it. Coalition labels are
 *  ignored (so BN→GPS or PR→PH renames do not count), except when one side
 *  stood "direct" under a coalition logo, where only the coalition is known. */
function changedHands(now, before) {
  const a = seatParty(now), b = seatParty(before);
  if (a === "Not recorded" || b === "Not recorded" || a === b) return false;
  if (a === DIRECT || b === DIRECT) return seatGroup(now) !== seatGroup(before);
  return true;
}

/** Seat-count change per group/party, plus seats won by a different party where
 *  the same seat name appears exactly once in both elections. Boundaries may
 *  differ between elections, so "same name" is a pointer, not a proof. */
export function compareElections(level, nowRows, beforeRows, mode = "group") {
  const now = tally(nowRows, mode), before = tally(beforeRows, mode);
  const keys = new Set([...now.entries.map((e) => e.key), ...before.entries.map((e) => e.key)]);
  const delta = new Map();
  for (const key of keys) {
    const a = now.entries.find((e) => e.key === key), b = before.entries.find((e) => e.key === key);
    delta.set(key, { now: a ? a.count : 0, before: b ? b.count : 0, diff: (a ? a.count : 0) - (b ? b.count : 0) });
  }
  const prevIndex = uniqueIndex(beforeRows, (r) => seatKey(r, level));
  const nowIndex = uniqueIndex(nowRows, (r) => seatKey(r, level));
  const changed = [];
  const pairs = new Map();
  let comparable = 0;
  for (const [key, row] of nowIndex) {
    const prev = prevIndex.get(key);
    if (!row || !prev) continue;
    comparable += 1;
    pairs.set(row, prev);
    if (changedHands(row, prev)) changed.push({ row, prev, from: seatParty(prev), to: seatParty(row), fromGroup: seatGroup(prev), toGroup: seatGroup(row) });
  }
  return { delta, changed, pairs, comparable, nowSeats: nowRows.length, beforeSeats: beforeRows.length };
}

/**
 * Compare the selected election with another one, in either direction.
 *
 * Everything chronological is resolved from the older to the newer election:
 * successor labels are applied to the older rows, and each changed seat reports
 * `from` (older winner) and `to` (newer winner). Everything the interface hangs
 * on the selected election is expressed in the selected election's own terms:
 * `delta` is selected-minus-other and lines up with the selected election's
 * bars, and `changed[].row` / `pairs` keys are the selected election's seats
 * (`prev` is the matching seat in the other election).
 */
export function compareSelected(level, selectedRows, otherRows, mode, { selectedYear, otherYear, successors = [], useSuccessors = true }) {
  const selectedIsNewer = selectedYear > otherYear;
  const olderRows = selectedIsNewer ? otherRows : selectedRows;
  const newerRows = selectedIsNewer ? selectedRows : otherRows;
  const relabel = mode === "group" && useSuccessors && successors.length > 0;
  const olderUsed = relabel ? applySuccessors(olderRows, successors) : olderRows;
  const chrono = compareElections(level, newerRows, olderUsed, mode);

  let delta = chrono.delta;
  if (!selectedIsNewer) {
    // Express the counts in the selected (older) election's labels so they match its bars.
    const reversed = successors.map((s) => ({ ...s, from: s.to, to: s.from }));
    const newerInOlderLabels = relabel ? applySuccessors(newerRows, reversed) : newerRows;
    const swapped = compareElections(level, newerInOlderLabels, olderRows, mode).delta;
    delta = new Map([...swapped].map(([key, d]) => [key, { now: d.before, before: d.now, diff: -d.diff }]));
  }

  const original = new Map(olderUsed.map((row, i) => [row, olderRows[i]]));
  const pairs = new Map();
  for (const [newerRow, olderRow] of chrono.pairs) {
    if (selectedIsNewer) pairs.set(newerRow, olderRow);
    else pairs.set(original.get(olderRow) || olderRow, newerRow);
  }
  const changed = chrono.changed.map((c) => (selectedIsNewer ? c : { ...c, row: original.get(c.prev) || c.prev, prev: c.row }));
  return { delta, changed, pairs, comparable: chrono.comparable, nowSeats: selectedRows.length, beforeSeats: otherRows.length };
}
