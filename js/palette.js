// One colour per coalition/party. Hand-picked for distinctness on a white and a
// dark background; unknown labels fall back to a stable hash so the same label
// is the same colour on every page.
const KNOWN = {
  BN: "#2f4b9a", ALLIANCE: "#6f8fd0", PH: "#e0364c", PR: "#ef7d8a", BA: "#e9a3ab",
  PN: "#0e8c8c", GPS: "#7a55c4", GRS: "#1f9e5f", WARISAN: "#f0a202", DAP: "#d4552f",
  PAS: "#2d8a4e", PMIP: "#5cb27a", UMNO: "#3a56a8", PKR: "#cf2f5b", GERAKAN: "#b9772f",
  APU: "#8c6d46", GS: "#8e9aa6", GR: "#bf4f86", S46: "#b08a2e", SNAP: "#2aa6c8",
  PBS: "#e58a1f", USNO: "#35a085", BERJAYA: "#d9572b", PAP: "#b8962a", PBDS: "#2c7d63",
  SUPP: "#a8569a", PPP: "#7d8f3a", SF: "#7e8fb0", BS: "#9a7bb0", BERJASA: "#4f8f8f",
  "SABAH ALLIANCE": "#5aa0b8", "SABAH ALLIANCE - USNO": "#5aa0b8", "SARAWAK ALLIANCE": "#56a3a0",
  PESAKA: "#a07a58", "PESAKA (1)": "#a07a58", NEGARA: "#9c8f5a", UDP: "#7b8b9d", PERMAS: "#8f7fa8",
  PSB: "#c17a4a", PRM: "#c24a4a", UPKO: "#4a8bb5", STAR: "#6a8f4f", MUDA: "#3ba3a3",
  KDM: "#8a6fb5", PBM: "#2b2f5c", PEKEMAS: "#9a8f7a",
  INDEPENDENT: "#7b8794", "DIRECT (NO PARTY)": "#9aa3ad",
};

export const NEUTRAL = "#cfd6de";

export function partyColour(label) {
  const key = String(label || "").trim().toUpperCase();
  if (!key || key === "NOT RECORDED") return NEUTRAL;
  if (KNOWN[key]) return KNOWN[key];
  let h = 0;
  for (let i = 0; i < key.length; i++) h = (h * 31 + key.charCodeAt(i)) % 360;
  return `hsl(${h} 38% 46%)`;
}

/** Black or white text, whichever reads better on the given colour. */
export function inkOn(colour) {
  const probe = parse(colour);
  if (!probe) return "#fff";
  const [r, g, b] = probe.map((v) => {
    const c = v / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  const lum = 0.2126 * r + 0.7152 * g + 0.0722 * b;
  return lum > 0.42 ? "#14202b" : "#ffffff";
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
