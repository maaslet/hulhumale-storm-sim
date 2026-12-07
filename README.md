# Hulhumalé storm simulator

Hour-by-hour, street-by-street storm wind risk for Hulhumalé, Maldives, for the 8–12 December 2026 north-east monsoon event, plus rain and sea level at the revetment.

**Live page:** https://maaslet.github.io/hulhumale-storm-sim/

## What it does

**Street-level wind map (3D or 2D)**
- Orbitable 3D view (three.js) with every building extruded to its height, the wind field on the ground, satellite imagery and moving particles; or a flat 2D plan.
- A lattice Boltzmann solver (D2Q9, Smagorinsky LES) on a 6 m grid around the 2,389 buildings in OpenStreetMap, run for 16 wind directions (`model/solve.mjs`).
- Quasi-3D source terms so building heights matter:
  - Canopy exchange: air above the roofs mixes down at u_E ≈ 0.1 U (Bentham & Britter 2003) over the local mean building height.
  - Tower downwash: on the windward face of buildings 30 m or taller, faster air from about 0.7 h is pulled down and turned into corner streams.
- Gusts include the turbulence the solver resolves around buildings, not just a speed-up ratio times the forecast gust: street gust = 0.85 U₁₀ (S + 3 √(σ² + (I S)²)).
- Every forecast run (51 ECMWF, 31 GEFS) is pushed through the street model, so the map shows probabilities: median gust, the 1-in-10 worst run, and the chance of gusts over 15 m/s (walking hard) and 20 m/s (people blown over), after Hunt, Poulton & Mumford (1976).

**Forecast check**
- Past-week ECMWF, GFS and ICON forecasts (1–3 days ahead) are scored against 10-minute mean wind at Velana airport (VRMM). The observed/forecast ratio corrects each model (switchable).

**Site, damage and sea**
- 10 m gusts moved to any height and terrain with the ASCE 7 exposure profile; wind pressure q = ½ρV² with ρ from forecast pressure, temperature and humidity.
- Lognormal fragility curves for 8 item types (editable), averaged over all runs.
- Sea level at the east revetment: tide + inverse barometer + reef set-up + depth-limited reef waves + EurOtop 2018 run-up and overtopping.

## Compared with a 2D street-slice model

| | 2D street slice | This model |
|---|---|---|
| Forecast input | One deterministic run at a time | 82 ensemble runs → probabilities |
| Building heights | Drawn only | Control canopy exchange and tower downwash |
| Street gust | Speed-up × forecast gust | Mean speed-up + resolved building turbulence + forecast turbulence |
| Forecast bias | Not checked | Scored against airport observations, corrected |
| Damage | Comfort bands | Fragility curves, rain-weakened tree roots, coastal run-up |

## Limits

Not an official warning; follow the [Maldives Meteorological Service](https://www.meteorology.gov.mv) and NDMA. Still a single pedestrian-level slice: exchange and downwash are parameterised, not resolved in 3D. Most building heights are estimated (160 of 2,389 are tagged). Global models do not resolve thunderstorm downbursts. No street-level wind measurements have been used to check the map.

## Rebuild

```bash
cd model
node prep.mjs            # geometry + height raster from raw/osm_*.json
for d in $(seq 0 22.5 337.5); do node solve.mjs $d 9000; done   # ~7 min per direction
node pack_wind.mjs       # → ../wind.bin, ../wind.json
python3 pack_forecast.py # → ../data.json
```

Serve locally with `python3 -m http.server 8000`.

## Data

- Forecasts: [Open-Meteo](https://open-meteo.com) forecast, ensemble, marine and previous-runs APIs (CC BY 4.0), downloaded 7 December 2026.
- Buildings, roads, coastline: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL.
- Airport observations: VRMM METARs, [NOAA Aviation Weather Center](https://aviationweather.gov).
