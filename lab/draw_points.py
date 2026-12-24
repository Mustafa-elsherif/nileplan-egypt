"""Draw random squares to be read by eye, and one sheet of pictures for every ten.

The squares come from the strata of the flood sign, more from the kind the sign cannot settle. A
second, smaller draw comes from the thinly grown squares alone. The sheets do not say which stratum
a square came from, so the reader cannot lean on it.

    python lab/draw_points.py ZONES.npy OUT_FOLDER
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import cv2
import numpy as np
from pyproj import Transformer

from nileplan import rice, sky
from nileplan.grid import CRS, DELTA

FIRST = {rice.SURE: 60, rice.MAYBE: 160, rice.OTHER: 60, rice.THIN: 20}  # thin or never green
SECOND = {rice.THIN: 40}
SHOWN = [2, 5, 7, 9, 11, 13, 15, 18, 22, 26]  # the periods drawn as pictures
AROUND, CHIP, CURVE, PER = 10, 104, 380, 10


def draw(strata: np.ndarray, inside: np.ndarray, want: dict[int, int], seed: int) -> list[tuple]:
    """Random squares of each stratum, shuffled: row, column, stratum."""
    rng = np.random.default_rng(seed)
    out = []
    for kind, n in want.items():
        at = np.flatnonzero((inside & (strata == kind)).ravel())
        for i in rng.choice(at, n, replace=False):
            r, c = int(i) // DELTA.width, int(i) % DELTA.width
            out.append((r, c, int(strata[r, c])))
    return [out[i] for i in rng.permutation(len(out))]


def _chip(green, wet, r, c, k):
    r0, r1 = max(r - AROUND, 0), min(r + AROUND + 1, DELTA.height)
    c0, c1 = max(c - AROUND, 0), min(c + AROUND + 1, DELTA.width)
    a = sky.unpack(np.array(green[k, r0:r1, c0:c1]), sky.GREEN)
    b = sky.unpack(np.array(wet[k, r0:r1, c0:c1]), sky.WET)
    im = np.dstack([(b + 0.3) / 0.9, a / 0.8, (b - a + 0.1) / 0.5])
    im = (np.nan_to_num(np.clip(im, 0, 1)) * 255).astype(np.uint8)
    im = cv2.resize(im, (CHIP, CHIP), interpolation=cv2.INTER_NEAREST)
    step = CHIP / (2 * AROUND + 1)
    p = int(AROUND * step)
    cv2.rectangle(im, (p - 2, p - 2), (int(p + step) + 2, int(p + step) + 2), (255,) * 3, 1)
    return im


def _curve(green, wet, r, c):
    im = np.full((CHIP, CURVE, 3), 255, np.uint8)
    last = green.shape[0] - 1

    def y(v):
        return int(CHIP - 8 - (v + 0.2) / 1.0 * (CHIP - 14))

    def x(k):
        return int(12 + k * (CURVE - 24) / last)

    cv2.rectangle(im, (x(rice.FLOOD[0]), 0), (x(rice.FLOOD[1] - 1), CHIP), (235, 245, 255), -1)
    cv2.line(im, (0, y(0)), (CURVE, y(0)), (200,) * 3, 1)
    for table, scale, ink in ((green, sky.GREEN, (40, 150, 40)), (wet, sky.WET, (200, 60, 20))):
        v = sky.unpack(np.array(table[:, r, c]), scale)
        at = [(x(k), y(t)) for k, t in enumerate(v) if np.isfinite(t)]
        for p, q in zip(at, at[1:], strict=False):
            cv2.line(im, p, q, ink, 2)
        for p in at:
            cv2.circle(im, p, 2, ink, -1)
    return im


def sheets(rows: list[tuple], green, wet, folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    gap = np.full((CHIP, 3, 3), 255, np.uint8)
    for q in range(0, len(rows), PER):
        lines = []
        for i, (r, c, *_) in enumerate(rows[q : q + PER], q + 1):
            name = np.full((CHIP, 44, 3), 255, np.uint8)
            cv2.putText(name, str(i), (2, 58), 0, 0.6, (0, 0, 0), 2)
            parts = [name]
            for k in SHOWN:
                parts += [_chip(green, wet, r, c, k), gap]
            lines.append(np.hstack([*parts, _curve(green, wet, r, c)]))
            lines.append(np.full((4, lines[-1].shape[1], 3), 255, np.uint8))
        head = np.full((22, lines[0].shape[1], 3), 255, np.uint8)
        for j, k in enumerate(SHOWN):
            day = sky.first_day(2026, k)
            at = (44 + j * (CHIP + 3) + 20, 16)
            cv2.putText(head, f"{day:%d %b}", at, 0, 0.5, (0, 0, 0), 1)
        cv2.imwrite(str(folder / f"{q // PER + 1:02d}.png"), np.vstack([head, *lines]))


def main(zones: str, out: str) -> None:
    folder = Path(__file__).resolve().parents[1] / "data" / "2026"
    green = np.load(folder / "green.npy", mmap_mode="r")
    wet = np.load(folder / "wet.npy", mmap_mode="r")
    kinds = rice.strata(*rice.signs(green, wet))
    inside = np.load(zones) > 0
    rows = [
        (r, c, int(kinds[r, c]))
        for r, c, _ in draw(np.minimum(kinds, rice.THIN), inside, FIRST, 2027)
    ] + draw(kinds, inside, SECOND, 2028)
    to = Transformer.from_crs(CRS, 4326, always_xy=True)
    with open(Path(out) / "points.csv", "w", newline="") as f:
        table = csv.writer(f)
        table.writerow(["id", "row", "col", "lon", "lat", "stratum"])
        for i, (r, c, kind) in enumerate(rows, 1):
            lon, lat = to.transform(*DELTA.centre(r, c))
            table.writerow([i, r, c, round(lon, 5), round(lat, 5), kind])
    sheets(rows, green, wet, Path(out) / "sheets")


if __name__ == "__main__":
    main(*sys.argv[1:])
