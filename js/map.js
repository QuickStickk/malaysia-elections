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

// Singapore sits beside the peninsula, so it moves with it in the compact layout.
const movesWithPeninsula = (shape) => shape.region === "peninsular" || shape.region === "singapore";

export function createMap(host, { onSelect, tooltip }) {
  host.innerHTML = "";
  const svg = el("svg", { class: "map-svg", role: "group", "aria-label": "Seat map", tabindex: "0" });
  const world = el("g");
  svg.append(world);
  const tip = document.createElement("div");
  tip.className = "map-tip";
  tip.hidden = true;
  const controls = document.createElement("div");
  controls.className = "map-controls";
  controls.innerHTML = `
    <button type="button" data-z="in" aria-label="Zoom in">+</button>
    <button type="button" data-z="out" aria-label="Zoom out">−</button>
    <button type="button" data-z="reset" aria-label="Reset view">⤢</button>`;
  host.append(svg, tip, controls);

  let entries = [];          // {node, row, info}
  let home = { x: 0, y: 0, w: 100, h: 100 };
  let view = { ...home };
  let selected = null;

  const applyView = () => svg.setAttribute("viewBox", `${view.x} ${view.y} ${view.w} ${view.h}`);
  const clampZoom = (w) => Math.min(home.w * 1.05, Math.max(home.w / 80, w));

  function setHome(box, pad = 0.04) {
    const w = box.maxX - box.minX || 1, h = box.maxY - box.minY || 1;
    home = { x: box.minX - w * pad, y: box.minY - h * pad, w: w * (1 + 2 * pad), h: h * (1 + 2 * pad) };
    view = { ...home };
    applyView();
  }

  function zoomAt(factor, cx = 0.5, cy = 0.5) {
    const w = clampZoom(view.w * factor);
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
    tip.hidden = true;
  }

  /** shapes: output of joinSeats().shapes. layout: "compact" | "true". */
  function showBoundaries(shapes, { layout = "compact", detail = 0.0015 } = {}) {
    reset();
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
    const TILE = 34, GAP = 4, COLS = 14, HEAD = 26, BLOCK_GAP = 22;
    const groups = new Map();
    for (const row of rows) {
      const key = groupOf ? groupOf(row) : "";
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(row);
    }
    const box = { minX: 0, maxX: COLS * (TILE + GAP), minY: 0, maxY: 0 };
    let y = 0;
    for (const [key, list] of groups) {
      if (key) {
        const t = el("text", { x: 0, y: y + 16, class: "grid-head" });
        t.textContent = key;
        world.append(t);
        y += HEAD;
      }
      list.forEach((row, n) => {
        const x = (n % COLS) * (TILE + GAP), yy = y + Math.floor(n / COLS) * (TILE + GAP);
        const g = el("g", { class: "tile", "data-i": entries.length });
        const rect = el("rect", { x, y: yy, width: TILE, height: TILE, rx: 6, class: "seat" });
        const m = /(\d+)\s*$/.exec(String(row.code || ""));
        const num = m ? String(Number(m[1])) : "";
        const text = el("text", { x: x + TILE / 2, y: yy + TILE / 2 + 4, class: "tile-num" });
        text.textContent = num;
        g.append(rect, text);
        world.append(g);
        entries.push({ node: rect, group: g, row, label: row.name, code: row.code });
      });
      y += Math.ceil(list.length / COLS) * (TILE + GAP) + BLOCK_GAP;
    }
    box.maxY = Math.max(y - BLOCK_GAP, TILE);
    setHome(box, 0.02);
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

  function select(row, { zoom = false } = {}) {
    if (selected) { selected.node.classList.remove("sel"); }
    selected = row ? entries.find((e) => e.row === row) || null : null;
    if (!selected) return;
    selected.node.classList.add("sel");
    const front = selected.group || selected.node;
    world.append(front);                       // draw the outline above neighbours
    if (zoom) {
      const b = selected.node.getBBox();
      const pad = Math.max(b.width, b.height) * 2.2 + 8;
      const w = Math.max(b.width + pad, home.w / 80), ratio = home.h / home.w;
      const h = w * ratio;
      view = { x: b.x + b.width / 2 - w / 2, y: b.y + b.height / 2 - h / 2, w, h };
      applyView();
    }
  }

  return { showBoundaries, showGrid, paint, select, clear: reset, entries: () => entries, resetView() { view = { ...home }; applyView(); } };
}
