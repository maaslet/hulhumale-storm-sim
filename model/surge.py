"""Rough storm-surge estimate for Maldives islands: how far the sea at the reef edge rises above the tide.

Steep-sided atolls have almost no shelf, so the wind cannot pile up much water offshore. What raises the
sea at the shore is: (1) low pressure (inverse barometer, 1 cm per hPa); (2) storm waves breaking on the reef,
which pile water up behind them (wave set-up, about 0.15 x the offshore wave height, as on the Hulhumalé page);
(3) wind blowing across a lagoon (wind set-up). Rise = (1) + the larger of (2) and (3).

The storm itself follows each ensemble run's tracked centre (see mv_pack.py), but its strength comes from the
official forecast in storm_config.json (vmax_kmh, rmax_km), because 25 km global models make the core too weak.
Each run's own deepening scales that strength between 0.6 and 1.3 times, so the runs keep some intensity spread.
  Pressure and wind: Holland (1980), B = 1.4: deficit(r) = dp (1 - exp(-(Rm/r)^B)),
    V(r)^2 = (B dp / rho) (Rm/r)^B exp(-(Rm/r)^B), with dp = rho e Vmax^2 / B.
  Storm waves: Young (1988) equivalent fetch and the JONSWAP fetch law, Hs_max = 0.0016 Vmax sqrt(F/g);
    away from the core Hs falls as (V(r)/Vmax)^1.5. The single-run marine forecast is used where it is higher.
  Lagoon wind set-up: Cd rho_a U^2 F / (rho_w g h), with a typical atoll lagoon (F = 20 km, h = 40 m).
Not included: the tide itself, wave run-up on the beach, local reef and lagoon shape, which side of an island
faces the waves. Treat the numbers as a guide to which islands are most at risk, not exact water levels."""
import math

RHO_A, RHO_W, G, B = 1.15, 1025.0, 9.81, 1.4
P_ENV = 1008.0          # hPa, typical surrounding pressure in December


def hav(a, b, c, d):
    p1, p2 = math.radians(a), math.radians(c); dl = math.radians(d - b); dp = p2 - p1
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(h))


def hourly(track, n):
    """Interpolate a 3-hourly track [[i, lat, lon, p], ...] to every hour; None where the run has no centre."""
    out = [None] * n
    for a, b in zip(track, track[1:]):
        for i in range(a[0], b[0] + 1):
            f = (i - a[0]) / max(1, b[0] - a[0])
            if 0 <= i < n:
                out[i] = (a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f, a[3] + (b[3] - a[3]) * f,
                          hav(a[1], a[2], b[1], b[2]) * 1000 / max(1, (b[0] - a[0]) * 3600))   # forward speed m/s
    if len(track) == 1 and 0 <= track[0][0] < n:
        t = track[0]; out[t[0]] = (t[1], t[2], t[3], 4.0)
    return out


def run_fields(tracks, n, cfg):
    """Per run: hourly (lat, lon, dp hPa, vmax m/s, rmax km, hs_max m) or None."""
    vmax0 = cfg.get('vmax_kmh', 120) / 3.6; rmax = cfg.get('rmax_km', 35)
    peaks = sorted(P_ENV - min(p[3] for p in t) for t in tracks if t)
    ref = peaks[len(peaks) // 2] if peaks else 1
    runs = []
    for t in tracks:
        h = hourly(t, n) if t else [None] * n; r = []
        for x in h:
            if x is None: r.append(None); continue
            la, lo, p, vfm = x
            k = min(1.3, max(0.6, (P_ENV - p) / ref)) if ref > 0 else 1
            vmax = vmax0 * math.sqrt(k)
            dp = RHO_A * math.e * vmax ** 2 / B / 100          # hPa
            rp = 22.5e3 * math.log10(rmax * 1000) - 70.8e3      # Young (1988) R'
            feq = rp * (-2.175e-3 * vmax ** 2 + 1.506e-2 * vmax * vfm - 1.223e-1 * vfm ** 2 + 2.190e-1 * vmax + 6.737e-1 * vfm + 7.980e-1)
            hs0 = 0.0016 * vmax * math.sqrt(max(feq, 1e4) / G)
            r.append((la, lo, dp, vmax, rmax, hs0))
        runs.append(r)
    return runs


def rise(runs, lat, lon, hs_marine, n):
    """Per run, hourly sea rise above the tide (m) at a point. hs_marine: list of single-run wave heights (m)."""
    out = []
    for r in runs:
        row = []
        for i in range(n):
            hm = hs_marine[i] if i < len(hs_marine) else 0
            x = r[i]
            if x is None:
                row.append(0.15 * hm); continue
            la, lo, dp, vmax, rmax, hs0 = x
            d = max(hav(lat, lon, la, lo), 1.0); s = (rmax / d) ** B
            ib = dp * (1 - math.exp(-s)) / 100                       # m
            v = math.sqrt(max(0.0, B * dp * 100 / RHO_A * s * math.exp(-s)))
            hs = max(hm, hs0 * (min(1.0, v / vmax)) ** 1.5)
            wave = 0.15 * hs
            wind = 2.5e-3 * RHO_A * v * v * 20e3 / (RHO_W * G * 40)
            row.append(ib + max(wave, wind))
        out.append(row)
    return out
