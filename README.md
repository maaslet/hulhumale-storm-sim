# Hulhumalé storm simulator

Hour-by-hour storm wind, rain and sea-level risk for Hulhumalé, Maldives, for the 8–12 December 2026 north-east monsoon event.

**Live page:** https://maaslet.github.io/hulhumale-storm-sim/

## What it does

- Uses ECMWF, GFS and ICON hourly forecasts, plus 51 ECMWF and 31 NOAA GEFS ensemble runs, so results are probabilities, not a single guess.
- Adjusts 10 m model gusts to any height and terrain with the ASCE 7 exposure profile.
- Converts gusts to wind pressure (q = ½ρV²), with air density from forecast pressure, temperature and humidity.
- Estimates damage chances with lognormal fragility curves for 8 item types (editable), averaged over all ensemble runs.
- Estimates sea level at the east revetment: tide + inverse barometer + reef set-up + depth-limited reef waves + EurOtop 2018 run-up and overtopping.

## Limits

Not an official warning; follow the [Maldives Meteorological Service](https://www.meteorology.gov.mv) and NDMA. Global models do not resolve thunderstorm downbursts. Damage thresholds are indicative literature values, not calibrated to local buildings.

## Data

Forecasts from [Open-Meteo](https://open-meteo.com) (CC BY 4.0), downloaded 7 December 2026 for 4.21° N, 73.54° E.

## Run locally

```bash
python3 -m http.server 8000
```

Then open http://localhost:8000.
