// Pack the 16 solver outputs into ../wind.bin + ../wind.json, keeping only cells on or within 30 m of Hulhumalé.
// wind.bin layout: mask bits (nx*ny, row-major from south-west, LSB first), then per direction
// S[n] uint8 (mean speed / open 2 m wind ×100; 255 = inside a building), sd[n] uint8 (×100),
// then per direction vx[m], vy[m] int8 (×60) on the 12 m grid for cells with any kept 6 m child.
import fs from 'node:fs';
const geo = JSON.parse(fs.readFileSync(new URL('../geo.json', import.meta.url)));
const BOX = geo.box, DX = 6, NX = Math.round((BOX.x1 - BOX.x0) / DX), NY = Math.round((BOX.y1 - BOX.y0) / DX), N = NX * NY;
const ring = geo.islands.find(i => i.name === 'Hulhumalé').rings[0];
const inside = (x, y) => { let c = false; for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) { const [ax, ay] = ring[j], [bx, by] = ring[i]; if ((ay > y) !== (by > y) && x < ax + (y - ay) / (by - ay) * (bx - ax)) c = !c } return c };
let mask = new Uint8Array(N);
for (let j = 0; j < NY; j++) for (let i = 0; i < NX; i++) mask[j * NX + i] = inside(BOX.x0 + (i + .5) * DX, BOX.y0 + (j + .5) * DX) ? 1 : 0;
for (let it = 0; it < 5; it++) { const m2 = mask.slice(); for (let j = 1; j < NY - 1; j++) for (let i = 1; i < NX - 1; i++) { const k = j * NX + i; if (!mask[k] && (mask[k - 1] || mask[k + 1] || mask[k - NX] || mask[k + NX])) m2[k] = 1 } mask = m2 }
const idx = []; for (let k = 0; k < N; k++) if (mask[k]) idx.push(k);
const CX = Math.ceil(NX / 2), CY = Math.ceil(NY / 2), cm = new Uint8Array(CX * CY);
for (const k of idx) cm[((k / NX | 0) >> 1) * CX + ((k % NX) >> 1)] = 1;
const cidx = []; for (let k = 0; k < CX * CY; k++) if (cm[k]) cidx.push(k);
const dirs = []; for (let d = 0; d < 360; d += 22.5) dirs.push(d);
const bits = new Uint8Array(Math.ceil(N / 8)); for (const k of idx) bits[k >> 3] |= 1 << (k & 7);
const parts = [Buffer.from(bits)], vparts = [];
for (const d of dirs) {
  const b = fs.readFileSync(new URL(`./out/dir${String(d).padStart(5, '0')}.bin`, import.meta.url));
  const S = b.subarray(0, N), sd = b.subarray(N, 2 * N), vx = new Int8Array(b.buffer, b.byteOffset + 2 * N, N), vy = new Int8Array(b.buffer, b.byteOffset + 3 * N, N);
  parts.push(Buffer.from(idx.map(k => S[k])), Buffer.from(idx.map(k => sd[k])));
  const ax = new Int8Array(cidx.length), ay = new Int8Array(cidx.length);
  cidx.forEach((c, n) => {
    const ci = c % CX, cj = c / CX | 0; let sx = 0, sy = 0, cnt = 0;
    for (const [u, v] of [[0, 0], [1, 0], [0, 1], [1, 1]]) { const i = ci * 2 + u, j = cj * 2 + v; if (i >= NX || j >= NY) continue; const k = j * NX + i; if (S[k] === 255) continue; sx += vx[k]; sy += vy[k]; cnt++ }
    ax[n] = cnt ? Math.round(sx / cnt) : 0; ay[n] = cnt ? Math.round(sy / cnt) : 0;
  });
  vparts.push(Buffer.from(ax.buffer), Buffer.from(ay.buffer));
}
fs.writeFileSync(new URL('../wind.bin', import.meta.url), Buffer.concat([...parts, ...vparts]));
const meta = { dx: DX, nx: NX, ny: NY, x0: BOX.x0, y0: BOX.y0, n: idx.length, cnx: CX, cny: CY, cn: cidx.length, dirs, scaleS: 100, scaleV: 60, refHeight: 2, openSeaRatio2m: 0.85 };
fs.writeFileSync(new URL('../wind.json', import.meta.url), JSON.stringify(meta));
// summary: median and 95th percentile speed-up over land cells for each direction
const summ = dirs.map((d, n) => { const S = parts[1 + 2 * n].filter(v => v !== 255).sort((a, b) => a - b); return [d, S[S.length >> 1] / 100, S[Math.floor(S.length * .95)] / 100] });
console.log(meta, summ, fs.statSync(new URL('../wind.bin', import.meta.url)).size);
