"""Refresh every forecast on the site: download the latest data into a fresh folder, then rebuild
../data.json (Hulhumalé page), ../mv.json and ../storm.json (Maldives map).
Dates roll with today's Maldives date: the Hulhumalé page covers yesterday to 3 days ahead, the map
today to 4 days ahead.  The street wind solver output (wind.bin) does not depend on the date and is not rebuilt.
Run: python3 model/update.py   (uses only the Python standard library; GitHub Actions runs it on a schedule)."""
import datetime, json, os, subprocess, sys, tempfile, time, urllib.request, urllib.parse
H = os.path.dirname(os.path.abspath(__file__))
raw = os.environ.get('RAW_DIR') or tempfile.mkdtemp(prefix='hulsim_')
os.makedirs(raw, exist_ok=True)
today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5))).date()
d0, d1 = today - datetime.timedelta(days=1), today + datetime.timedelta(days=3)
UA = {'User-Agent': 'hulhumale-storm-sim/1.0 (+https://github.com/maaslet/hulhumale-storm-sim)'}

def get(name, url, params=None, tries=5):
    q = url + ('?' + urllib.parse.urlencode(params) if params else '')
    for k in range(tries):
        try:
            data = urllib.request.urlopen(urllib.request.Request(q, headers=UA), timeout=180).read()
            json.loads(data); open(os.path.join(raw, name), 'wb').write(data); print('got', name, len(data)); return
        except Exception as e:
            print('retry', name, k, e, file=sys.stderr); time.sleep(15 * (k + 1))
    raise SystemExit('could not download ' + name)

span = {'timezone': 'Indian/Maldives', 'start_date': d0.isoformat(), 'end_date': d1.isoformat()}
get('fc2.json', 'https://api.open-meteo.com/v1/forecast', {'latitude': 4.2115, 'longitude': 73.54, 'models': 'ecmwf_ifs025,gfs_seamless,icon_seamless', 'wind_speed_unit': 'ms',
    'hourly': 'wind_speed_10m,wind_gusts_10m,wind_direction_10m,precipitation,precipitation_probability,pressure_msl,cape,temperature_2m,relative_humidity_2m,cloud_cover', **span})
get('ens2.json', 'https://ensemble-api.open-meteo.com/v1/ensemble', {'latitude': 4.2115, 'longitude': 73.54, 'models': 'ecmwf_ifs025,gfs025', 'wind_speed_unit': 'ms',
    'hourly': 'wind_speed_10m,wind_gusts_10m,wind_direction_10m,precipitation', **span})
get('marine2.json', 'https://marine-api.open-meteo.com/v1/marine', {'latitude': 4.2115, 'longitude': 73.56,
    'hourly': 'wave_height,wave_period,wave_direction,swell_wave_height,swell_wave_period,sea_level_height_msl', **span})
prev = {'latitude': 4.1918, 'longitude': 73.529, 'past_days': 7, 'forecast_days': 1, 'timezone': 'GMT', 'wind_speed_unit': 'kn',
        'hourly': 'wind_speed_10m_previous_day1,wind_speed_10m_previous_day2,wind_speed_10m_previous_day3'}
for f, m in (('prevE.json', 'ecmwf_ifs025'), ('prevG.json', 'gfs_seamless'), ('prevI.json', 'icon_seamless')):
    get(f, 'https://previous-runs-api.open-meteo.com/v1/forecast', {**prev, 'models': m})
get('metar.json', 'https://aviationweather.gov/api/data/metar', {'ids': 'VRMM', 'hours': 168, 'format': 'json'})

env = {**os.environ, 'RAW_DIR': raw}
for script in ('pack_forecast.py', 'mv_download.py', 'mv_pack.py'):
    print('==', script, flush=True)
    subprocess.run([sys.executable, os.path.join(H, script)], env=env, check=True)
print('updated', datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='minutes'), 'raw in', raw)
