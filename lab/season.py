"""Build one season from the first picture to the files in reference/.

About 60 GB pass through on the way, 7 GB stay in data/, and it takes under an hour on two cores.

    python lab/season.py 2026
"""

from __future__ import annotations

import csv
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np

from nileplan import measure, places, rice, sky, water

ROOT = Path(__file__).resolve().parents[1]


def main(year: int) -> None:
    kept = ROOT / f"data/{year}"
    list_ = ROOT / f"reference/scenes_{year}.json"
    if not list_.exists():
        chosen = sky.choose(sky.scenes(year), year)
        list_.write_text(json.dumps(chosen, indent=1) + "\n")
    sky.season(json.loads(list_.read_text()), kept)
    zones = places.zones(places.reference("governorates.geojson"))
    np.save(ROOT / "data/zones.npy", zones)
    days = dt.date(year, 5, 1), dt.date(year, 10, 31)
    et0 = water.by_period(water.fetch(*days, ROOT / f"data/weather_{year}.npz"), year)
    green = np.load(kept / "green.npy", mmap_mode="r")
    wet = np.load(kept / "wet.npy", mmap_mode="r")
    cells, tally = measure.season(green, wet, zones, et0)
    save(cells, tally, year)


def save(cells: measure.Cells, tally: np.ndarray, year: int) -> None:
    cells.save(ROOT / f"reference/cells_{year}.npz")
    with open(ROOT / f"reference/count_{year}.csv", "w", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(["code", "stratum", "rice", "feddans"])
        for i, p in enumerate(places.DELTA_PARTS, 1):
            for s in range(rice.STRATA):
                for called in (0, 1):
                    if tally[i, s, called]:
                        out.writerow([p.code, s, called, round(tally[i, s, called], 1)])


if __name__ == "__main__":
    main(int(sys.argv[1]))
