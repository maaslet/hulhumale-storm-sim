# Hulhumalé storm simulator

Hour-by-hour, street-by-street storm wind risk for Hulhumalé, Maldives, with the forecast refreshed several times a day; built for Cyclone Kaani (named by IMD), forecast to cross the central atolls on 11 December 2026, plus rain, sea level at the revetment and expected impacts.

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

**Expected impacts**
- A hazard-by-day table in the style of impact-based warnings (UK Met Office, WMO): each square takes the most serious of three impact tiers and how many forecast runs reach it (under 10% unlikely, 10–30% possible, 30–60% likely, over 60% very likely), giving Low, Be aware, Be prepared or Take action.
- Tiers, per run, on the worst hour of each day:
  - People outdoors: 10 m open gust 15 / 20 / 28 m/s (walking hard, people blown over, dangerous).
  - Trees, sites and roofs: the gust that gives the median damage for palm fronds, tree limbs and light metal roofs in the fragility table.
  - Rain: daily total 30 / 75 / 150 mm.
  - Sea and east coast: run-up 0.1 m over the crest or offshore waves 2 m; overtopping 1 and 10 L/s per metre (EurOtop 2018 limits for people and for roads).
  - Boats and ferries: offshore waves 1.5 / 2 / 3 m.
  - Flights at Velana: gust crosswind on runway 18/36 of 25 / 35 / 45 kn.
- Sea and boat squares come from a single marine run, so they can reach Be prepared but not Take action.
- Storm context (track, closest pass, chance of gale) from this site's own tracking of the storm centre in the ECMWF ensemble, MSRO's experimental [storm guidance](https://storm.msro.mv/#i-hulhumale) and the IMD advisory.

**Forecast check**
- Past-week ECMWF, GFS and ICON forecasts (1–3 days ahead) are scored against 10-minute mean wind at Velana airport (VRMM). The observed/forecast ratio corrects each model (switchable).

**Site, damage and sea**
- 10 m gusts moved to any height and terrain with the ASCE 7 exposure profile; wind pressure q = ½ρV² with ρ from forecast pressure, temperature and humidity.
- Lognormal fragility curves for 8 item types (editable), averaged over all runs.
- Sea level at the east revetment: tide + inverse barometer + reef set-up + depth-limited reef waves + EurOtop 2018 run-up and overtopping.

## Maldives-wide storm map (`maldives.html`)

- Every island from the [Maldives Land and Survey Authority island layer](https://services7.arcgis.com/yvCbn3q8PPtPLZIM/arcgis/rest/services/island_20240509/FeatureServer) (May 2024): outlines for all 1,560, and 189 residential, 258 resort and 65 industrial or institutional islands as places. Resort brand names are matched from OpenStreetMap and Wikidata.
- The 51-run ECMWF IFS ensemble on a 0.25° grid over the atoll chain, hourly for the next five days: chance of gale-force sustained wind, likely and 1-in-10 gusts, chance of 72 km/h gusts, rain, and waves from one marine run.
- Storm tracks: in every run, every 3 h, the sea-level pressure minimum on a 1° grid from 1° S to 9° N, 64–79° E, after removing the area's median pressure (the daily pressure tide). It is refined by a parabolic fit and kept if it is at least 2 hPa below its surroundings and within 350 km of the last position. Each island gets the share of runs whose centre passes within 100 and 200 km.
- Storm surge (rough, `model/surge.py`): for each run and island, the sea's rise above the tide at the reef edge from low pressure (1 cm/hPa), storm waves breaking on the reef (wave set-up ≈ 0.15 Hs) and wind across the lagoon. The centre follows each run's track; the storm's strength is set from the official forecast in `model/storm_config.json` (Holland 1980 wind and pressure, Young 1988 storm waves). A direct hit gives about 1.4–1.7 m, the low end of IMD's 1.5–2.5 m. Adds a Coastal flooding hazard (0.5 / 1 / 1.5 m) to the impact levels.
- Impact level per island and day, with the same matrix as the Hulhumalé page: wind (day's highest gust in a run ≥ 15 / 20 / 28 m/s), rain (day's total ≥ 30 / 75 / 150 mm), sea (offshore waves ≥ 2.5 / 3.5 / 4.5 m, single run).
- Optional station comparison: if `stations.json` is present, the forecast at five Maldives Meteorological Service stations is set against Gumbel return levels fitted to each station's yearly maxima (`model/stations.py`). The daily station records themselves are not in this repository.

Rebuild: `python3 model/mv_islands.py`, `python3 model/mv_download.py`, `python3 model/mv_pack.py`.

## Automatic updates

`.github/workflows/update.yml` runs `model/update.py` twice a day (09:10 and 21:10 UTC, after the 00 and 12 UTC ECMWF runs reach Open-Meteo), on every push to `main`, and on demand. It downloads the latest forecasts into a temporary folder, rebuilds `data.json`, `mv.json` and `storm.json`, and publishes the site with GitHub Pages from Actions, so fresh data is deployed without growing the repository history. Dates roll with today's Maldives date. If a download fails, nothing is published and the site keeps the last good data.

To stay inside Open-Meteo's free daily limit, the map downloads only the 0.25° cells that hold an island and a 1° pressure box (1° S–8° N, 67–78° E) for storm tracking. The storm's name comes from `model/storm_config.json`; after its `valid_until` date the pages call any tracked system a tropical low.

Run it by hand with `python3 model/update.py`.

**From a Mac (more reliable).** GitHub's shared machines are often refused by Open-Meteo, so the main refresh runs on a Mac: `scripts/mac_update.sh` runs the update in a separate clone at `~/.hulhumale-storm-sim`, commits the three data files with `[data]` in the message and pushes; the workflow then publishes without downloading again. Install with `cp scripts/mv.hulhumale.update.plist ~/Library/LaunchAgents/ && launchctl load ~/Library/LaunchAgents/mv.hulhumale.update.plist` (runs at 02:10, 05:30 and 14:10 Mac time; 05:30 is just after Open-Meteo's daily allowance resets at 00 UTC; and on wake if the Mac was asleep). Log: `~/Library/Logs/hulhumale-update.log`.

## Compared with a 2D street-slice model

| | 2D street slice | This model |
|---|---|---|
| Forecast input | One deterministic run at a time | 82 ensemble runs → probabilities |
| Building heights | Drawn only | Control canopy exchange and tower downwash |
| Street gust | Speed-up × forecast gust | Mean speed-up + resolved building turbulence + forecast turbulence |
| Forecast bias | Not checked | Scored against airport observations, corrected |
| Damage | Comfort bands | Fragility curves, rain-weakened tree roots, coastal run-up |

## Limits

Not an official warning. Global ensembles at about 25 km smooth the storm core, and a track shift north would raise winds sharply (MSRO: 15% chance the centre passes within 100 km). Impact tiers are rules of thumb, not local damage records; follow the [Maldives Meteorological Service](https://www.meteorology.gov.mv) and NDMA. Still a single pedestrian-level slice: exchange and downwash are parameterised, not resolved in 3D. Most building heights are estimated (160 of 2,389 are tagged). Global models do not resolve thunderstorm downbursts. No street-level wind measurements have been used to check the map.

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

- Forecasts: [Open-Meteo](https://open-meteo.com) forecast, ensemble, marine and previous-runs APIs (CC BY 4.0), downloaded 9 December 2026 (the 7 December inputs are in the git history).
- Buildings, roads, coastline: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL.
- Islands: Maldives Land and Survey Authority island layer, 2024-05-09; resort names from OpenStreetMap (ODbL) and Wikidata (CC0).
- Airport observations: VRMM METARs, [NOAA Aviation Weather Center](https://aviationweather.gov).
