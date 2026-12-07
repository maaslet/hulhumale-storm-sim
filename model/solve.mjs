// Street-level (≈2 m) wind solver for one wind direction.
// D2Q9 lattice Boltzmann with Smagorinsky LES, buildings as walls, plus two quasi-3D source terms:
//  1. Canopy exchange: momentum mixes down from above the roofs at u_E ≈ 0.1 U (Bentham & Britter 2003),
//     i.e. a relaxation toward the open wind at rate u_E / h, where h is the local mean building height.
//     Low-rise blocks refresh fast, tall districts slowly — heights now matter.
//  2. Tower downwash: on the windward face of buildings ≥ 30 m, faster air from ≈0.7 h is pulled down
//     (power-law profile) and the solver turns it into corner streams around the base.
// Output: per north-up 6 m cell, mean speed ratio S = E|u|/U2, fluctuation σ = sd|u|/U2, and mean vector.
// U2 is the open-sea wind at 2 m. usage: node solve.mjs <dirFromDeg> [steps]
import fs from 'node:fs';
const DIR = +process.argv[2], STEPS = +(process.argv[3] || 12000), SPIN = Math.round(STEPS / 3);
const geo = JSON.parse(fs.readFileSync(new URL('../geo.json', import.meta.url)));
const { box: BOX, heightsRaster: HR } = geo;
const Hr = new Float32Array(fs.readFileSync(new URL('./heights.bin', import.meta.url)).buffer.slice(0));
const hAt = (x, y) => { const i = Math.floor((x - BOX.x0) / HR.r), j = Math.floor((y - BOX.y0) / HR.r); return i < 0 || j < 0 || i >= HR.nx || j >= HR.ny ? 0 : Hr[j * HR.nx + i] };

const DX = 6, U = 0.05;
// flow direction (wind blows toward DIR+180)
const th = DIR * Math.PI / 180, fx = -Math.sin(th), fy = -Math.cos(th), nx_ = -fy, ny_ = fx;
const corners = [[BOX.x0, BOX.y0], [BOX.x1, BOX.y0], [BOX.x0, BOX.y1], [BOX.x1, BOX.y1]];
const a = corners.map(([x, y]) => x * fx + y * fy), b = corners.map(([x, y]) => x * nx_ + y * ny_);
const A0 = Math.min(...a) - 360, A1 = Math.max(...a) + 180, B0 = Math.min(...b) - 180, B1 = Math.max(...b) + 180;
const NX = Math.ceil((A1 - A0) / DX), NY = Math.ceil((B1 - B0) / DX), N = NX * NY;
const world = (i, j) => { const s = A0 + (i + 0.5) * DX, t = B0 + (j + 0.5) * DX; return [s * fx + t * nx_, s * fy + t * ny_] };

// building height on the rotated lattice (max over 3x3 sub-samples so 1-cell walls are not lost)
const hb = new Float32Array(N), solid = new Uint8Array(N);
for (let j = 0; j < NY; j++) for (let i = 0; i < NX; i++) {
  let hm = 0, n = 0;
  for (let u = -1; u <= 1; u++) for (let v = -1; v <= 1; v++) {
    const s = A0 + (i + 0.5 + u / 3) * DX, t = B0 + (j + 0.5 + v / 3) * DX;
    const h = hAt(s * fx + t * nx_, s * fy + t * ny_); if (h > 0) { n++; hm = Math.max(hm, h) }
  }
  if (n >= 5) { solid[j * NX + i] = 1; hb[j * NX + i] = hm }
}
// local mean building height over a 66 m window (buildings only), for the exchange rate
const W = 5, rate = new Float32Array(N), tgt = new Float32Array(N);
{
  const S = new Float64Array((NX + 1) * (NY + 1)), C = new Float64Array((NX + 1) * (NY + 1));
  for (let j = 0; j < NY; j++) for (let i = 0; i < NX; i++) {
    const k = (j + 1) * (NX + 1) + i + 1, h = hb[j * NX + i];
    S[k] = h + S[k - 1] + S[k - NX - 1] - S[k - NX - 2]; C[k] = (h > 0 ? 1 : 0) + C[k - 1] + C[k - NX - 1] - C[k - NX - 2];
  }
  const box = (A, i0, j0, i1, j1) => A[j1 * (NX + 1) + i1] - A[j0 * (NX + 1) + i1] - A[j1 * (NX + 1) + i0] + A[j0 * (NX + 1) + i0];
  for (let j = 0; j < NY; j++) for (let i = 0; i < NX; i++) {
    const i0 = Math.max(0, i - W), i1 = Math.min(NX, i + W + 1), j0 = Math.max(0, j - W), j1 = Math.min(NY, j + W + 1);
    const c = box(C, i0, j0, i1, j1), hm = c > 0 ? box(S, i0, j0, i1, j1) / c : 0;
    const frac = c / ((i1 - i0) * (j1 - j0));
    const h = Math.max(6, hm);                         // metres
    // exchange velocity 0.1U over canopy depth; open water (frac→0) relaxes as a 6 m layer
    rate[j * NX + i] = 0.1 * U / (h / DX) * (1 - 0.5 * frac);
    tgt[j * NX + i] = U;
  }
}
// tower downwash: cells upstream of a tall face within 0.5 h get a faster target and stronger mixing
let nDw = 0;
for (let j = 0; j < NY; j++) for (let i = 0; i < NX; i++) {
  const k = j * NX + i; if (solid[k]) continue;
  for (let d = 1; d <= 14; d++) {
    if (i + d >= NX) break; const kk = k + d;
    if (solid[kk]) {
      const h = hb[kk];
      if (h >= 30 && d * DX <= 0.5 * h) {
        const boost = Math.pow(0.7 * h / 2, 0.16);     // U(0.7h)/U(2 m), power law α = 0.16
        tgt[k] = Math.max(tgt[k], U * boost); rate[k] = Math.max(rate[k], 0.02); nDw++;
      }
      break;
    }
  }
}

// D2Q9
const ex = [0, 1, 0, -1, 0, 1, -1, -1, 1], ey = [0, 0, 1, 0, -1, 1, 1, -1, -1], wt = [4 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 36, 1 / 36, 1 / 36, 1 / 36], opp = [0, 3, 4, 1, 2, 7, 8, 5, 6];
const tau0 = 0.5 + 3 * 0.0008, CS2 = 0.17 * 0.17;
let f = new Float32Array(9 * N), g = new Float32Array(9 * N);
const feqIn = ex.map((_, q) => { const cu = 3 * ex[q] * U; return wt[q] * (1 + cu + cu * cu / 2 - 1.5 * U * U) });
for (let k = 0; k < N; k++) for (let q = 0; q < 9; q++) f[q * N + k] = feqIn[q];
const sS = new Float64Array(N), sS2 = new Float64Array(N), sX = new Float64Array(N), sY = new Float64Array(N); let ns = 0;
const fi = new Float64Array(9);
// precomputed pull sources: >=0 flat index into f; -1 inflow equilibrium; else -(2+index) for bounce/outflow
const fluid = []; for (let k = 0; k < N; k++) if (!solid[k]) fluid.push(k);
const NF = fluid.length, src = new Int32Array(NF * 9);
fluid.forEach((k, n) => {
  const i = k % NX, j = (k / NX) | 0;
  for (let q = 0; q < 9; q++) {
    const si = i - ex[q]; let sj = j - ey[q]; if (sj < 0) sj += NY; else if (sj >= NY) sj -= NY;
    let s;
    if (si < 0) s = -1;
    else if (si >= NX) s = -(2 + q * N + k);
    else { const sk = sj * NX + si; s = solid[sk] ? -(2 + opp[q] * N + k) : q * N + sk }
    src[n * 9 + q] = s;
  }
});
const t0 = Date.now();
for (let step = 0; step < STEPS; step++) {
  const sample = step >= SPIN && step % 4 === 0; if (sample) ns++;
  for (let n = 0; n < NF; n++) {
    const k = fluid[n], b9 = n * 9;
    let rho = 0, mx = 0, my = 0;
    for (let q = 0; q < 9; q++) {
      const s = src[b9 + q];
      const v = s >= 0 ? f[s] : s === -1 ? feqIn[q] : f[-s - 2];
      fi[q] = v; rho += v; mx += v * ex[q]; my += v * ey[q];
    }
    if (!(rho > 0.3 && rho < 3)) { rho = 1; mx = U; my = 0; for (let q = 0; q < 9; q++) fi[q] = feqIn[q] }
    const ux = mx / rho, uy = my / rho;
    // LES: non-equilibrium momentum flux
    let pxx = 0, pyy = 0, pxy = 0; const usq = ux * ux + uy * uy;
    for (let q = 0; q < 9; q++) {
      const cu = 3 * (ex[q] * ux + ey[q] * uy), fe = wt[q] * rho * (1 + cu + cu * cu / 2 - 1.5 * usq), d = fi[q] - fe;
      pxx += ex[q] * ex[q] * d; pyy += ey[q] * ey[q] * d; pxy += ex[q] * ey[q] * d;
    }
    const Q = Math.sqrt(pxx * pxx + pyy * pyy + 2 * pxy * pxy);
    const tau = 0.5 * (tau0 + Math.sqrt(tau0 * tau0 + 18 * Math.SQRT2 * CS2 * Q / rho));
    // forcing toward the over-roof wind (velocity shift)
    const r = rate[k], vx = ux + tau * r * (tgt[k] - ux), vy = uy + tau * r * (0 - uy), vsq = vx * vx + vy * vy;
    for (let q = 0; q < 9; q++) {
      const cu = 3 * (ex[q] * vx + ey[q] * vy), fe = wt[q] * rho * (1 + cu + cu * cu / 2 - 1.5 * vsq);
      g[q * N + k] = fi[q] - (fi[q] - fe) / tau;
    }
    if (sample) { const sp = Math.sqrt(usq); sS[k] += sp; sS2[k] += sp * sp; sX[k] += ux; sY[k] += uy }
  }
  const t = f; f = g; g = t;
  if (step % 2000 === 0) console.error(`dir ${DIR} step ${step} ${((Date.now() - t0) / 1000).toFixed(0)}s`);
}

// resample to the north-up 6 m output grid
const OX = Math.round((BOX.x1 - BOX.x0) / DX), OY = Math.round((BOX.y1 - BOX.y0) / DX);
const out = { dir: DIR, nx: OX, ny: OY, S: new Uint8Array(OX * OY), sd: new Uint8Array(OX * OY), vx: new Int8Array(OX * OY), vy: new Int8Array(OX * OY) };
for (let j = 0; j < OY; j++) for (let i = 0; i < OX; i++) {
  const x = BOX.x0 + (i + 0.5) * DX, y = BOX.y0 + (j + 0.5) * DX;
  const s = x * fx + y * fy, t = x * nx_ + y * ny_;
  const ri = Math.floor((s - A0) / DX), rj = Math.floor((t - B0) / DX), k = rj * NX + ri, o = j * OX + i;
  if (ri < 0 || rj < 0 || ri >= NX || rj >= NY || solid[k]) { out.S[o] = 255; continue }
  const m = sS[k] / ns, sd = Math.sqrt(Math.max(0, sS2[k] / ns - m * m));
  out.S[o] = Math.min(254, Math.round(m / U * 100)); out.sd[o] = Math.min(255, Math.round(sd / U * 100));
  const mx = sX[k] / ns / U, my = sY[k] / ns / U;          // rotated frame → world
  const wx = mx * fx + my * nx_, wy = mx * fy + my * ny_;
  out.vx[o] = Math.max(-127, Math.min(127, Math.round(wx * 60))); out.vy[o] = Math.max(-127, Math.min(127, Math.round(wy * 60)));
}
fs.mkdirSync(new URL('./out/', import.meta.url), { recursive: true });
fs.writeFileSync(new URL(`./out/dir${String(DIR).padStart(5, '0')}.bin`, import.meta.url), Buffer.concat([Buffer.from(out.S), Buffer.from(out.sd), Buffer.from(out.vx.buffer), Buffer.from(out.vy.buffer)]));
console.log(JSON.stringify({ dir: DIR, lattice: [NX, NY], fluid: N - solid.reduce((a, b) => a + b, 0), downwashCells: nDw, seconds: (Date.now() - t0) / 1000, out: [OX, OY] }));
