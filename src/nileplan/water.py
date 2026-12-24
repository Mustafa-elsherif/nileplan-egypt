"""How much water a crop drinks, from the weather and from how green the field is.

Reference evapotranspiration is the FAO-56 Penman-Monteith equation, worked out each day from
NASA POWER's weather. A crop's own use is that number times a coefficient that follows the
crop: open water at first in a rice field, then the plants.
"""

from __future__ import annotations

import datetime as dt
import json
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import numpy as np

POWER = "https://power.larc.nasa.gov/api/temporal/daily/point"
WANTED = ("T2M_MAX", "T2M_MIN", "RH2M", "WS2M", "ALLSKY_SFC_SW_DWN", "PS")
LATS = (30.5, 31.0, 31.5)
LONS = (30.0, 30.625, 31.25, 31.875, 32.5)


def reference(tmax, tmin, rh, wind, sun, pressure, lat, day, height=5.0):
    """FAO-56 reference evapotranspiration, mm a day.

    Temperatures in Celsius, mean relative humidity in percent, wind at 2 m in m/s, sunshine in
    MJ/m2 a day, pressure in kPa, latitude in degrees, day of the year, height in metres."""
    tmax, tmin = np.asarray(tmax, float), np.asarray(tmin, float)
    mean = (tmax + tmin) / 2

    def full(t):
        return 0.6108 * np.exp(17.27 * t / (t + 237.3))

    es = (full(tmax) + full(tmin)) / 2
    ea = np.asarray(rh, float) / 100 * es
    slope = 4098 * full(mean) / (mean + 237.3) ** 2
    gamma = 0.000665 * np.asarray(pressure, float)
    phi, j = np.radians(lat), 2 * np.pi * np.asarray(day, float) / 365
    near = 1 + 0.033 * np.cos(j)
    tilt = 0.409 * np.sin(j - 1.39)
    dusk = np.arccos(-np.tan(phi) * np.tan(tilt))
    top = (24 * 60 / np.pi) * 0.0820 * near
    top = top * (dusk * np.sin(phi) * np.sin(tilt) + np.cos(phi) * np.cos(tilt) * np.sin(dusk))
    clear = np.clip(np.asarray(sun, float) / ((0.75 + 2e-5 * height) * top), 0.3, 1.0)
    warm = 4.903e-9 * ((tmax + 273.16) ** 4 + (tmin + 273.16) ** 4) / 2
    lost = warm * (0.34 - 0.14 * np.sqrt(ea)) * (1.35 * clear - 0.35)
    net = 0.77 * np.asarray(sun, float) - lost
    wind = np.asarray(wind, float)
    return (0.408 * slope * net + gamma * 900 / (mean + 273) * wind * (es - ea)) / (
        slope + gamma * (1 + 0.34 * wind)
    )


@dataclass
class Weather:
    """Reference evapotranspiration at a grid of points, mm for each day."""

    first: dt.date
    et0: np.ndarray  # day, latitude, longitude

    def at(self, lon, lat):
        """For each place, every day, read between the four points around it."""
        lon = np.clip(np.asarray(lon, float), LONS[0], LONS[-1])
        lat = np.clip(np.asarray(lat, float), LATS[0], LATS[-1])
        x = (lon - LONS[0]) / (LONS[1] - LONS[0])
        y = (lat - LATS[0]) / (LATS[1] - LATS[0])
        i = np.minimum(x.astype(int), len(LONS) - 2)
        j = np.minimum(y.astype(int), len(LATS) - 2)
        u, v = x - i, y - j
        e = self.et0
        return (
            e[:, j, i] * (1 - u) * (1 - v)
            + e[:, j, i + 1] * u * (1 - v)
            + e[:, j + 1, i] * (1 - u) * v
            + e[:, j + 1, i + 1] * u * v
        )


def _ask(lat: float, lon: float, first: dt.date, last: dt.date) -> dict:
    url = (
        f"{POWER}?parameters={','.join(WANTED)}&community=AG&latitude={lat}&longitude={lon}"
        f"&start={first:%Y%m%d}&end={last:%Y%m%d}&format=JSON"
    )
    with urllib.request.urlopen(url, timeout=120) as reply:  # noqa: S310 - fixed https
        return json.load(reply)["properties"]["parameter"]


def fetch(first: dt.date, last: dt.date, path: Path) -> Weather:
    """Daily weather at every point, kept in a file. A day NASA has not filled in is left out
    by reading between its neighbours."""
    path = Path(path)
    if not path.exists():
        days = [first + dt.timedelta(i) for i in range((last - first).days + 1)]
        table = np.full((len(WANTED), len(days), len(LATS), len(LONS)), np.nan)
        for a, lat in enumerate(LATS):
            for b, lon in enumerate(LONS):
                got = _ask(lat, lon, first, last)
                for w, name in enumerate(WANTED):
                    v = np.array([got[name].get(f"{d:%Y%m%d}", -999) for d in days], float)
                    v[v <= -900] = np.nan
                    ok = np.isfinite(v)
                    at = np.arange(len(v))
                    table[w, :, a, b] = np.interp(at, at[ok], v[ok])
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(path, table=table.astype(np.float32), first=str(first))
    with np.load(path) as f:
        table, first = f["table"], dt.date.fromisoformat(str(f["first"]))
    day = np.array([(first + dt.timedelta(i)).timetuple().tm_yday for i in range(table.shape[1])])
    lat = np.array(LATS)[None, :, None]
    et0 = reference(*table, lat, day[:, None, None])
    return Weather(first, et0)
