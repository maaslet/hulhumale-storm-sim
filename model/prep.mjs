// Build map geometry (geo.json) and a 2 m building-height raster (heights.bin) from OpenStreetMap data.
// Local frame: metres east (x) and north (y) of LON0, LAT0 (equirectangular; error < 0.1% over the island).
import fs from 'node:fs';
const LAT0 = 4.22, LON0 = 73.54;
const KX = 111320 * Math.cos(LAT0 * Math.PI / 180), KY = 110574;
const P = g => [(g.lon - LON0) * KX, (g.lat - LAT0) * KY];
const osm = JSON.parse(fs.readFileSync(new URL('./raw/osm_hulhumale.json', import.meta.url))).elements;
const isl = JSON.parse(fs.readFileSync(new URL('./raw/osm_islands.json', import.meta.url))).elements;

// Output / solver region (metres): covers Hulhumalé with a margin.
export const BOX = { x0: -1000, x1: 1450, y0: -2300, y1: 2480 };
const R = 2; // raster cell for heights
const NX = Math.round((BOX.x1 - BOX.x0) / R), NY = Math.round((BOX.y1 - BOX.y0) / R);

const area = p => { let s = 0; for (let i = 0, j = p.length - 1; i < p.length; j = i++) s += p[j][0] * p[i][1] - p[i][0] * p[j][1]; return Math.abs(s) / 2 };
const cen = p => p.reduce((a, q) => [a[0] + q[0] / p.length, a[1] + q[1] / p.length], [0, 0]);

// Storeys -> height. Tagged values first; otherwise a documented heuristic fitted to the 162 tagged buildings.
function height(t, A, c) {
  if (t.height && isFinite(parseFloat(t.height))) return [parseFloat(t.height), 0];
  const lv = parseFloat(t['building:levels']);
  if (isFinite(lv)) return [lv * 3.2 + 1, 0];
  const b = t.building;
  if (['roof', 'carport', 'canopy'].includes(b)) return [0, 1];           // open underneath: not a wind barrier
  if (['container', 'storage_tank', 'hut', 'shed', 'kiosk'].includes(b)) return [3.5, 1];
  if (b === 'industrial' || b === 'warehouse') return [2 * 3.2 + 1, 1];
  if (b === 'construction') return [4 * 3.2 + 1, 1];
  let L;
  if (A < 400) L = 4;                         // Phase 1 house/apartment plots: 4 storeys typical (96 of 162 tagged)
  else if (A < 900) L = 6;
  else if (c[1] > 900 && A >= 900) L = 18;    // Phase 2 tower blocks north of ~4.228° N (tagged 16–25)
  else L = 12;                                 // large central apartment blocks (tagged 12–14)
  return [L * 3.2 + 1, 1];
}

const blds = [];
for (const e of osm) {
  const t = e.tags || {};
  if (!t.building || e.type !== 'way' || !e.geometry) continue;
  const p = e.geometry.map(P);
  if (p.length < 4) continue;
  const A = area(p), c = cen(p);
  if (c[0] < BOX.x0 - 300 || c[0] > BOX.x1 + 300 || c[1] < BOX.y0 - 300 || c[1] > BOX.y1 + 300) continue;
  const [h, est] = height(t, A, c);
  blds.push({ p, h, est, A, name: t.name || t['name:en'] || '', kind: t.building });
}

// Rasterise building heights (scanline fill, cell centres).
const H = new Float32Array(NX * NY);
for (const b of blds) {
  if (b.h <= 0) continue;
  const ys = b.p.map(q => q[1]);
  const j0 = Math.max(0, Math.floor((Math.min(...ys) - BOX.y0) / R)), j1 = Math.min(NY - 1, Math.ceil((Math.max(...ys) - BOX.y0) / R));
  for (let j = j0; j <= j1; j++) {
    const y = BOX.y0 + (j + 0.5) * R, xs = [];
    for (let i = 0, k = b.p.length - 1; i < b.p.length; k = i++) {
      const [ax, ay] = b.p[k], [bx, by] = b.p[i];
      if ((ay > y) !== (by > y)) xs.push(ax + (y - ay) / (by - ay) * (bx - ax));
    }
    xs.sort((a, c) => a - c);
    for (let k = 0; k + 1 < xs.length; k += 2) {
      const i0 = Math.max(0, Math.ceil((xs[k] - BOX.x0) / R - 0.5)), i1 = Math.min(NX - 1, Math.floor((xs[k + 1] - BOX.x0) / R - 0.5));
      for (let i = i0; i <= i1; i++) H[j * NX + i] = Math.max(H[j * NX + i], b.h);
    }
  }
}
fs.writeFileSync(new URL('./heights.bin', import.meta.url), Buffer.from(H.buffer));

// Island outlines: stitch outer ways into rings.
function rings(rel) {
  const segs = rel.members.filter(m => m.role === 'outer' && m.geometry).map(m => m.geometry.map(P));
  const out = [];
  while (segs.length) {
    let r = segs.shift();
    for (let guard = 0; guard < 200; guard++) {
      const end = r[r.length - 1];
      if (Math.hypot(end[0] - r[0][0], end[1] - r[0][1]) < 0.5 && r.length > 3) break;
      const k = segs.findIndex(s => Math.hypot(s[0][0] - end[0], s[0][1] - end[1]) < 0.5 || Math.hypot(s[s.length - 1][0] - end[0], s[s.length - 1][1] - end[1]) < 0.5);
      if (k < 0) break;
      let s = segs.splice(k, 1)[0];
      if (Math.hypot(s[0][0] - end[0], s[0][1] - end[1]) >= 0.5) s = s.reverse();
      r = r.concat(s.slice(1));
    }
    out.push(r);
  }
  return out;
}
const islands = isl.map(r => ({ name: r.tags['name:en'] || r.tags.name, rings: rings(r) }));

// Roads for context.
const RK = { primary: 3, secondary: 3, tertiary: 2, tertiary_link: 2, residential: 1, unclassified: 1, service: 0, pedestrian: 0 };
const roads = [];
for (const e of osm) {
  const t = e.tags || {};
  if (!(t.highway in RK) || !e.geometry) continue;
  roads.push({ k: RK[t.highway], n: t.name || t['name:en'] || '', p: e.geometry.map(P) });
}
const q = v => Math.round(v * 2) / 2;
const geo = {
  origin: { lat: LAT0, lon: LON0, kx: KX, ky: KY }, box: BOX,
  islands: islands.map(i => ({ name: i.name, rings: i.rings.map(r => r.map(p => [q(p[0]), q(p[1])])) })),
  buildings: blds.map(b => ({ h: Math.round(b.h), e: b.est, n: b.name, p: b.p.slice(0, -1).map(p => [q(p[0]), q(p[1])]) })),
  roads: roads.map(r => ({ k: r.k, n: r.n, p: r.p.map(p => [q(p[0]), q(p[1])]) })),
  heightsRaster: { r: R, nx: NX, ny: NY }
};
fs.writeFileSync(new URL('../geo.json', import.meta.url), JSON.stringify(geo));
const tagged = blds.filter(b => !b.est).length;
console.log({ buildings: blds.length, tagged, NX, NY, islands: islands.map(i => [i.name, i.rings.length, i.rings.map(r => r.length)]), roads: roads.length, tallest: Math.max(...blds.map(b => b.h)) });
