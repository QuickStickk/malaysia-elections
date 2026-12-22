// Colours follow English Wikipedia's shared party-colour table
// (Module:Political party, read 2026-12-14), so the atlas matches the colours
// readers already see on Wikipedia election pages. Named CSS colours in that
// table are written out as hex here.
export const WIKIPEDIA = {
  // coalitions
  BN: "#000080", ALLIANCE: "#000080", PH: "#D7282F", PR: "#FF6600", BA: "#F2003C",
  PN: "#031E61", GPS: "#FF6060", GRS: "#4682B4", GR: "#ADD8E6", GS: "#008800",
  APU: "#FFFF00", BS: "#ADD8E6",
  // parties
  UMNO: "#C00000", DAP: "#ED1C24", PKR: "#00ADEF", PAS: "#009000", PMIP: "#009000",
  GERAKAN: "#FF0000", WARISAN: "#A4E5FC", BERSATU: "#E62020", PPBM: "#E62020", AMANAH: "#FFA009",
  MCA: "#102A7E", MIC: "#00A988", PPP: "#DAA520", S46: "#FFFF00", SF: "#C00000",
  PRM: "#D00000", PSM: "#800000", PEKEMAS: "#C00000", MUDA: "#000000", PBM: "#622CA8",
  PUTRA: "#FFEA00", BERSAMA: "#EEBD00", IMAN: "#CD0000", LDP: "#FF7F00", KITA: "#F2D6C0",
  // Sabah
  PBS: "#ADD8E6", USNO: "#008000", BERJAYA: "#000000", UPKO: "#ABCDFF", STAR: "#78D7F5",
  PBRS: "#FEDF00", SAPP: "#F8F6BC", KDM: "#F6787F", GAGASAN: "#FF0000",
  // Sarawak and Singapore
  SUPP: "#FFFF00", SNAP: "#717190", PBB: "#FDEF8B", PRS: "#186D43", PDP: "#6ABFE6",
  PBDS: "#E0F810", PSB: "#FBFF94", UDP: "#FF0000", SAPO: "#A600A6", PAP: "#2C59AC",
  INDEPENDENT: "#DCDCDC",
};

// Wikipedia has no colour for these (or lists the entry blank). They keep the
// atlas's own hand-picked colours and are the only non-Wikipedia ones.
export const OWN = {
  "SABAH ALLIANCE": "#5AA0B8", "SABAH ALLIANCE - USNO": "#5AA0B8", "SARAWAK ALLIANCE": "#56A3A0",
  PESAKA: "#A07A58", "PESAKA (1)": "#A07A58", NEGARA: "#9C8F5A", PERMAS: "#8F7FA8",
  BERJASA: "#4F8F8F", "DIRECT (NO PARTY)": "#9AA3ad",
};

const KNOWN = { ...OWN, ...WIKIPEDIA };

export const NEUTRAL = "#cfd6de";

export function partyColour(label) {
  const key = String(label || "").trim().toUpperCase();
  if (!key || key === "NOT RECORDED") return NEUTRAL;
  if (KNOWN[key]) return KNOWN[key];
  let h = 0;
  for (let i = 0; i < key.length; i++) h = (h * 31 + key.charCodeAt(i)) % 360;
  return `hsl(${h} 38% 46%)`;
}

export const KNOWN_COLOURS = Object.freeze({ ...KNOWN });

const DARK_INK = "#14202b";
const LIGHT_INK = "#ffffff";

/** WCAG 2.x relative luminance of a colour string (hex or the hsl() fallback). */
export function relativeLuminance(colour) {
  const rgb = parse(colour);
  if (!rgb) return null;
  const [r, g, b] = rgb.map((v) => {
    const c = v / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** WCAG contrast ratio (1 to 21) between two colour strings, or null if either is unparseable. */
export function contrastRatio(a, b) {
  const la = relativeLuminance(a), lb = relativeLuminance(b);
  if (la == null || lb == null) return null;
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
}

/** The text colour with the better WCAG contrast on `colour`. Prefers the site's
 *  dark ink; falls back to pure black if neither ink reaches 4.5:1. */
export function inkOn(colour) {
  const dark = contrastRatio(DARK_INK, colour), light = contrastRatio(LIGHT_INK, colour);
  if (dark == null || light == null) return LIGHT_INK;
  const best = dark >= light ? [DARK_INK, dark] : [LIGHT_INK, light];
  if (best[1] >= 4.5) return best[0];
  return (contrastRatio("#000000", colour) || 0) > best[1] ? "#000000" : best[0];
}

function parse(colour) {
  let m = /^#([0-9a-f]{6})$/i.exec(colour);
  if (m) return [0, 2, 4].map((i) => parseInt(m[1].slice(i, i + 2), 16));
  m = /^hsl\((\d+) (\d+)% (\d+)%\)$/.exec(colour);
  if (m) {
    const h = +m[1] / 360, s = +m[2] / 100, l = +m[3] / 100;
    const q = l < 0.5 ? l * (1 + s) : l + s - l * s, p = 2 * l - q;
    const f = (t) => {
      t = (t + 1) % 1;
      if (t < 1 / 6) return p + (q - p) * 6 * t;
      if (t < 1 / 2) return q;
      if (t < 2 / 3) return p + (q - p) * (2 / 3 - t) * 6;
      return p;
    };
    return [f(h + 1 / 3), f(h), f(h - 1 / 3)].map((v) => Math.round(v * 255));
  }
  return null;
}
