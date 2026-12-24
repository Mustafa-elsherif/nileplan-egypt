"""Join what the eye read on each sheet with the season's curve of the square, and drop the place.

The file kept in the repository says what each square looked like and how it was read, not where it
is: some of them are fields planted without a licence.

    python lab/readings.py LAB_FOLDER
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np

from nileplan.sky import PERIODS

ROOT = Path(__file__).resolve().parents[1]


def main(lab: str) -> None:
    with open(Path(lab) / "read.csv") as f:
        rows = list(csv.DictReader(f))
    r = np.array([int(x["row"]) for x in rows])
    c = np.array([int(x["col"]) for x in rows])
    curves = []
    for name in ("green", "wet"):
        stack = np.load(ROOT / f"data/2026/{name}.npy", mmap_mode="r")
        curves.append(np.stack([stack[k][r, c] for k in range(PERIODS)], 1))
    with open(ROOT / "reference/readings_2026.csv", "w", newline="") as f:
        f.write("# Random 20 m squares of the Delta, read by eye from the season's pictures.\n")
        f.write("# rice: 1 or 0. sure: 0 where the reader hesitated. green and wet: one byte for\n")
        f.write(
            "# each five days from 1 May 2026, in hexadecimal; sky.py says how to unpack them.\n"
        )
        out = csv.writer(f, lineterminator="\n")
        out.writerow(["id", "stratum", "rice", "sure", "green", "wet"])
        for x, g, w in zip(rows, *curves, strict=True):
            out.writerow(
                [x["id"], x["stratum"], x["rice"], x["sure"], *(b.tobytes().hex() for b in (g, w))]
            )


if __name__ == "__main__":
    main(sys.argv[1])
