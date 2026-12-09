"""Pack the Maldives-wide forecast into ../mv.json.
Grid fields per hour and 0.25° cell, from the 51-run ECMWF IFS ensemble:
  w50, w90   sustained 10 m wind, median and 1-in-10 high (m/s ×10)
  g50, g90   10 m gust, median and 1-in-10 high (m/s ×10)
  pg, ps     % of runs with sustained wind at gale (≥17.2 m/s) and storm (≥24.5 m/s) force
  pb         % of runs with gusts ≥ 20 m/s (people can be blown over; Hunt et al. 1976)
  r          mean rain (mm/h ×10);  dir  ensemble-mean wind direction (°/2);  hs  waves (m ×10, single run)
Storm tracks: in every run, every 3 h, the sea-level pressure minimum on a 1° grid (after removing the
domain median, which takes out the daily pressure tide), refined by a parabolic fit, kept where it is at
least 2 hPa below its surroundings and continuous with the previous position (≤ 350 km in 3 h).
Per island: % of runs whose centre passes within 100 km and 200 km, median closest distance and time."""
import json, os, glob, math, datetime, statistics as S
import surge as SU
GEN = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5))).strftime('%Y-%m-%dT%H:%M')   # Maldives time
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(os.environ.get('RAW_DIR') or os.path.join(H, 'raw'), 'mv')
ld = lambda pat: [x for f in sorted(glob.glob(os.path.join(R, pat))) for x in json.load(open(f))]
eg, ep, mg = ld('ens_grid_*.json'), ld('ens_p_*.json'), ld('marine_grid_*.json')
T = eg[0]['hourly']['time']; N = len(T)
def members(h, var):
    return [h[k] for k in h if (k == var or k.startswith(var + '_member')) and any(v is not None for v in h[k])]
def q(a, p):
    a = sorted(a); i = (len(a) - 1) * p; l = int(i); return a[l] + (a[min(l + 1, len(a) - 1)] - a[l]) * (i - l)
LAT0, LON0, D, NI, NJ = -0.75, 72.5, .25, 35, 7
F = {k: [[0] * (NI * NJ) for _ in range(N)] for k in ('w50', 'w90', 'g50', 'g90', 'pg', 'ps', 'pb', 'r', 'dir', 'hs')}
DY = {k: [[0] * (NI * NJ) for _ in range(N // 24)] for k in ('g15', 'g20', 'g28', 'r30', 'r75', 'r150')}
def cell(lat, lon): return round((lat - LAT0) / D) * NJ + round((lon - LON0) / D)
# results come back in request order; the model snaps each request to its nearest grid point
gf = os.path.join(R, 'grid.json')
grid_req = [tuple(x) for x in json.load(open(gf))] if os.path.exists(gf) else [(round(-0.75 + .25 * i, 2), round(72.5 + .25 * j, 2)) for i in range(35) for j in range(7)]
HAS = sorted({cell(la, lo) for la, lo in grid_req})
for (la0, lo0), o in zip(grid_req, eg):
    c = cell(la0, lo0); h = o['hourly']
    W, G, Dd, Rr = members(h, 'wind_speed_10m'), members(h, 'wind_gusts_10m'), members(h, 'wind_direction_10m'), members(h, 'precipitation')
    for i in range(N):
        w = [m[i] or 0 for m in W]; g = [max(a[i] or 0, (b[i] or 0) * 1.2) for a, b in zip(G, W)]
        F['w50'][i][c] = round(q(w, .5) * 10); F['w90'][i][c] = round(q(w, .9) * 10)
        F['g50'][i][c] = round(q(g, .5) * 10); F['g90'][i][c] = round(q(g, .9) * 10)
        F['pg'][i][c] = round(100 * sum(x >= 17.2 for x in w) / len(w)); F['ps'][i][c] = round(100 * sum(x >= 24.5 for x in w) / len(w))
        F['pb'][i][c] = round(100 * sum(x >= 20 for x in g) / len(g)); F['r'][i][c] = round(S.mean(m[i] or 0 for m in Rr) * 10)
        sx = sum(math.sin(math.radians(m[i] or 0)) * (W[k][i] or 0) for k, m in enumerate(Dd)); cx = sum(math.cos(math.radians(m[i] or 0)) * (W[k][i] or 0) for k, m in enumerate(Dd))
        F['dir'][i][c] = round((math.degrees(math.atan2(sx, cx)) % 360) / 2)
    # per day, per run: highest gust and total rain → % of runs crossing each impact tier
    for d in range(N // 24):
        sl = range(d * 24, d * 24 + 24)
        gm = [max(max(G[k][i] or 0, (W[k][i] or 0) * 1.2) for i in sl) for k in range(len(W))]
        rt = [sum(m[i] or 0 for i in sl) for m in Rr]
        for key, arr, th in (('g15', gm, 15), ('g20', gm, 20), ('g28', gm, 28), ('r30', rt, 30), ('r75', rt, 75), ('r150', rt, 150)):
            DY[key][d][c] = round(100 * sum(x >= th for x in arr) / len(arr))
# waves: one request for the whole grid, also in request order
for (la, lo), o in zip(grid_req, mg):
    c = cell(la, lo); hs = o['hourly'].get('wave_height') or []
    for i in range(N): F['hs'][i][c] = round((hs[i] or 0) * 10) if i < len(hs) and hs[i] is not None else 0

# ---- storm tracks ----
PL = sorted({o['latitude'] for o in ep}); PO = sorted({o['longitude'] for o in ep})
idx = {(round(o['latitude']), round(o['longitude'])): o for o in ep}
lats = sorted({k[0] for k in idx}); lons = sorted({k[1] for k in idx})
nm = len(members(ep[0]['hourly'], 'pressure_msl'))
mem = {k: members(o['hourly'], 'pressure_msl') for k, o in idx.items()}
def hav(a, b, c, d):
    p1, p2 = math.radians(a), math.radians(c); dl = math.radians(d - b); dp = p2 - p1
    return 2 * 6371 * math.asin(math.sqrt(math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2))
tracks = []
for m in range(nm):
    tr, prev = [], None
    for i in range(0, N, 3):
        P = {k: v[m][i] for k, v in mem.items() if v[m][i] is not None}
        med = S.median(P.values()); best = None
        for (la, lo), p in P.items():
            if la in (lats[0], lats[-1]) or lo in (lons[0], lons[-1]): continue
            nb = [P.get((la + a, lo + b)) for a in (-1, 0, 1) for b in (-1, 0, 1) if (a, b) != (0, 0)]
            if None in nb or p > min(nb): continue
            ring = [P.get((la + a, lo + b)) for a in (-2, -1, 0, 1, 2) for b in (-2, -1, 0, 1, 2) if max(abs(a), abs(b)) == 2]
            ring = [x for x in ring if x is not None]
            depth = (S.mean(ring) if ring else med) - p
            if depth < 2: continue
            # parabolic refinement
            def par(a, b, c): den = a - 2 * b + c; return 0 if den <= 0 else max(-.5, min(.5, .5 * (a - c) / den))
            fla = la + par(P[(la - 1, lo)], p, P[(la + 1, lo)]); flo = lo + par(P[(la, lo - 1)], p, P[(la, lo + 1)])
            if prev and hav(prev[1], prev[2], fla, flo) > 350: continue
            sc = depth - (hav(prev[1], prev[2], fla, flo) / 200 if prev else 0)
            if best is None or sc > best[0]: best = (sc, fla, flo, p, depth)
        if best and (prev or (0 <= best[1] <= 8 and best[4] >= 3)):
            tr.append([i, round(best[1], 2), round(best[2], 2), round(best[3], 1)]); prev = (i, best[1], best[2])
        elif prev and i - prev[0] > 6: prev = None
    tracks.append(tr)

# ---- islands ----
isl = json.load(open(os.path.join(H, '..', 'mv_islands.json')))
for p in isl['places']:
    ds = []
    for tr in tracks:
        if not tr: ds.append((9999, None)); continue
        # densify between 3-hourly points
        best = (9999, None)
        for a, b in zip(tr, tr[1:] + [tr[-1]]):
            for f in (0, .25, .5, .75):
                la = a[1] + (b[1] - a[1]) * f; lo = a[2] + (b[2] - a[2]) * f; t = a[0] + (b[0] - a[0]) * f
                d = hav(p['lat'], p['lon'], la, lo)
                if d < best[0]: best = (d, t)
        ds.append(best)
    p['c100'] = round(100 * sum(d < 100 for d, _ in ds) / len(ds)); p['c200'] = round(100 * sum(d < 200 for d, _ in ds) / len(ds))
    hit = [d for d in ds if d[1] is not None]
    if hit:
        p['dmed'] = round(S.median(d for d, _ in hit), -1); p['tmed'] = round(S.median(t for _, t in hit))
    p['cell'] = cell(min(max(p['lat'], LAT0), LAT0 + D * (NI - 1)), min(max(p['lon'], LON0), LON0 + D * (NJ - 1)))
# per-island storm figures go in mv.json (mv_islands.json stays static)
PL = [[p['cell'], p['c100'], p['c200'], p.get('dmed'), p.get('tmed')] for p in isl['places']]
cfg = json.load(open(os.path.join(H, 'storm_config.json')))
named = T[0][:10] <= cfg.get('valid_until', '0000')

# ---- storm surge (surge.py): sea rise above the tide at the reef edge, per run ----
SR = SU.run_fields(tracks if named else [[] for _ in tracks], N, cfg)
for k in ('sg50', 'sg90'): F[k] = [[0] * (NI * NJ) for _ in range(N)]
for k in ('s50', 's100', 's150'): DY[k] = [[0] * (NI * NJ) for _ in range(N // 24)]
for c in HAS:
    la, lo = LAT0 + (c // NJ) * D, LON0 + (c % NJ) * D
    rr = SU.rise(SR, la, lo, [F['hs'][i][c] / 10 for i in range(N)], N)
    for i in range(N):
        col = [r[i] for r in rr]; F['sg50'][i][c] = round(q(col, .5) * 100); F['sg90'][i][c] = round(q(col, .9) * 100)
    for d in range(N // 24):
        mx = [max(r[d * 24:d * 24 + 24]) for r in rr]
        for key, th in (('s50', .5), ('s100', 1.0), ('s150', 1.5)): DY[key][d][c] = round(100 * sum(x >= th for x in mx) / len(mx))

# small storm summary for the Hulhumalé page (storm.json)
def bearing(a, b, c, d):
    y = math.sin(math.radians(d - b)) * math.cos(math.radians(c)); x = math.cos(math.radians(a)) * math.sin(math.radians(c)) - math.sin(math.radians(a)) * math.cos(math.radians(c)) * math.cos(math.radians(d - b))
    return (math.degrees(math.atan2(y, x)) + 360) % 360
CMP = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW']
hm = next(p for p in isl['places'] if p['n'].startswith('Hulhumal'))
close = []
for tr in tracks:
    best = None
    for q_ in tr:
        d = hav(hm['lat'], hm['lon'], q_[1], q_[2])
        if best is None or d < best[0]: best = (d, q_)
    if best: close.append(best)
ntr = sum(1 for t in tracks if len(t) >= 4)
atl = {}
for p in isl['places']:
    pg = max(F['pg'][i][p['cell']] for i in range(N)); a = atl.setdefault(p['a'], [0, 0]); a[0] = max(a[0], pg); a[1] = max(a[1], p['c100'])
storm = {'generated': GEN, 'name': cfg['name'] if named else '', 'kind': cfg['kind'] if named else 'tropical low', 'runs': nm, 'runs_tracked': ntr, 'official': cfg.get('official', '') if named else '',
         'hulhumale': {'c100': hm['c100'], 'c200': hm['c200'], 'dmed': hm.get('dmed'), 'time': T[hm['tmed']] if 'tmed' in hm else None,
                       'pg': max(F['pg'][i][hm['cell']] for i in range(N)), 'from': CMP[round(S.median(bearing(hm['lat'], hm['lon'], c[1][1], c[1][2]) for c in close) / 22.5) % 16] if close else None},
         'surge': (lambda rr: {'t0': T[0], 'p50': [round(q([r[i] for r in rr], .5) * 100) for i in range(N)], 'p90': [round(q([r[i] for r in rr], .9) * 100) for i in range(N)],
                               'c50': round(100 * sum(max(r) >= .5 for r in rr) / len(rr)), 'c100': round(100 * sum(max(r) >= 1 for r in rr) / len(rr))})(SU.rise(SR, hm['lat'], hm['lon'], [F['hs'][i][hm['cell']] / 10 for i in range(N)], N)),
         'atolls': sorted([[a, v[0], v[1]] for a, v in atl.items()], key=lambda x: (-x[1], -x[2]))[:4]}
json.dump(storm, open(os.path.join(H, '..', 'storm.json'), 'w'), separators=(',', ':'), ensure_ascii=False)
print('storm', storm)
out = {'time': T, 'generated': GEN, 'grid': {'lat0': LAT0, 'lon0': LON0, 'd': D, 'ni': NI, 'nj': NJ}, 'f': F, 'day': DY, 'has': HAS, 'places': PL, 'tracks': tracks, 'members': nm}
json.dump(out, open(os.path.join(H, '..', 'mv.json'), 'w'), separators=(',', ':'))
ok = [t for t in tracks if t]
print('members', nm, 'with track', len(ok), 'size', os.path.getsize(os.path.join(H, '..', 'mv.json')))
for t in ok[:5]: print([(T[x[0]][5:13], x[1], x[2], x[3]) for x in t[::4]])
P = {p['n']: p for p in isl['places']}
for n in ('Hulhumalé', 'Fonadhoo', 'Vilufushi', 'Kudahuvadhoo', 'Muli', 'Felidhoo'):
    p = P.get(n)
    if p: print('surge', n, 'max p50/p90 cm', max(F['sg50'][i][p['cell']] for i in range(N)), max(F['sg90'][i][p['cell']] for i in range(N)), 'day % >=0.5/1/1.5 m', [max(DY[k][d][p['cell']] for d in range(N // 24)) for k in ('s50', 's100', 's150')])
for n in ('Hulhumalé', 'Malé', 'Burunee', 'Vilufushi', 'Thimarafushi', 'Fonadhoo', 'Kulhudhuffushi', 'Hithadhoo'):
    p = P.get(n); print(n, p and {k: p.get(k) for k in ('a', 'c100', 'c200', 'dmed', 'tmed')}, p and T[p['tmed']] if p and 'tmed' in p else '')
