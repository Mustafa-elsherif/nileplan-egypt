"""How much water a crop drinks, from the weather and from how green the field is.

Reference evapotranspiration is the FAO-56 Penman-Monteith equation, worked out each day from
NASA POWER's weather. A crop's own use is that number times a coefficient that follows the
crop: open water at first in a rice field, then the plants.

NASA's weather is made for squares of about 50 km that know nothing of irrigation. The instruments
in the fields at Sakha stand in cooler, damper, calmer air, and give a reference 23% lower in the
same months. FIELD is that ratio; `lab/sakha.py` works it out.
"""

from __future__ import annotations

import datetime as dt
import json
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numba import njit, prange

from .grid import CELL, CRS, DELTA, Grid
from .sky import DAYS, GREEN, PERIODS, start

POWER = "https://power.larc.nasa.gov/api/temporal/daily/point"
WANTED = ("T2M_MAX", "T2M_MIN", "RH2M", "WS2M", "ALLSKY_SFC_SW_DWN", "PS")
LATS = (30.5, 31.0, 31.5)
LONS = (30.0, 30.625, 31.25, 31.875, 32.5)
FIELD = 0.77  # reference in the fields at Sakha over the reference from NASA's weather
SOIL, FULL = 0.10, 0.65  # EVI2 of bare soil, and of plants that hide the ground
POND = 1.05  # coefficient of shallow open water, FAO-56 table 12
DAMP = 0.30  # of bare soil watered every week or two, FAO-56 figure 29
RICE = 1.25  # of a closed rice field: lysimeters over station reference at Sakha, July to September
OTHER = 1.20  # of a closed field of maize or cotton, FAO-56 table 12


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


def fetch(first: dt.date, last: dt.date, path: Path, whole: bool = True) -> Weather:
    """Daily weather at every point, kept in a file. A day NASA has not filled in is read between
    its neighbours. NASA runs some days behind: unless `whole`, the season ends where it does."""
    path = Path(path)
    if not path.exists():
        days = [first + dt.timedelta(i) for i in range((last - first).days + 1)]
        table = np.full((len(WANTED), len(days), len(LATS), len(LONS)), np.nan)
        ends = len(days)
        for a, lat in enumerate(LATS):
            for b, lon in enumerate(LONS):
                got = _ask(lat, lon, first, last)
                for w, name in enumerate(WANTED):
                    v = np.array([got[name].get(f"{d:%Y%m%d}", -999) for d in days], float)
                    v[v <= -900] = np.nan
                    ok = np.isfinite(v)
                    at = np.arange(len(v))
                    ends = min(ends, int(at[ok].max()) + 1)
                    table[w, :, a, b] = np.interp(at, at[ok], v[ok])
        if not whole:
            table = table[:, :ends]
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(path, table=table.astype(np.float32), first=str(first))
    with np.load(path) as f:
        table, first = f["table"], dt.date.fromisoformat(str(f["first"]))
    day = np.array([(first + dt.timedelta(i)).timetuple().tm_yday for i in range(table.shape[1])])
    lat = np.array(LATS)[None, :, None]
    et0 = reference(*table, lat, day[:, None, None])
    return Weather(first, et0)


def cell_places(grid: Grid = DELTA) -> tuple[np.ndarray, np.ndarray]:
    """Longitude and latitude of the middle of each square kilometre."""
    from pyproj import Transformer

    rows, cols = grid.cells
    x, y = np.meshgrid(np.arange(cols) * CELL + CELL / 2, np.arange(rows) * CELL + CELL / 2)
    return Transformer.from_crs(CRS, 4326, always_xy=True).transform(*grid.centre(y, x))


def by_period(weather: Weather, year: int, grid: Grid = DELTA) -> np.ndarray:
    """What the reference field drinks in each period in each square kilometre, mm."""
    rows, cols = grid.cells
    daily = weather.at(*cell_places(grid))
    skip = (start(year) - weather.first).days
    daily = daily[skip : skip + PERIODS * DAYS].reshape(PERIODS, DAYS, rows, cols)
    return (FIELD * daily.sum(1)).astype(np.float32)


@njit(cache=True)
def _uses(green, rice, et0, out):
    """Fill `out` with what one square drinks in each period, mm. False if it was hardly seen."""
    periods = len(green)
    seen = np.flatnonzero(green > 0)
    if len(seen) < 5:
        return False
    curve = np.interp(
        np.arange(periods), seen, (green[seen].astype(np.float64) - 1) / 254 * GREEN[1] + GREEN[0]
    )
    top = 8 + np.argmax(curve[8:28])
    planted = dry = periods
    if rice:
        planted = np.argmin(curve[:top])
        dry = top
        while dry < periods and curve[dry] > 0.6 * curve[top]:
            dry += 1
        dry -= 2  # fields are drained about ten days before the harvest
    full = RICE if rice else OTHER
    for k in range(periods):
        cover = min(max((curve[k] - SOIL) / (FULL - SOIL), 0.0), 1.0)
        ground = POND if planted <= k < dry else DAMP
        out[k] = (cover * full + (1 - cover) * ground) * et0[k]
    return True


@njit(parallel=True, cache=True)
def _drunk(green, kind, et0, first_row):
    periods, height, width = green.shape
    total = np.zeros((height, width), np.float32)
    for r in prange(height):
        use = np.zeros(periods)
        for c in range(width):
            if kind[r, c]:
                cell = et0[:, (first_row + r) // CELL, c // CELL]
                if _uses(green[:, r, c].copy(), kind[r, c] == 2, cell, use):
                    total[r, c] = use.sum()
    return total


def drunk(green: np.ndarray, kind: np.ndarray, et0: np.ndarray, first_row: int = 0) -> np.ndarray:
    """What each square drank over the season, mm. `kind` is 2 for rice, 1 for another summer
    crop, 0 for anything else; the rows may be a strip that begins at `first_row`."""
    return _drunk(green, kind, et0, first_row)


def through_season(curves: np.ndarray, rice: np.ndarray, et0: np.ndarray) -> np.ndarray:
    """For squares given one a line, what each drank in each period, mm. `et0` has a line for
    each square too."""
    out = np.zeros(curves.shape)
    for i in range(len(curves)):
        _uses(curves[i], bool(rice[i]), et0[i].astype(np.float64), out[i])
    return out
