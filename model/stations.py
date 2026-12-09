"""Station climatology from Maldives Meteorological Service daily records (raw/stations/*.csv, not
redistributed): for each station, the yearly maximum of the daily highest wind (knots) and of daily rain
(mm), fitted with a Gumbel distribution (method of moments), giving the level expected once in 2, 5, 10,
25 and 50 years.  Also December statistics and the five windiest and wettest days on record.
Output: ../stations.json (derived statistics only)."""
import csv, os, math, json, statistics as S, collections
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(H, 'raw', 'stations')
ST = {'hulhule': ('Hulhulé (Velana airport)', 4.1918, 73.5290, 'Kaafu'), 'hanimaadhoo': ('Hanimaadhoo', 6.7486, 73.1702, 'Haa Dhaalu'),
      'kadhdhoo': ('Kadhdhoo', 1.8592, 73.5219, 'Laamu'), 'kaadedhdhoo': ('Kaadedhdhoo', 0.4881, 72.9969, 'Gaafu Dhaalu'), 'gan': ('Gan (Addu)', -0.6934, 73.1557, 'Addu')}
def num(x):
    try: return float(x)
    except: return None
def gumbel(ann):
    m, s = S.mean(ann), S.stdev(ann); b = s * math.sqrt(6) / math.pi; mu = m - 0.5772 * b
    return {str(T): round(mu - b * math.log(-math.log(1 - 1 / T)), 1) for T in (2, 5, 10, 25, 50)}, (mu, b)
def rp(v, mu, b):   # return period in years of reaching v
    p = 1 - math.exp(-math.exp(-(v - mu) / b)); return round(1 / p, 1) if p > 0 else None
out = {}
for k, (name, la, lo, atoll) in ST.items():
    rows = list(csv.DictReader(open(os.path.join(R, k + '.csv'))))
    W, Rn = collections.defaultdict(list), collections.defaultdict(list); dec_w, dec_r, days = [], [], []
    for r in rows:
        y = int(r['Date'][:4]); w = num(r['max_wind_speed_kts']); rain = 0.0 if r['rainfall_mm'] == 'TR' else num(r['rainfall_mm'])
        if w is not None and 0 <= w < 150: W[y].append(w)
        if rain is not None and 0 <= rain < 600: Rn[y].append(rain)
        if r['Date'][5:7] == '12':
            if w is not None: dec_w.append(w)
            if rain is not None: dec_r.append(rain)
        days.append((r['Date'], w, rain, r['max_wind_direction_compass']))
    yrs = [y for y in W if len(W[y]) >= 300 and len(Rn.get(y, [])) >= 300]
    aw = [max(W[y]) for y in yrs]; ar = [max(Rn[y]) for y in yrs]
    gw, pw = gumbel(aw); gr, pr = gumbel(ar)
    q = lambda a, p: sorted(a)[int(p * (len(a) - 1))]
    out[k] = {'name': name, 'lat': la, 'lon': lo, 'atoll': atoll, 'from': rows[0]['Date'], 'to': rows[-1]['Date'], 'years': len(yrs),
              'wind_kt': {'return': gw, 'gumbel': [round(pw[0], 2), round(pw[1], 2)], 'record': max(aw), 'dec_p50': q(dec_w, .5), 'dec_p99': q(dec_w, .99)},
              'rain_mm': {'return': gr, 'gumbel': [round(pr[0], 2), round(pr[1], 2)], 'record': max(ar), 'dec_wet_p50': q([x for x in dec_r if x >= 1], .5), 'dec_p99': q(dec_r, .99)},
              'windiest': [[d, w, dr] for d, w, r_, dr in sorted((x for x in days if x[1] is not None), key=lambda x: -x[1])[:5]],
              'wettest': [[d, r_] for d, w, r_, dr in sorted((x for x in days if x[2] is not None), key=lambda x: -x[2])[:5]]}
    print(name, len(yrs), 'yrs | wind kt', gw, 'record', max(aw), '| rain mm', gr, 'record', max(ar))
    print('   windiest', out[k]['windiest'][:3], 'wettest', out[k]['wettest'][:3])
json.dump(out, open(os.path.join(H, '..', 'stations.json'), 'w'), separators=(',', ':'))
