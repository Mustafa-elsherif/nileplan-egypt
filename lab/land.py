"""How high each square kilometre lies, and how far from the sea or a salt lake.

Height is from the Copernicus elevation model at 30 m. It sees roofs and trees, so a cell takes
the height that a fifth of its points lie below. The sea is where the model is exactly zero. A lake
is what the season's pictures show as bare of plants in nine views of ten and wet on the whole.
Only water a kilometre wide and of 20 square kilometres or more counts, which leaves out the river
and the canals.

    python lab/land.py
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import rasterio
from rasterio.warp import Resampling, reproject

from nileplan import places, rice, sky
from nileplan.grid import CELL, CRS, DELTA, STEP

NAME = "Copernicus_DSM_COG_10_N{:02d}_00_E{:03d}_00_DEM"
SOURCE = "https://copernicus-dem-30m.s3.amazonaws.com/{0}/{0}.tif"
BIG = 20e6  # square metres


def height() -> np.ndarray:
    """Metres above the sea, on the grid's squares."""
    out = np.full((DELTA.height, DELTA.width), np.nan, np.float32)
    to = rasterio.transform.from_origin(DELTA.left, DELTA.top, STEP, STEP)
    for north in (30, 31):
        for east in (29, 30, 31, 32):
            with rasterio.open(SOURCE.format(NAME.format(north, east))) as f:
                part = np.full_like(out, np.nan)
                reproject(
                    f.read(1),
                    part,
                    src_transform=f.transform,
                    src_crs=f.crs,
                    dst_transform=to,
                    dst_crs=CRS,
                    dst_nodata=np.nan,
                    resampling=Resampling.nearest,
                )
            out = np.where(np.isnan(out), part, out)
    return out


def open_water(tall: np.ndarray, green: np.ndarray, wet: np.ndarray) -> np.ndarray:
    """The sea, and squares that never grow anything and are wetter than green on the whole.
    Still water is so dark that one view of it says little, so the season's mean decides."""
    out = np.zeros((DELTA.height, DELTA.width), np.uint8)
    for s in rice.strips(DELTA.height):
        g, w = np.array(green[:, s]), np.array(wet[:, s])
        seen = g > 0
        times = np.maximum(seen.sum(0), 1)
        never_green = (seen & (sky.unpack(g, sky.GREEN) < 0.12)).sum(0) >= 0.9 * times
        lake = never_green & (np.nansum(sky.unpack(w, sky.WET), 0) / times > 0.05)
        out[s] = lake | (tall[s] == 0)
    out = cv2.morphologyEx(out, cv2.MORPH_OPEN, np.ones((CELL + 1, CELL + 1), np.uint8))
    n, name, size, _ = cv2.connectedComponentsWithStats(out, connectivity=4)
    keep = size[:, cv2.CC_STAT_AREA] >= BIG / STEP**2
    keep[0] = False
    return keep[name]


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    green = np.load(root / "data/2026/green.npy", mmap_mode="r")
    wet = np.load(root / "data/2026/wet.npy", mmap_mode="r")
    rows, cols = DELTA.cells
    tall = height()
    blocks = tall.reshape(rows, CELL, cols, CELL).swapaxes(1, 2).reshape(rows, cols, -1)
    low = np.nanpercentile(blocks, 20, axis=2)
    water = open_water(tall, green, wet)
    np.save(root / "data/open_water.npy", water)
    far = cv2.distanceTransform((~water).astype(np.uint8), cv2.DIST_L2, 5) * STEP / 1000
    far = far.reshape(rows, CELL, cols, CELL).mean((1, 3))
    np.savez_compressed(
        root / "reference/land_2026.npz",
        height=np.round(low, 1).astype(np.float32),
        km_to_water=np.round(far, 2).astype(np.float32),
    )
    zone = places.zones(places.reference("governorates.geojson"))
    zone = zone.reshape(rows, CELL, cols, CELL)
    for i, p in enumerate(places.DELTA_PARTS, 1):
        here = (zone == i).mean((1, 3)) > 0.5
        print(f"{p.name:15} {np.median(low[here]):6.1f} m {np.median(far[here]):6.1f} km")


if __name__ == "__main__":
    main()
