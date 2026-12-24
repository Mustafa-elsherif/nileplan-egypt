"""Hold NASA's weather against the instruments that stand in the fields at Sakha.

Prints, for the same months of 2012 and 2013, the reference evapotranspiration from NASA POWER and
from the station, their ratio, and what the lysimeters say of rice.

    python lab/sakha.py
"""

from __future__ import annotations

import csv
import datetime as dt

import numpy as np

from nileplan import water
from nileplan.places import reference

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


if __name__ == "__main__":
    main()
