"""Draw the Delta every five days for the page, and follow the water that its rice drinks.

python lab/film.py
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import cv2
import numpy as np

from nileplan import report, rice, sky, water
from nileplan.grid import CELL, DELTA, FEDDAN
from nileplan.water import FULL, SOIL

ROOT = Path(__file__).resolve().parents[1]
YEAR, WIDE, FOLLOWED = 2026, 1000, 40_000  # year, pixels across, rice squares followed
SOIL_INK, WATER_INK, PLANT_INK, SEA_INK = (
    np.array(c, np.float32) for c in ((206, 184, 144), (28, 126, 150), (42, 108, 56), (13, 38, 46))
)


def shrink(stack: np.ndarray, k: int, scale) -> tuple[np.ndarray, np.ndarray]:
    """The mean over each pixel of what was seen, and how much of it was seen."""
    b = np.array(stack[k])
    size = (WIDE, WIDE * DELTA.height // DELTA.width)
    seen = cv2.resize((b > 0).astype(np.float32), size, interpolation=cv2.INTER_AREA)
    v = np.nan_to_num(sky.unpack(b, scale)).astype(np.float32)
    return cv2.resize(v, size, interpolation=cv2.INTER_AREA) / np.maximum(seen, 1e-6), seen


def nearest_view(seen: np.ndarray) -> np.ndarray:
    """For each period and pixel, the period closest in time in which it was seen."""
    at = np.arange(len(seen))[:, None, None]
    before = np.maximum.accumulate(np.where(seen, at, -99), 0)
    after = np.minimum.accumulate(np.where(seen, at, 199)[::-1], 0)[::-1]
    return np.where(at - before <= after - at, before, after).clip(0, len(seen) - 1)


def frames(green: np.ndarray, wet: np.ndarray, out: Path) -> None:
    plants, ponds, seen = [], [], []
    for k in range(sky.PERIODS):
        g, s = shrink(green, k, sky.GREEN)
        w, _ = shrink(wet, k, sky.WET)
        cover = np.clip((g - SOIL) / (FULL - SOIL), 0, 1)
        plants.append(cover)
        ponds.append(np.clip((w - g) / 0.22, 0, 1) * (1 - cover))
        seen.append(s > 0.5)
    plants, ponds, seen = map(np.stack, (plants, ponds, seen))
    near = nearest_view(seen)
    r, c = np.indices(seen.shape[1:])
    open_water = np.load(ROOT / "data/open_water.npy").astype(np.float32)  # from lab/land.py
    sea = cv2.resize(open_water, seen.shape[:0:-1], interpolation=cv2.INTER_AREA)[..., None]
    for k in range(sky.PERIODS):
        p, q = plants[near[k], r, c][..., None], ponds[near[k], r, c][..., None]
        im = SOIL_INK * (1 - p - q) + WATER_INK * q + PLANT_INK * p
        im = im * (1 - sea) + SEA_INK * sea
        im[~seen.any(0)] = SEA_INK
        bgr = np.clip(im[..., ::-1], 0, 255).astype(np.uint8)
        cv2.imwrite(str(out / f"{k:02d}.webp"), bgr, [cv2.IMWRITE_WEBP_QUALITY, 50])


def follow(green: np.ndarray, wet: np.ndarray, et0: np.ndarray) -> list[float]:
    """Billions of m3 that the Delta's rice has drunk by the end of each period."""
    strata = rice.strata(*rice.signs(green, wet))
    rng = np.random.default_rng(1)
    at = rng.choice(np.flatnonzero(strata.ravel() == rice.SURE), FOLLOWED, replace=False)
    at.sort()
    rows, cols = at // DELTA.width, at % DELTA.width
    curves = np.stack([green[k][rows, cols] for k in range(sky.PERIODS)], 1)
    each = et0[:, rows // CELL, cols // CELL].T
    mm = water.through_season(curves, np.ones(FOLLOWED, bool), each).mean(0)
    whole = report.water()["delta"]["rice"] * report.area().value / 1e9
    return [round(float(v), 3) for v in np.cumsum(mm) / mm.sum() * whole]


def main() -> None:
    out = ROOT / "docs/season"
    out.mkdir(parents=True, exist_ok=True)
    green, wet = (np.load(ROOT / f"data/{YEAR}/{n}.npy", mmap_mode="r") for n in ("green", "wet"))
    days = dt.date(YEAR, 5, 1), dt.date(YEAR, 10, 31)
    et0 = water.by_period(water.fetch(*days, ROOT / f"data/weather_{YEAR}.npz"), YEAR)
    drunk = follow(green, wet, et0)
    dates = [f"{sky.first_day(YEAR, k):%Y-%m-%d}" for k in range(sky.PERIODS)]
    line = {"first_days": dates, "rice_drank_bn_m3": drunk}
    (ROOT / "reference/through_2026.json").write_text(json.dumps(line, indent=1) + "\n")
    print(
        drunk[-1], "billion m3;", round(drunk[-1] * 1e9 / report.area().value / FEDDAN * 1000), "mm"
    )
    frames(green, wet, out)


if __name__ == "__main__":
    main()
