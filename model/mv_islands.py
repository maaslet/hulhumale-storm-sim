"""Classify every Maldivian island from OpenStreetMap as inhabited, resort or other, and simplify
the outlines for drawing.  Inputs in raw/mv/: islandgeom.json (place=island|islet with geometry),
bld.json (building centres), mosques.json (places of worship), resorts.json (tourism=hotel,
leisure=resort), wd.json (Wikidata places with their atoll).  Output: ../mv_islands.json.
Rule: inhabited = at least one mosque and 25 buildings; resort = has a hotel or resort feature
otherwise.  Atoll = the atoll of the nearest Wikidata island that has one."""
import json, math, os, collections, re
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(H, 'raw', 'mv')
rd = lambda f: json.load(open(os.path.join(R, f)))

def stitch(ways):
    rings, segs = [], [list(w) for w in ways if len(w) > 1]
    while segs:
        r = segs.pop()
        changed = True
        while r[0] != r[-1] and changed:
            changed = False
            for k, s in enumerate(segs):
                if s[0] == r[-1]: r += s[1:]
                elif s[-1] == r[-1]: r += s[::-1][1:]
                elif s[-1] == r[0]: r = s + r[1:]
                elif s[0] == r[0]: r = s[::-1] + r[1:]
                else: continue
                segs.pop(k); changed = True; break
        if len(r) >= 4: rings.append(r)
    return rings

isl = []
cw = [[(p['lat'], p['lon']) for p in e['geometry']] for e in rd('coast.json')['elements'] if e.get('geometry')]
for r in stitch(cw):
    if r[0] != r[-1]: continue
    isl.append({'rings': [r], 'name': '', 'names': []})
# named OSM islands and Wikidata islands, as points, to name the coastline rings
named = []
for e in rd('islandgeom.json')['elements']:
    t = e.get('tags', {}); n = t.get('name:en') or t.get('name')
    if not n: continue
    g = [(p['lat'], p['lon']) for p in (e.get('geometry') or [q for m in e.get('members', []) for q in (m.get('geometry') or [])]) if p]
    if not g: continue
    named.append(((sum(p[0] for p in g) / len(g)), sum(p[1] for p in g) / len(g), n, 0))
for x in rd('wd.json')['results']['bindings']:
    v = x['c']['value']
    if not v.startswith('Point(') or 'island' not in x['types']['value']: continue
    lo, la = map(float, v[6:].rstrip(')').split()); named.append((la, lo, x['l']['value'], 1))
def bbox(rs):
    la = [p[0] for r in rs for p in r]; lo = [p[1] for r in rs for p in r]
    return min(la), max(la), min(lo), max(lo)
def area_m2(r):
    la0 = r[0][0]; k = 111320 * math.cos(math.radians(la0))
    return abs(sum((r[i][1] * k) * (r[i + 1][0] * 110574) - (r[i + 1][1] * k) * (r[i][0] * 110574) for i in range(len(r) - 1))) / 2
def inside(r, la, lo):
    c = False
    for i in range(len(r) - 1):
        (a1, o1), (a2, o2) = r[i], r[i + 1]
        if (a1 > la) != (a2 > la) and lo < o1 + (la - a1) / (a2 - a1) * (o2 - o1): c = not c
    return c
print('islands', len(isl))
for s in isl:
    s['bb'] = bbox(s['rings']); s['area'] = sum(area_m2(r) for r in s['rings'])
    s['b'] = s['m'] = 0; s['hotels'] = []

# spatial hash at 0.02°
G = collections.defaultdict(list)
for k, s in enumerate(isl):
    a0, a1, o0, o1 = s['bb']
    for i in range(int(a0 / .02), int(a1 / .02) + 1):
        for j in range(int(o0 / .02), int(o1 / .02) + 1): G[(i, j)].append(k)
def find(la, lo):
    for k in G.get((int(la / .02), int(lo / .02)), []):
        s = isl[k]; a0, a1, o0, o1 = s['bb']
        if a0 <= la <= a1 and o0 <= lo <= o1 and any(inside(r, la, lo) for r in s['rings']): return s
def pt(e):
    if 'center' in e: return e['center']['lat'], e['center']['lon']
    return e.get('lat'), e.get('lon')
for e in rd('bld.json')['elements']:
    la, lo = pt(e)
    if la is None: continue
    s = find(la, lo)
    if s: s['b'] += 1
for e in rd('mosques.json')['elements']:
    la, lo = pt(e); s = find(la, lo) if la is not None else None
    if s: s['m'] += 1
for e in rd('resorts.json')['elements']:
    la, lo = pt(e); s = find(la, lo) if la is not None else None
    if s: s['hotels'].append((e['tags'].get('leisure') == 'resort', e['tags'].get('name:en') or e['tags'].get('name', '')))

for la, lo, n, src in named:
    t = find(la, lo)
    if t is None:      # Wikidata points can sit just off the shore: take a ring within ~400 m
        best = None
        for k in G.get((int(la / .02), int(lo / .02)), []):
            s2 = isl[k]; a0, a1, o0, o1 = s2['bb']
            d = max(a0 - la, la - a1, 0) ** 2 + max(o0 - lo, lo - o1, 0) ** 2
            if d < (0.004) ** 2 and (best is None or d < best[0]): best = (d, s2)
        t = best and best[1]
    if t is not None: t['names'].append((src, n))
for s2 in isl:
    if s2['names']: s2['name'] = sorted(s2['names'])[0][1]
# mosques just off a mapped shore (piers, reclaimed land not yet in the coastline)
# atolls from Wikidata
AT = {'Haa Alif Atoll': 'Haa Alifu', 'Haa Dhaalu Atoll': 'Haa Dhaalu', 'Shaviyani Atoll': 'Shaviyani', 'Noonu Atoll': 'Noonu', 'Raa Atoll': 'Raa',
      'Baa Atoll': 'Baa', 'Lhaviyani Atoll': 'Lhaviyani', 'Kaafu Atoll': 'Kaafu', 'Malé': 'Kaafu', 'North Malé Atoll': 'Kaafu', 'South Malé Atoll': 'Kaafu',
      'Alif Alif Atoll': 'Alifu Alifu', 'Alif Dhaal Atoll': 'Alifu Dhaalu', 'Vaavu Atoll': 'Vaavu', 'Meemu Atoll': 'Meemu', 'Faafu Atoll': 'Faafu',
      'Dhaalu Atoll': 'Dhaalu', 'Thaa Atoll': 'Thaa', 'Laamu Atoll': 'Laamu', 'Haddhunmathi Atoll': 'Laamu', 'Gaafu Alif Atoll': 'Gaafu Alifu',
      'Gaafu Dhaalu Atoll': 'Gaafu Dhaalu', 'Gnaviyani Atoll': 'Gnaviyani', 'Addu Atoll': 'Addu', 'Addu City': 'Addu'}
ref = []
for x in rd('wd.json')['results']['bindings']:
    a = AT.get(x.get('atollL', {}).get('value'))
    if not a: continue
    v = x['c']['value']
    if not v.startswith('Point('): continue
    lo, la = map(float, v[6:].rstrip(')').split())
    ref.append((la, lo, a))
def atoll(la, lo):
    return min(ref, key=lambda r: (r[0] - la) ** 2 + ((r[1] - lo) * math.cos(math.radians(la))) ** 2)[2]

# Douglas-Peucker in metres
def dp(r, tol):
    if len(r) < 4: return r
    la0 = r[0][0]; k = 111320 * math.cos(math.radians(la0))
    P = [(p[1] * k, p[0] * 110574) for p in r]
    keep = [False] * len(r); keep[0] = keep[-1] = True; st = [(0, len(r) - 1)]
    while st:
        i, j = st.pop(); (x1, y1), (x2, y2) = P[i], P[j]; dx, dy = x2 - x1, y2 - y1; L = math.hypot(dx, dy) or 1e-9
        best, bk = -1, -1
        for m in range(i + 1, j):
            d = abs(dy * (P[m][0] - x1) - dx * (P[m][1] - y1)) / L if L > 1e-6 else math.hypot(P[m][0] - x1, P[m][1] - y1)
            if d > best: best, bk = d, m
        if best > tol: keep[bk] = True; st += [(i, bk), (bk, j)]
    return [p for p, f in zip(r, keep) if f]

# inhabited islands: Wikipedia's list of the 192 official inhabited islands, placed on the OSM coastline
inh = json.load(open(os.path.join(R, 'wp_inhabited.json')))
def dist2(a, b): return (a[0] - b[0]) ** 2 + ((a[1] - b[1]) * math.cos(math.radians(a[0]))) ** 2
for x in inh:
    x['n'] = re.sub(r'\s*\(.*', '', x['n']).strip()
    if not x['c']:          # fall back to an OSM or Wikidata island of the same name inside the same atoll
        mates = [y['c'] for y in inh if y['a'] == x['a'] and y['c']]
        mid = (sum(m[0] for m in mates) / len(mates), sum(m[1] for m in mates) / len(mates))
        c = [(dist2((la, lo), mid), (la, lo)) for la, lo, n, _ in named if n.split(' (')[0].lower() == x['n'].lower()]
        if c: x['c'] = min(c)[1]
def ring_for(la, lo, maxdeg=0.012):
    t = find(la, lo)
    if t is not None: return t
    best = None
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            for k in G.get((int(la / .02) + di, int(lo / .02) + dj), []):
                s2 = isl[k]; a0, a1, o0, o1 = s2['bb']
                d = max(a0 - la, la - a1, 0) ** 2 + (max(o0 - lo, lo - o1, 0) * math.cos(math.radians(la))) ** 2
                if d < maxdeg ** 2 and (best is None or d < best[0]): best = (d, s2)
    return best and best[1]
places, used = [], set()
for x in inh:
    if not x['c']: print('no position', x['n']); continue
    la, lo = x['c']; r = ring_for(la, lo)
    if r is not None:
        used.add(id(r)); a0, a1, o0, o1 = r['bb']; r['kind'] = 'i'
        if not (a0 <= la <= a1 and o0 <= lo <= o1): la, lo = (a0 + a1) / 2, (o0 + o1) / 2
    places.append({'n': x['n'], 'k': 'i', 'a': x['a'], 'lat': round(la, 4), 'lon': round(lo, 4)})
# resorts: an island with a hotel or resort that is not one of the inhabited islands
for x in rd('wd.json')['results']['bindings']:      # Wikidata hotels and resorts fill gaps in OSM
    v = x['c']['value']; ty = x['types']['value']
    if not v.startswith('Point(') or not any(k in ty for k in ('hotel', 'resort')): continue
    lo, la = map(float, v[6:].rstrip(')').split()); r = ring_for(la, lo, 0.008)
    if r is not None and not any(h[1] == x['l']['value'] for h in r['hotels']): r['hotels'].append((False, x['l']['value']))
for s2 in isl:
    if id(s2) in used or not s2['hotels'] or s2['area'] < 3000: continue
    h = sorted(s2['hotels'], key=lambda h: (not h[0], -len(h[1])))
    n = next((n for r_, n in h if n), '') or s2['name']
    if not n: continue
    a0, a1, o0, o1 = s2['bb']; la, lo = (a0 + a1) / 2, (o0 + o1) / 2
    near = min((p for p in places if p['k'] == 'i'), key=lambda p: dist2((p['lat'], p['lon']), (la, lo)))
    s2['kind'] = 'r'
    places.append({'n': n, 'isl': s2['name'] if s2['name'] and s2['name'].lower() not in n.lower() else '', 'k': 'r', 'a': near['a'], 'lat': round(la, 4), 'lon': round(lo, 4)})
shapes = []
for s2 in isl:
    rings = [[(round(p[0], 5), round(p[1], 5)) for p in dp(r, 12)] for r in s2['rings']]
    rings = [r for r in rings if len(r) >= 4]
    if rings: shapes.append([s2.get('kind', 'o'), rings])
order = ['Haa Alifu', 'Haa Dhaalu', 'Shaviyani', 'Noonu', 'Raa', 'Baa', 'Lhaviyani', 'Kaafu', 'Alifu Alifu', 'Alifu Dhaalu', 'Vaavu', 'Faafu', 'Meemu', 'Dhaalu', 'Thaa', 'Laamu', 'Gaafu Alifu', 'Gaafu Dhaalu', 'Gnaviyani', 'Addu']
places.sort(key=lambda p: -p['lat'])
json.dump({'atolls': order, 'places': places, 'shapes': shapes}, open(os.path.join(H, '..', 'mv_islands.json'), 'w'), separators=(',', ':'))
c = collections.Counter(p['k'] for p in places); print(c, len(shapes), os.path.getsize(os.path.join(H, '..', 'mv_islands.json')))
print(collections.Counter(p['a'] for p in places if p['k'] == 'r'))
