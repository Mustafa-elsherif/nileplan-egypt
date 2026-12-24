"""Hold NASA's weather against the instruments that stand in the fields at Sakha.

Prints, for the same months of 2012 and 2013, the reference evapotranspiration from NASA POWER and
from the station, their ratio, and what the lysimeters say of rice. Once a season has been built, it
also prints what the satellite makes of the rice fields within ten kilometres of the station.

    python lab/sakha.py
"""

from __future__ import annotations

import csv
import datetime as dt
from pathlib import Path

import numpy as np
from pyproj import Transformer

from nileplan import rice, sky, water
from nileplan.grid import CELL, CRS, DELTA, STEP
from nileplan.places import reference

ROOT = Path(__file__).resolve().parents[1]

LAT, LON, YEARS = 31.07, 30.95, (2012, 2013)


def main() -> None:
    lines = [x for x in reference("sakha_station.csv").read_text().splitlines() if x[0] != "#"]
    rows = list(csv.DictReader(lines))
    ours = {int(r["month"]): [] for r in rows}
    for year in YEARS:
        first, last = dt.date(year, 7, 1), dt.date(year, 10, 31)
        got = water._ask(LAT, LON, first, last)
        days = [first + dt.timedelta(i) for i in range((last - first).days + 1)]
        table = np.array([[got[n][f"{d:%Y%m%d}"] for d in days] for n in water.WANTED], float)
        table[table < -900] = np.nan
        et0 = water.reference(*table, LAT, np.array([d.timetuple().tm_yday for d in days]))
        month = np.array([d.month for d in days])
        for m in ours:
            ours[m].append(np.nanmean(et0[month == m]))
    field, plant = [], []
    print("month  NASA  station  ratio  rice / station")
    for r in rows:
        m, station = int(r["month"]), float(r["et0_station"])
        rice = np.mean([float(r[k]) for k in r if k.startswith("rice")])
        nasa = float(np.mean(ours[m]))
        field.append(station / nasa)
        plant.append(rice / station)
        print(f"{m:5} {nasa:5.2f} {station:8.1f} {field[-1]:6.2f} {plant[-1]:10.2f}")
    print(f"mean ratio {np.mean(field):.3f}; rice, July to September {np.mean(plant[:3]):.2f}")
    if (ROOT / "data/2026/green.npy").exists():
        around(rows)


def around(rows: list[dict]) -> None:
    """What the rice fields near the station drank in 2026, month by month."""
    x, y = Transformer.from_crs(4326, CRS, always_xy=True).transform(LON, LAT)
    r, c, reach = int((DELTA.top - y) / STEP), int((x - DELTA.left) / STEP), 10_000 // STEP
    part = slice(r - reach, r + reach), slice(c - reach, c + reach)
    green, wet = (
        np.stack([layer[part] for layer in np.load(ROOT / f"data/2026/{n}.npy", mmap_mode="r")])
        for n in ("green", "wet")
    )
    sure = rice.strata(*rice.signs(green, wet)) == rice.SURE
    kept = water.fetch(dt.date(2026, 5, 1), dt.date(2026, 10, 31), ROOT / "data/weather_2026.npz")
    et0 = water.by_period(kept, 2026)[:, r // CELL, c // CELL]
    curves = green[:, sure].T
    mm = water.through_season(curves, np.ones(len(curves), bool), np.tile(et0, (len(curves), 1)))
    day = mm.mean(0) / sky.DAYS
    month = np.array([sky.first_day(2026, k).month for k in range(sky.PERIODS)])
    print(f"\nmonth  {len(curves):,} rice squares in 2026  lysimeters in 2012 and 2013, mm a day")
    for x in rows:
        m = int(x["month"])
        measured = np.mean([float(x[k]) for k in x if k.startswith("rice")])
        print(f"{m:5} {day[month == m].mean():20.1f} {measured:20.1f}")
    print(f"season, 1 May to 17 October: {mm.sum(1).mean():.0f} mm")


if __name__ == "__main__":
    main()
