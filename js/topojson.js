// Minimal TopoJSON -> GeoJSON decoder (Polygon / MultiPolygon only is needed
// for election boundaries, but other geometry types pass through).

function fail(message) { throw new Error("Invalid TopoJSON: " + message); }
const same = (a, b) => a && b && a[0] === b[0] && a[1] === b[1];

export function featureCollection(topology) {
  if (!topology || topology.type !== "Topology") fail("expected a Topology object");
  const names = Object.keys(topology.objects || {});
  if (!names.length) fail("objects is empty");
  if (!Array.isArray(topology.arcs)) fail("arcs is missing");
  const t = topology.transform;
  if (t && (!Array.isArray(t.scale) || !Array.isArray(t.translate))) fail("transform is malformed");

  const arcs = topology.arcs.map((raw, i) => {
    if (!Array.isArray(raw)) fail(`arc ${i} is not an array`);
    let x = 0, y = 0;
    return raw.map((p) => {
      if (!Array.isArray(p) || p.length < 2 || !Number.isFinite(+p[0]) || !Number.isFinite(+p[1])) fail("invalid coordinate");
      if (!t) return [+p[0], +p[1]];
      x += +p[0]; y += +p[1];
      return [x * t.scale[0] + t.translate[0], y * t.scale[1] + t.translate[1]];
    });
  });

  function stitch(indices) {
    if (!Array.isArray(indices)) fail("arc sequence is malformed");
    const line = [];
    for (const encoded of indices) {
      if (!Number.isInteger(encoded)) fail("arc index is not an integer");
      const index = encoded < 0 ? ~encoded : encoded;
      if (index >= arcs.length) fail("arc index is out of range");
      const arc = encoded < 0 ? arcs[index].slice().reverse() : arcs[index];
      if (line.length && arc.length && same(line[line.length - 1], arc[0])) {
        for (let k = 1; k < arc.length; k++) line.push(arc[k]);
      } else for (const p of arc) line.push(p);
    }
    return line;
  }

  function point(p) {
    return t ? [p[0] * t.scale[0] + t.translate[0], p[1] * t.scale[1] + t.translate[1]] : p.slice(0, 2);
  }

  function convert(g) {
    switch (g.type) {
      case "Point": return { type: "Point", coordinates: point(g.coordinates) };
      case "MultiPoint": return { type: "MultiPoint", coordinates: g.coordinates.map(point) };
      case "LineString": return { type: "LineString", coordinates: stitch(g.arcs) };
      case "MultiLineString": return { type: "MultiLineString", coordinates: g.arcs.map(stitch) };
      case "Polygon": return { type: "Polygon", coordinates: g.arcs.map(stitch) };
      case "MultiPolygon": return { type: "MultiPolygon", coordinates: g.arcs.map((poly) => poly.map(stitch)) };
      default: return fail("unsupported geometry type " + g.type);
    }
  }

  const features = [];
  (function walk(g, inherited) {
    const properties = g.properties || inherited || {};
    if (g.type === "GeometryCollection") { g.geometries.forEach((c) => walk(c, properties)); return; }
    features.push({ type: "Feature", properties, geometry: convert(g) });
  })(topology.objects[names[0]], {});
  if (!features.length) fail("object contains no features");
  return { type: "FeatureCollection", features };
}
