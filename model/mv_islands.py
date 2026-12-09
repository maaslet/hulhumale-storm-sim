"""Island list and outlines for the Maldives map, from the Maldives Land and Survey Authority island layer
(raw/mv/lsa_*.geojson, downloaded from
https://services7.arcgis.com/yvCbn3q8PPtPLZIM/arcgis/rest/services/island_20240509/FeatureServer/0).
Kinds: i = Residential Island; r = Tourism Island in use as a resort (Usage "Resort", or an OpenStreetMap or
Wikidata hotel or resort on it); x = Industrial or Institutional Island (airports, industry, security);
t = other tourism islands (leased, not listed as an operating resort); o = uninhabited.
Resort brand names come from OpenStreetMap (resorts.json) and Wikidata (wd.json) points on the island.
Output: ../mv_islands.json with places (i, r, x) and simplified outlines for every island."""
import json, math, os, glob, collections, re
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(H, 'raw', 'mv')
rd = lambda f: json.load(open(os.path.join(R, f)))
feats = [f for p in sorted(glob.glob(os.path.join(R, 'lsa_*.geojson'))) for f in json.load(open(p))['features']]
AT = {'MLE': 'Kaafu', 'Seenu': 'Addu'}

def rings_of(g):
    if not g: return []
    polys = [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates'] if g['type'] == 'MultiPolygon' else []
    return [[(p[1], p[0]) for p in poly[0]] for poly in polys if poly and len(poly[0]) >= 4]   # outer rings, (lat, lon)
def inside(r, la, lo):
    c = False
    for i in range(len(r) - 1):
        (a1, o1), (a2, o2) = r[i], r[i + 1]
        if (a1 > la) != (a2 > la) and lo < o1 + (la - a1) / (a2 - a1) * (o2 - o1): c = not c
    return c

isl = []
for f in feats:
    a = f['properties']; rings = rings_of(f['geometry'])
    if not rings: continue
    la = [p[0] for r in rings for p in r]; lo = [p[1] for r in rings for p in r]
    cat, use = (a.get('category') or '').strip(), (a.get('Usage') or '').strip()
    kind = {'Residential Island': 'i', 'Tourism Island': 't', 'Industrial Island': 'x', 'Institutional Island': 'x'}.get(cat, 'o')
    if kind == 't' and use in ('Resort', 'Luxury Villa'): kind = 'r'
    isl.append({'name': (a.get('islandName') or '').strip(), 'dv': a.get('islandNa_1') or '', 'atoll': AT.get(a.get('atoll'), a.get('atoll')),
                'capital': a.get('capital') == 'Y', 'use': use, 'sector': (a.get('Sector') or '').strip(), 'ha': a.get('Area_ha'),
                'kind': kind, 'rings': rings, 'bb': (min(la), max(la), min(lo), max(lo)), 'hotels': []})

G = collections.defaultdict(list)
for k, s in enumerate(isl):
    a0, a1, o0, o1 = s['bb']
    for i in range(int(a0 / .02) - 1, int(a1 / .02) + 2):
        for j in range(int(o0 / .02) - 1, int(o1 / .02) + 2): G[(i, j)].append(k)
def near(la, lo, tol=0.003):
    best = None
    for k in G.get((int(la / .02), int(lo / .02)), []):
        s = isl[k]; a0, a1, o0, o1 = s['bb']
        if a0 - tol <= la <= a1 + tol and o0 - tol <= lo <= o1 + tol:
            if any(inside(r, la, lo) for r in s['rings']): return s
            d = max(a0 - la, la - a1, 0) ** 2 + max(o0 - lo, lo - o1, 0) ** 2
            if best is None or d < best[0]: best = (d, s)
    return best and best[1]

for e in rd('resorts.json')['elements']:
    p = e.get('center') or e; la, lo = p.get('lat'), p.get('lon'); n = e['tags'].get('name:en') or e['tags'].get('name')
    if la is None or not n: continue
    s = near(la, lo)
    if s: s['hotels'].append((e['tags'].get('leisure') == 'resort', n))
for x in rd('wd.json')['results']['bindings']:
    v = x['c']['value']; ty = x['types']['value']
    if not v.startswith('Point(') or not any(k in ty for k in ('hotel', 'resort')): continue
    lo, la = map(float, v[6:].rstrip(')').split()); s = near(la, lo)
    if s and not any(h[1] == x['l']['value'] for h in s['hotels']): s['hotels'].append((False, x['l']['value']))

def dp(r, tol):
    if len(r) < 5: return r
    k = 111320 * math.cos(math.radians(r[0][0])); P = [(p[1] * k, p[0] * 110574) for p in r]
    keep = [False] * len(r); keep[0] = keep[-1] = True; st = [(0, len(r) - 1)]
    while st:
        i, j = st.pop(); (x1, y1), (x2, y2) = P[i], P[j]; L = math.hypot(x2 - x1, y2 - y1)
        best, bk = -1, -1
        for m in range(i + 1, j):
            d = abs((y2 - y1) * (P[m][0] - x1) - (x2 - x1) * (P[m][1] - y1)) / L if L > 1e-6 else math.hypot(P[m][0] - x1, P[m][1] - y1)
            if d > best: best, bk = d, m
        if best > tol: keep[bk] = True; st += [(i, bk), (bk, j)]
    return [p for p, f in zip(r, keep) if f]

places, shapes = [], []
for s in isl:
    if s['kind'] == 't' and s['hotels']: s['kind'] = 'r'
    rings = [[(round(p[0], 5), round(p[1], 5)) for p in dp(r, 8)] for r in s['rings']]
    rings = [r for r in rings if len(r) >= 4]
    if rings: shapes.append([s['kind'], rings])
    if s['kind'] not in ('i', 'r', 'x') or not s['name']: continue
    a0, a1, o0, o1 = s['bb']; la, lo = (a0 + a1) / 2, (o0 + o1) / 2
    if not any(inside(r, la, lo) for r in s['rings']):          # crescent-shaped islands: use the ring's mean point
        r = max(s['rings'], key=len); la, lo = sum(p[0] for p in r) / len(r), sum(p[1] for p in r) / len(r)
    p = {'n': s['name'], 'k': s['kind'], 'a': s['atoll'], 'lat': round(la, 4), 'lon': round(lo, 4), 'ha': round(s['ha'] or 0, 1)}
    if s['kind'] == 'r':
        h = sorted(s['hotels'], key=lambda h: (not h[0], -len(h[1])))
        bad = re.compile(r'reception|recreation|kid|club house|restaurant|jetty', re.I)   # facility labels, not resort names
        brand = next((n for _, n in h if n and n.lower() != s['name'].lower() and not bad.search(n) and not n[0].islower()), '')
        if brand: p['n'], p['isl'] = brand, s['name']
    if s['kind'] == 'x': p['use'] = s['use'] or s['sector']
    if s['capital']: p['cap'] = 1
    places.append(p)
order = ['Haa Alifu', 'Haa Dhaalu', 'Shaviyani', 'Noonu', 'Raa', 'Baa', 'Lhaviyani', 'Kaafu', 'Alifu Alifu', 'Alifu Dhaalu', 'Vaavu', 'Faafu', 'Meemu', 'Dhaalu', 'Thaa', 'Laamu', 'Gaafu Alifu', 'Gaafu Dhaalu', 'Gnaviyani', 'Addu']
places.sort(key=lambda p: -p['lat'])
json.dump({'atolls': order, 'source': 'Maldives Land and Survey Authority, island layer 2024-05-09', 'places': places, 'shapes': shapes},
          open(os.path.join(H, '..', 'mv_islands.json'), 'w'), separators=(',', ':'))
print(collections.Counter(p['k'] for p in places), collections.Counter(s['kind'] for s in isl), len(shapes), os.path.getsize(os.path.join(H, '..', 'mv_islands.json')))
print('atolls', sorted(collections.Counter(p['a'] for p in places).items()))
print('resorts with brand', sum(1 for p in places if p['k'] == 'r' and 'isl' in p), [p['n'] for p in places if p['k'] == 'x'][:15])
