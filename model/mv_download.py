"""Download forecasts for the Maldives-wide map into raw/mv/:
 ens_grid_*.json  ECMWF IFS ensemble (51 runs) on a 0.25° grid over the atolls: gust, wind, direction, rain
 ens_p_*.json     ECMWF IFS ensemble sea-level pressure on a 1° grid from 1° S to 9° N, 64–79° E (storm tracking)
 marine_grid.json waves on the same 0.25° grid
 det_grid.json    ECMWF IFS deterministic on the 0.25° grid
All from Open-Meteo (CC BY 4.0), Maldives time, five days from today (or MV_START to MV_END).
Set RAW_DIR to download somewhere other than raw/. Batches already on disk are reused."""
import json, os, time, urllib.request, urllib.parse, sys
import datetime
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(os.environ.get('RAW_DIR') or os.path.join(H, 'raw'), 'mv'); os.makedirs(R, exist_ok=True)
_today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5))).date()   # Maldives date
D0, D1 = os.environ.get('MV_START') or _today.isoformat(), os.environ.get('MV_END') or (_today + datetime.timedelta(days=4)).isoformat()
# Only the 0.25° cells that hold an island (about 80 of 245), and a 1° pressure box around the Maldives,
# to stay well inside Open-Meteo's free daily limit when this runs twice a day.
isl = json.load(open(os.path.join(H, '..', 'mv_islands.json')))['places']
grid = sorted({(round(round(p['lat'] * 4) / 4, 2), round(round(p['lon'] * 4) / 4, 2)) for p in isl})
json.dump(grid, open(os.path.join(R, 'grid.json'), 'w'))
pgrid = [(la, lo) for la in range(-1, 9) for lo in range(67, 79)]
def get(url, params, tries=6):
    q = urllib.parse.urlencode(params)
    for k in range(tries):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url + '?' + q, headers={'User-Agent': 'hulhumale-storm-sim/1.0'}), timeout=300))
        except Exception as e:
            print('retry', k, e, file=sys.stderr); time.sleep(20 * (k + 1))
    raise SystemExit('failed ' + url)
def batch(name, url, pts, n, params):
    out = []
    for j in range(0, len(pts), n):
        f = os.path.join(R, f'{name}_{j // n:02d}.json')
        if os.path.exists(f): out += json.load(open(f)); continue
        b = pts[j:j + n]
        r = get(url, {**params, 'latitude': ','.join(str(p[0]) for p in b), 'longitude': ','.join(str(p[1]) for p in b), 'timezone': 'Indian/Maldives', 'start_date': D0, 'end_date': D1})
        r = r if isinstance(r, list) else [r]; json.dump(r, open(f, 'w')); out += r
        print(name, j, len(pts), file=sys.stderr); time.sleep(4)
    return out
E = 'https://ensemble-api.open-meteo.com/v1/ensemble'
batch('ens_grid', E, grid, 20, {'hourly': 'wind_gusts_10m,wind_speed_10m,wind_direction_10m,precipitation', 'models': 'ecmwf_ifs025', 'wind_speed_unit': 'ms'})
batch('ens_p', E, pgrid, 20, {'hourly': 'pressure_msl', 'models': 'ecmwf_ifs025'})
batch('marine_grid', 'https://marine-api.open-meteo.com/v1/marine', grid, 245, {'hourly': 'wave_height,wave_period,wave_direction'})
batch('det_grid', 'https://api.open-meteo.com/v1/forecast', grid, 245, {'hourly': 'wind_speed_10m,wind_gusts_10m,wind_direction_10m,precipitation,pressure_msl', 'models': 'ecmwf_ifs025', 'wind_speed_unit': 'ms'})
