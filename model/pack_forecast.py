"""Pack Open-Meteo forecasts, ensembles, marine data and a forecast check against Velana airport (VRMM)
METARs into ../data.json.  Raw inputs live in raw/ (see README for the download URLs)."""
import json, os, statistics as S
import datetime
H = os.path.dirname(os.path.abspath(__file__))
RAW = os.environ.get('RAW_DIR') or os.path.join(H, 'raw')
rd = lambda f: json.load(open(os.path.join(RAW, f)))
f, m, e = rd('fc2.json'), rd('marine2.json'), rd('ens2.json')
r = lambda a, n=1: [None if x is None else round(x, n) for x in a]
Hh = f['hourly']
out = {'time': Hh['time'], 'generated': datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5))).strftime('%Y-%m-%dT%H:%M'), 'lat': 4.2115, 'lon': 73.54, 'det': {}}
for mod, key in [('ecmwf_ifs025', 'ECMWF IFS'), ('gfs_seamless', 'GFS'), ('icon_seamless', 'ICON')]:
    out['det'][key] = {v: r(Hh[v + '_' + mod]) for v in ['wind_speed_10m', 'wind_gusts_10m', 'wind_direction_10m', 'precipitation', 'pressure_msl', 'cape', 'temperature_2m', 'relative_humidity_2m', 'cloud_cover']}
M = m['hourly']
out['marine'] = {k: r(M[k], 2) for k in ['wave_height', 'wave_period', 'wave_direction', 'swell_wave_height', 'swell_wave_period', 'sea_level_height_msl']}
E = e['hourly']
def mem(var, model):
    return [r(E[k], 0 if var == 'wind_direction_10m' else 1) for k in E if k.startswith(var + '_') and model in k and any(x is not None for x in E[k])]
out['ens'] = {'ecmwf_gust': mem('wind_gusts_10m', 'ecmwf'), 'ecmwf_wind': mem('wind_speed_10m', 'ecmwf'), 'ecmwf_dir': mem('wind_direction_10m', 'ecmwf'),
              'ecmwf_rain': mem('precipitation', 'ecmwf'), 'gefs_wind': mem('wind_speed_10m', 'gefs'), 'gefs_dir': mem('wind_direction_10m', 'gefs'), 'gefs_rain': mem('precipitation', 'gefs')}
assert len(out['ens']['ecmwf_dir']) == len(out['ens']['ecmwf_wind']) and len(out['ens']['gefs_dir']) == len(out['ens']['gefs_wind'])

# Forecast check: previous-day runs vs observed 10-min mean wind at Velana airport.
met = rd('metar.json')
obs = {x['reportTime'][:13]: x['wspd'] for x in met if x.get('wspd') is not None}
ver = {}
for fn, name in [('prevE.json', 'ECMWF IFS'), ('prevG.json', 'GFS'), ('prevI.json', 'ICON')]:
    d = rd(fn)['hourly']; rows = []
    for lead in (1, 2, 3):
        k = f'wind_speed_10m_previous_day{lead}'
        p = [(obs[t[:13]], v) for t, v in zip(d['time'], d[k]) if t[:13] in obs and v is not None]
        o = [a for a, _ in p]; fc = [b for _, b in p]
        rows.append({'lead': lead, 'n': len(p), 'bias_kn': round(S.mean(b - a for a, b in p), 2),
                     'rmse_kn': round(S.mean((b - a) ** 2 for a, b in p) ** .5, 2), 'ratio': round(sum(o) / sum(fc), 3), 'corr': round(S.correlation(o, fc), 2)})
    ver[name] = {'leads': rows, 'factor': round(S.mean(x['ratio'] for x in rows), 3)}
times = sorted(obs)
out['verify'] = {'station': 'VRMM Velana International Airport, Hulhulé', 'from': times[0], 'to': times[-1], 'obs_mean_kn': round(S.mean(obs.values()), 1), 'models': ver}
json.dump(out, open(os.path.join(H, '..', 'data.json'), 'w'), separators=(',', ':'))
print(json.dumps(out['verify'], indent=1)); print(os.path.getsize(os.path.join(H, '..', 'data.json')))
