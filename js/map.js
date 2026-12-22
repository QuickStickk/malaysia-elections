// SVG seat map with pan/zoom. Two renderers share one interaction layer:
//   • boundaries – real constituency polygons from the joined TopoJSON layers
//   • grid       – one tile per seat, used when no boundaries exist for an election
const NS = "http://www.w3.org/2000/svg";
const K = 200;                 // projected units per degree
const COS = Math.cos((4.2 * Math.PI) / 180);

function el(name, attrs = {}) {
  const node = document.createElementNS(NS, name);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  return node;
}

/** Drop points closer than eps degrees to the previous kept point. */
function thin(ring, eps) {
  if (ring.length <= 4) return ring;
  const out = [ring[0]];
  for (let i = 1; i < ring.length - 1; i++) {
    const last = out[out.length - 1];
    if (Math.abs(ring[i][0] - last[0]) >= eps || Math.abs(ring[i][1] - last[1]) >= eps) out.push(ring[i]);
  }
  out.push(ring[ring.length - 1]);
  return out.length >= 4 ? out : ring;
}

function pathOf(geometry, dx, eps, box, digits = 1) {
  const polygons = geometry.type === "Polygon" ? [geometry.coordinates]
    : geometry.type === "MultiPolygon" ? geometry.coordinates : [];
  let d = "";
  for (const polygon of polygons) {
    for (const ring of polygon) {
      const pts = thin(ring, eps);
      pts.forEach((p, i) => {
        const x = (p[0] + dx) * COS * K, y = -p[1] * K;
        box.minX = Math.min(box.minX, x); box.maxX = Math.max(box.maxX, x);
        box.minY = Math.min(box.minY, y); box.maxY = Math.max(box.maxY, y);
        d += (i ? "L" : "M") + x.toFixed(digits) + " " + y.toFixed(digits);
      });
      d += "Z";
    }
  }
  return d;
}

const HATCH = "nodata-hatch";
const TILE = 34, GAP = 4, HEAD = 26, BLOCK_GAP = 22, COL_GAP = 26, NAME_W = 104;
const PAD = 20;               // px kept clear around the map
const CONTROLS = { w: 60, h: 128 };   // px taken by the zoom buttons in the top right corner

/** Flow blocks of tiles (one per state) into columns so the tiles come out as large as the frame
 *  allows. Order is kept: down the first column, then the next. Sizes are in drawing units;
 *  multiply by `scale` for pixels. */
export function packGrid(sizes, width, height, { labels = false } = {}) {
  const cell = TILE + GAP, head = labels ? HEAD : 0;
  const availW = Math.max(1, width - PAD - CONTROLS.w), availH = Math.max(1, height - 2 * PAD);
  let best = null;
  for (let across = 1; across <= Math.max(...sizes, 1) && across <= 40; across++) {
    const heights = sizes.map((n) => head + Math.ceil(n / across) * cell - GAP);
    const colW = Math.max(across * cell - GAP, labels ? NAME_W : 0);   // room for the longest state name
    for (let cols = 1; cols <= Math.min(6, sizes.length); cols++) {
      const limits = new Set();
      for (let i = 0; i < heights.length; i++) for (let j = i, sum = -BLOCK_GAP; j < heights.length; j++) limits.add(sum += heights[j] + BLOCK_GAP);
      for (const limit of [...limits].sort((a, b) => a - b)) {
        const blocks = [];
        let col = 0, y = 0, tallest = 0;
        for (const h of heights) {
          if (y && y + h > limit) { col += 1; y = 0; }
          blocks.push({ x: col * (colW + COL_GAP), y });
          tallest = Math.max(tallest, y + h);
          y += h + BLOCK_GAP;
        }
        if (col + 1 > cols || tallest > limit) continue;
        const w = (col + 1) * (colW + COL_GAP) - COL_GAP;
        const scale = Math.min(1.8, availW / w, availH / tallest);
        if (!best || scale > best.scale + 1e-6) best = { blocks, across, scale, width: w, height: tallest, tile: TILE };
        break;   // a looser limit only makes this column count taller
      }
    }
  }
  return best;
}

// Singapore sits beside the peninsula, so it moves with it in the compact layout.
const movesWithPeninsula = (shape) => shape.region === "peninsular" || shape.region === "singapore";

const icon = (d) => `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true">${d}</svg>`;

export function createMap(host, { onSelect, tooltip, onRelayout = () => {} }) {
  host.innerHTML = "";
  const svg = el("svg", { class: "map-svg", role: "group", "aria-label": "Seat map", tabindex: "0" });
  const defs = el("defs");
  const hatch = el("pattern", { id: HATCH, width: 6, height: 6, patternUnits: "userSpaceOnUse" });
  hatch.append(el("rect", { width: 6, height: 6, class: "hatch-ground" }), el("line", { x1: 0, y1: 0, x2: 0, y2: 6, class: "hatch-line" }));
  defs.append(hatch);
  const world = el("g");
  svg.append(defs, world);
  const tip = document.createElement("div");
  tip.className = "map-tip";
  tip.hidden = true;
  const controls = document.createElement("div");
  controls.className = "map-controls";
  controls.innerHTML = `
    <button type="button" data-z="in" aria-label="Zoom in">${icon('<path d="M5 12h14M12 5v14"/>')}</button>
    <button type="button" data-z="out" aria-label="Zoom out">${icon('<path d="M5 12h14"/>')}</button>
    <button type="button" data-z="reset" aria-label="Reset view">${icon('<path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7"/>')}</button>`;
  host.append(svg, tip, controls);

  let entries = [];          // {node, row, info}
  let home = { x: 0, y: 0, w: 100, h: 100 };
  let view = { ...home };
  let selected = null;
  let halo = null;           // ink outline drawn behind the selected seat, so its colour stays visible
  let content = null;        // {box, grid} of what is drawn, for refitting when the frame changes size

  const frame = () => ({ W: host.clientWidth || 900, H: host.clientHeight || 560 });
  const atHome = () => Math.abs(view.w - home.w) < home.w * 1e-6 && Math.abs(view.x - home.x) < home.w * 1e-6 && Math.abs(view.y - home.y) < home.w * 1e-6;
  function applyView() {
    svg.setAttribute("viewBox", `${view.x} ${view.y} ${view.w} ${view.h}`);
    hatch.setAttribute("patternTransform", `rotate(45) scale(${view.w / frame().W})`);
    // Unzoomed, a vertical swipe scrolls the page; once zoomed in, one finger moves the map.
    // A grid taller than the screen always lets the page scroll, or there would be no way past it.
    const tall = content?.grid && frame().H > window.innerHeight * 0.8;
    svg.style.touchAction = atHome() || tall ? "pan-y" : "none";
  }
  const clampZoom = (w) => Math.min(home.w, Math.max(home.w / 80, w));

  /** Fit the drawing to the frame. The strip under the zoom buttons is kept clear
   *  whenever the drawing would otherwise reach it. */
  function setHome(box, { maxScale = Infinity } = {}) {
    const { W, H } = frame();
    const w = box.maxX - box.minX || 1, h = box.maxY - box.minY || 1;
    const fit = (right) => {
      const scale = Math.min(maxScale, (W - PAD - right) / w, (H - 2 * PAD) / h);   // px per unit
      const left = PAD + (W - PAD - right - w * scale) / 2, top = (H - h * scale) / 2;
      return { scale, left, top };
    };
    let f = fit(PAD);
    if (f.top < CONTROLS.h && f.left + w * f.scale > W - CONTROLS.w) f = fit(CONTROLS.w);
    home = { x: box.minX - f.left / f.scale, y: box.minY - f.top / f.scale, w: W / f.scale, h: H / f.scale };
    view = { ...home };
    applyView();
  }

  let lastFrame = "";
  new ResizeObserver(() => {
    if (!host.clientWidth || !content) return;
    const { W, H } = frame(), key = `${W}x${H}`;
    if (key === lastFrame) return;
    lastFrame = key;
    if (content.grid) onRelayout();
    else if (atHome()) setHome(content.box);
  }).observe(host);

  function zoomAt(factor, cx = 0.5, cy = 0.5) {
    const w = clampZoom(view.w * factor);
    if (factor > 1 && w >= home.w) { view = { ...home }; applyView(); return; }   // fully out: back to the fitted view
    const f = w / view.w;
    const h = view.h * f;
    view = { x: view.x + (view.w - w) * cx, y: view.y + (view.h - h) * cy, w, h };
    applyView();
  }

  // ----- interaction -------------------------------------------------------
  const pointers = new Map();
  let drag = null, pinch = 0;

  svg.addEventListener("pointerdown", (e) => {
    svg.setPointerCapture(e.pointerId);
    pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pointers.size === 1) drag = { sx: e.clientX, sy: e.clientY, vx: view.x, vy: view.y, moved: false, target: e.target };
    if (pointers.size === 2) {
      const [a, b] = [...pointers.values()];
      pinch = Math.hypot(a.x - b.x, a.y - b.y);
      drag = null;
    }
  });
  svg.addEventListener("pointermove", (e) => {
    if (pointers.has(e.pointerId)) pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    const rect = svg.getBoundingClientRect();
    if (pointers.size === 2 && pinch) {
      const [a, b] = [...pointers.values()];
      const dist = Math.hypot(a.x - b.x, a.y - b.y);
      zoomAt(pinch / dist, ((a.x + b.x) / 2 - rect.left) / rect.width, ((a.y + b.y) / 2 - rect.top) / rect.height);
      pinch = dist;
      return;
    }
    if (drag) {
      const dx = e.clientX - drag.sx, dy = e.clientY - drag.sy;
      if (Math.abs(dx) + Math.abs(dy) > 4) drag.moved = true;
      if (drag.moved) {
        const scale = Math.max(view.w / rect.width, view.h / rect.height);
        view.x = drag.vx - dx * scale; view.y = drag.vy - dy * scale;
        applyView();
        tip.hidden = true;
        return;
      }
    }
    showTip(e);
  });
  const end = (e) => {
    pointers.delete(e.pointerId);
    if (pointers.size < 2) pinch = 0;
    if (drag && !drag.moved && e.type === "pointerup") {
      const entry = entryOf(drag.target);
      if (entry) onSelect(entry);
    }
    if (!pointers.size) drag = null;
  };
  svg.addEventListener("pointerup", end);
  svg.addEventListener("pointercancel", end);
  svg.addEventListener("pointerleave", () => { tip.hidden = true; });
  svg.addEventListener("wheel", (e) => {
    if (e.deltaY > 0 && atHome()) return;     // nothing left to zoom out of: let the page scroll
    e.preventDefault();
    const rect = svg.getBoundingClientRect();
    zoomAt(e.deltaY > 0 ? 1.18 : 1 / 1.18, (e.clientX - rect.left) / rect.width, (e.clientY - rect.top) / rect.height);
  }, { passive: false });
  svg.addEventListener("keydown", (e) => {
    const step = view.w * 0.1;
    const moves = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] };
    if (moves[e.key]) { view.x += moves[e.key][0]; view.y += moves[e.key][1]; applyView(); e.preventDefault(); }
    else if (e.key === "+" || e.key === "=") zoomAt(1 / 1.3);
    else if (e.key === "-") zoomAt(1.3);
    else if (e.key === "0") { view = { ...home }; applyView(); }
  });
  controls.addEventListener("click", (e) => {
    const z = e.target.closest("button")?.dataset.z;
    if (z === "in") zoomAt(1 / 1.4); else if (z === "out") zoomAt(1.4);
    else if (z === "reset") { view = { ...home }; applyView(); }
  });

  function entryOf(node) {
    const target = node && node.closest ? node.closest("[data-i]") : null;
    return target ? entries[Number(target.dataset.i)] : null;
  }
  function showTip(e) {
    const entry = entryOf(e.target);
    if (!entry) { tip.hidden = true; return; }
    tip.innerHTML = tooltip(entry);
    tip.hidden = false;
    const box = host.getBoundingClientRect();
    let x = e.clientX - box.left + 14, y = e.clientY - box.top + 14;
    if (x + tip.offsetWidth > box.width - 6) x = e.clientX - box.left - tip.offsetWidth - 14;
    if (y + tip.offsetHeight > box.height - 6) y = e.clientY - box.top - tip.offsetHeight - 14;
    tip.style.transform = `translate(${Math.max(4, x)}px, ${Math.max(4, y)}px)`;
  }

  // ----- renderers ----------------------------------------------------------
  function reset() {
    world.replaceChildren();
    entries = [];
    selected = null;
    halo = null;
    content = null;
    tip.hidden = true;
  }

  /** shapes: output of joinSeats().shapes. layout: "compact" | "true". */
  function showBoundaries(shapes, { layout = "compact", detail = 0.0015 } = {}) {
    reset();
    host.style.height = "";
    svg.classList.remove("is-grid");
    const peninsular = shapes.filter(movesWithPeninsula);
    const borneo = shapes.filter((s) => !movesWithPeninsula(s));
    // A Singapore-only map spans half a degree: keep the finer points or the city seats collapse.
    if (shapes.every((s) => s.region === "singapore")) detail = 0.0001;
    const digits = detail < 0.001 ? 2 : 1;
    let dx = 0;
    if (layout === "compact" && peninsular.length && borneo.length) {
      const extent = (list) => {
        let lo = Infinity, hi = -Infinity;
        for (const s of list) for (const lon of lonsOf(s.feature.geometry)) { if (lon < lo) lo = lon; if (lon > hi) hi = lon; }
        return { lo, hi };
      };
      dx = Math.max(0, extent(borneo).lo - extent(peninsular).hi - 1.0);
    }
    const box = { minX: Infinity, maxX: -Infinity, minY: Infinity, maxY: -Infinity };
    // unmatched shapes first so seats with results are never covered by neutral ones
    const ordered = [...shapes].sort((a, b) => Number(!!a.row) - Number(!!b.row));
    for (const shape of ordered) {
      const shift = movesWithPeninsula(shape) ? dx : 0;
      const d = pathOf(shape.feature.geometry, shift, detail, box, digits);
      if (!d) continue;
      const node = el("path", { d, class: "seat", "data-i": entries.length });
      world.append(node);
      entries.push({ node, row: shape.row, shape, label: shape.name, code: shape.code });
    }
    content = { box, grid: false };
    host.classList.toggle("wide", (box.maxX - box.minX) > 1.8 * (box.maxY - box.minY));
    setHome(box);
    return { compacted: dx > 0 };
  }

  function lonsOf(geometry) {
    const polygons = geometry.type === "Polygon" ? [geometry.coordinates] : geometry.coordinates || [];
    const out = [];
    for (const polygon of polygons) for (const ring of polygon) for (const p of ring) out.push(p[0]);
    return out;
  }

  /** One square tile per row, grouped by `groupOf(row)`. */
  function showGrid(rows, groupOf) {
    reset();
    svg.classList.add("is-grid");
    const groups = new Map();
    for (const row of rows) {
      const key = groupOf ? groupOf(row) : "";
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(row);
    }
    if (!groups.size) return;
    const sizes = [...groups.values()].map((list) => list.length), labels = !!groupOf;
    host.style.height = "";
    let { W, H } = frame();
    let plan = packGrid(sizes, W, H, { labels });
    // The frame grows until the tiles can be read, and on a phone tapped.
    while (plan.scale < (W < 640 ? 0.84 : 0.8) && H < 2200) {
      H += 40;
      plan = packGrid(sizes, W, H, { labels });
      host.style.height = `${H + host.offsetHeight - host.clientHeight}px`;
    }
    const COLS = plan.across;
    svg.style.setProperty("--grid-text", `${Math.max(14, 12.2 / plan.scale)}px`);   // never under 12px on screen
    [...groups].forEach(([key, list], b) => {
      const { x: x0 } = plan.blocks[b];
      let { y } = plan.blocks[b];
      if (key) {
        const t = el("text", { x: x0, y: y + 16, class: "grid-head" });
        t.textContent = key;
        world.append(t);
        y += HEAD;
      }
      list.forEach((row, n) => {
        const x = x0 + (n % COLS) * (TILE + GAP), yy = y + Math.floor(n / COLS) * (TILE + GAP);
        const g = el("g", { class: "tile", "data-i": entries.length });
        const rect = el("rect", { x, y: yy, width: TILE, height: TILE, rx: 2, class: "seat" });
        const m = /(\d+)\s*$/.exec(String(row.code || ""));
        const num = m ? String(Number(m[1])) : "";
        const text = el("text", { x: x + TILE / 2, y: yy + TILE / 2 + 4, class: "tile-num" });
        text.textContent = num;
        g.append(rect, text);
        world.append(g);
        entries.push({ node: rect, group: g, row, label: row.name, code: row.code });
      });
    });
    const box = { minX: 0, maxX: plan.width, minY: 0, maxY: plan.height };
    content = { box, grid: true };
    lastFrame = `${W}x${H}`;
    setHome(box, { maxScale: plan.scale });
  }

  /** colourOf(entry) -> {fill, dim, ink}. */
  function paint(colourOf) {
    for (const entry of entries) {
      const { fill, dim, ink } = colourOf(entry);
      entry.node.style.fill = fill;
      entry.node.classList.toggle("dim", !!dim);
      if (entry.group) {
        entry.group.classList.toggle("dim", !!dim);
        const text = entry.group.querySelector("text");
        if (text) text.style.fill = ink || "#fff";
      }
    }
  }

  /** cover: px of the map's right side hidden under the seat card. */
  function select(row, { zoom = false, cover = 0 } = {}) {
    if (selected) selected.node.classList.remove("sel");
    halo?.remove();
    halo = null;
    selected = row ? entries.find((e) => e.row === row) || null : null;
    if (!selected) return;
    selected.node.classList.add("sel");
    halo = selected.node.cloneNode(false);
    halo.removeAttribute("data-i");
    halo.removeAttribute("style");
    halo.setAttribute("class", "halo");
    const front = selected.group || selected.node;
    world.append(halo, front);                 // above the neighbours, outline first
    if (zoom) {
      const b = selected.node.getBBox();
      const pad = Math.max(b.width, b.height) * 2.2 + 8;
      const { W, H } = frame();
      const free = Math.max(W * 0.3, W - cover);
      const unit = Math.max((b.width + pad) / free, (b.height + pad) / H, home.w / 80 / W);   // units per px
      view = { x: b.x + b.width / 2 - (free / 2) * unit, y: b.y + b.height / 2 - (H / 2) * unit, w: W * unit, h: H * unit };
      applyView();
    }
  }

  return { showBoundaries, showGrid, paint, select, clear: reset, entries: () => entries, resetView() { view = { ...home }; applyView(); } };
}
