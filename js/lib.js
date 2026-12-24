// Pure helpers: no DOM access, so they can be unit-tested in Node (see test/).

export function esc(value) {
  return String(value == null ? "" : value).replace(/[&<>"']/g, (ch) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]
  ));
}

/** Only http(s) links are ever rendered as links; anything else (javascript:,
 *  data:, malformed text) becomes "" so callers can show plain text instead. */
export function safeUrl(value) {
  try {
    const url = new URL(String(value == null ? "" : value).trim());
    return url.protocol === "https:" || url.protocol === "http:" ? url.href : "";
  } catch {
    return "";
  }
}

/** Sort modes the seat list supports. Anything else in a shared link falls back to seat order. */
export const SORT_KEYS = Object.freeze(["code", "name", "majority-desc", "majority-asc", "turnout-desc"]);
export function parseSort(value) {
  return SORT_KEYS.includes(value) ? value : "code";
}

/** Old links used "Seat N" for rows whose source had no code. Those rows are now "row-N". */
export function migrateSeatId(value) {
  if (value == null) return value;
  const m = /^Seat (\d+)$/.exec(String(value));
  return m ? `row-${m[1]}` : value;
}

/** The source's constituency code, or a plain "no code" marker. Never an internal id. */
export function codeText(row) {
  const code = row && row.code != null ? String(row.code).trim() : "";
  return code || "no code";
}

/** Seat and state names for display. Sources write most of them in capitals; those become
 *  title case, and names the source already writes in mixed case stay as they are.
 *  Display only: joins, search and links keep using the source text. */
export function displayName(value) {
  const text = String(value == null ? "" : value);
  if (/\p{Ll}/u.test(text)) return text;
  return text.replace(/[\p{L}][\p{L}'`’]*/gu, (word) => {
    if (word === "OF" || word === "AND") return word.toLowerCase();
    if (word.length > 1 && !/[AEIOU]/.test(word)) return word;   // initials such as PJ
    return word[0] + word.slice(1).toLowerCase();
  });
}

export function fmt(value, digits = 2) {
  if (value == null || value === "") return "—";
  const number = Number(value);
  return Number.isFinite(number) ? number.toLocaleString("en-MY", { maximumFractionDigits: digits }) : "—";
}

export function pct(value, digits = 1) {
  return value == null || !Number.isFinite(value) ? "—" : value.toFixed(digits) + "%";
}

// ---------------------------------------------------------------- parties

function cleanParty(value) {
  const text = String(value == null ? "" : value).trim();
  return text || "Not recorded";
}

export function groupOfLabel(value) {
  const text = cleanParty(value);
  return text.includes(" - ") ? text.split(" - ")[0].trim() : text;
}

export function canonicalGroup(label) { return canonicalLabel(cleanParty(label)); }

function canonicalLabel(text) {
  if (/^(?:independent|bebas)(?:\s*-.*)?$/i.test(text)) return "Independent";
  if (/^direct$/i.test(text)) return "Direct (no party)";
  return text;
}

/** Coalition / group a seat was won by ("PN - PAS" -> "PN"). */
export function seatGroup(row) {
  const raw = row && (row.group || groupOfLabel(row.winner));
  const text = cleanParty(raw);
  return text === "Not recorded" ? text : canonicalLabel(text);
}

/** Individual party that won a seat. */
export function seatParty(row) {
  return canonicalLabel(cleanParty(row && row.winnerParty));
}

export function tallyKey(row, mode) {
  return mode === "party" ? seatParty(row) : seatGroup(row);
}

export function majorityOf(seats) {
  return Math.floor(seats / 2) + 1;
}

/** Seats won per group/party, biggest first. Rows with no recorded winner are
 *  counted separately, never given a colour. */
export function tally(rows, mode = "group") {
  const map = new Map();
  let unrecorded = 0;
  for (const row of rows) {
    const key = tallyKey(row, mode);
    if (key === "Not recorded") { unrecorded += 1; continue; }
    if (!map.has(key)) map.set(key, { key, count: 0, rows: [] });
    const entry = map.get(key);
    entry.count += 1;
    entry.rows.push(row);
  }
  const entries = [...map.values()].sort((a, b) => b.count - a.count || a.key.localeCompare(b.key));
  return { entries, unrecorded, seats: rows.length, majority: majorityOf(rows.length) };
}

// -------------------------------------------------------------- seat codes

export function normalizeCode(value) {
  const raw = String(value || "").trim().toUpperCase().replace(/\s+/g, "");
  let m = raw.match(/^P\.?0*(\d+)$/);
  if (m) return "P." + String(Number(m[1])).padStart(3, "0");
  m = raw.match(/^N\.?0*(\d+)$/);
  if (m) return "N." + String(Number(m[1])).padStart(2, "0");
  m = raw.match(/^S\.?0*(\d+)$/);
  if (m) return "S" + String(Number(m[1]));
  return raw;
}

export function normalizeName(value) {
  return String(value || "").trim().toUpperCase()
    .replace(/[^\p{L}\p{N}]+/gu, " ").replace(/\s+/g, " ").trim();
}

/** Strips a leading seat number ("N.12 ", "P. 7 ", "NO. 12 ") from a seat name.
 *  Keep in step with bare_seat_name() in scripts/build_boundaries.py. */
export function bareSeatName(value) {
  return String(value || "").replace(/^(?:NO\.?\s*\d+|[A-Z]\.?\s*\d+)\s*/i, "").trim();
}

const STATE_ALIASES = {
  JOHORE: "JOHOR", PENANG: "PULAU PINANG", "PENANG (SETTLEMENT OF)": "PULAU PINANG",
  "PULAU PINANG (SETTLEMENT OF)": "PULAU PINANG", TRENGGANU: "TERENGGANU", "TRENGGANU (STATE OF)": "TERENGGANU",
  "NEGRI SEMBILAN": "NEGERI SEMBILAN", MALACCA: "MELAKA",
  "MALACCA (SETTLEMENT OF MALACCA)": "MELAKA", "MALACCA (SETTLEMENT OF)": "MELAKA",
};

export function canonicalState(value) {
  const s = String(value || "").trim().toUpperCase().replace(/\s+/g, " ");
  if (STATE_ALIASES[s]) return STATE_ALIASES[s];
  // "WILAYAH PERSEKUTUAN KUALA LUMPUR" / "W.P. LABUAN" -> "KUALA LUMPUR" / "LABUAN"
  const territory = /^(?:WILAYAH PERSEKUTUAN|W\.?\s?P\.?)\s+(.+)$/.exec(s);
  return territory ? territory[1].trim() : s;
}

/** Which boundary layer family a state belongs to. */
export function regionOfState(value) {
  const s = canonicalState(value);
  if (s === "SABAH" || /LABUAN/.test(s)) return "sabah";
  if (s === "SARAWAK") return "sarawak";
  if (s === "SINGAPORE") return "singapore";
  return "peninsular";
}

// ------------------------------------------------------------------ votes

export function candidateShare(candidate, row) {
  if (!candidate || candidate.votes == null || !row || row.validVotes == null) return null;
  const votes = Number(candidate.votes), valid = Number(row.validVotes);
  if (!Number.isFinite(votes) || !Number.isFinite(valid) || votes < 0 || valid <= 0) return null;
  return (votes / valid) * 100;
}

// ------------------------------------------------------------ audit flags

export function auditMessages(row) {
  const flags = Array.isArray(row && row.auditFlags) ? row.auditFlags : [];
  return flags.map((flag) => {
    switch (flag.type) {
      case "candidate_votes_do_not_sum_to_valid_votes":
        return `Candidate votes total ${fmt(flag.candidateVotesTotal)}; the source records ${fmt(flag.sourceValidVotes)} valid votes (difference ${fmt(flag.difference)}).`;
      case "recorded_majority_differs_from_candidate_votes":
        return `Candidate votes imply a majority of ${fmt(flag.calculatedMajority)}; the source records ${fmt(flag.sourceMajority)} (difference ${fmt(flag.difference)}).`;
      case "winner_is_not_top_vote_getter":
        return `The source names a winner with ${fmt(flag.winnerVotes)} votes, but another candidate has ${fmt(flag.topVotes)}. The recorded winner or vote counts may be wrong; verify against the gazetted return.`;
      case "contested_candidate_votes_missing":
        return `${fmt(flag.missingCount)} of ${fmt(flag.candidateCount)} candidate vote counts are missing in the source.`;
      case "negative_candidate_votes": return "A candidate has a negative vote count in the source.";
      case "turnout_out_of_range": return `The recorded turnout (${fmt(flag.turnout)}%) is outside 0–100%.`;
      case "valid_votes_exceed_electorate": return `Valid votes (${fmt(flag.validVotes)}) exceed the recorded electorate (${fmt(flag.electorate)}).`;
      case "duplicate_candidate_record": return "The same candidate and party appear more than once in this contest.";
      case "negative_majority": return `The recorded majority (${fmt(flag.sourceMajority)}) is negative.`;
      case "duplicate_constituency_code": return "This source contains a duplicate constituency code.";
      case "missing_constituency_code": return "The source row has no constituency code. The atlas keeps it empty and identifies this seat internally only.";
      case "winner_candidate_unresolved": return flag.reason === "ambiguous"
        ? `The source names the winner only as “${flag.sourceWinner}” and several candidates fit that label, so the winning candidate is left unattributed.`
        : `The source's winner label “${flag.sourceWinner}” matches none of the recorded candidates, so the winning candidate is left unattributed.`;
      case "malformed_numeric_value": return `The source value “${flag.sourceValue}” for ${flag.field} is not a number, so it is shown as missing.`;
      default: return "A source-data audit flag is attached to this constituency.";
    }
  });
}
