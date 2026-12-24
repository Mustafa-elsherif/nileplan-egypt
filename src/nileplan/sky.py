"""The Delta every five days, as Sentinel-2 saw it.

Each five-day period keeps the first clear view of every 20 m square, as two numbers: how green it
is (EVI2) and how wet (LSWI). Thirty-four periods run from 1 May, when seedbeds are sown, to 17
October, when the last rice is cut. Five days, because a field that is watered once dries within a
week and a rice field does not.

The pictures are the Copernicus programme's, stored as cloud-optimised files on AWS by Element 84.
Only the parts and the resolution needed are read, about 190 MB of each picture.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from .grid import DELTA, STEP, Grid

STAC = "https://earth-search.aws.element84.com/v1"
STORE = "https://sentinel-cogs.s3.us-west-2.amazonaws.com/"  # nothing is read from anywhere else
TILES = ("36RTV", "36RUV", "36RVV", "36RTU", "36RUU", "36RVU", "36STA", "36SUA")
PERIODS, DAYS = 34, 5
CLEAR = (2, 4, 5, 6, 7)  # classes of the scene classification: dark, plants, soil, water, unsure
CLOUD = (3, 8, 9, 10)  # shadow, cloud, thin cloud
MARGIN = 5  # squares around a cloud that are not trusted either
GREEN, WET = (-0.2, 1.2), (-0.6, 1.6)  # lowest value and range that a byte can hold


def start(year: int) -> dt.date:
    return dt.date(year, 5, 1)


def first_day(year: int, period: int) -> dt.date:
    return start(year) + dt.timedelta(period * DAYS)


def pack(v: np.ndarray, scale: tuple[float, float]) -> np.ndarray:
    """A number as one byte: 1 to 255, and 0 for nothing seen."""
    low, wide = scale
    return np.clip((v - low) / wide * 254 + 1.5, 1, 255).astype(np.uint8)


def unpack(b: np.ndarray, scale: tuple[float, float]) -> np.ndarray:
    low, wide = scale
    return np.where(b == 0, np.nan, (b.astype(np.float32) - 1) / 254 * wide + low)


def _post(body: dict) -> dict:
    ask = urllib.request.Request(  # noqa: S310 - fixed https
        f"{STAC}/search", json.dumps(body).encode(), {"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(ask, timeout=60) as reply:  # noqa: S310 - fixed https
        return json.load(reply)


def scenes(year: int) -> list[dict]:
    """Every picture of the season."""
    return search(start(year), start(year) + dt.timedelta(PERIODS * DAYS - 1))


def search(first: dt.date, last: dt.date) -> list[dict]:
    """Every picture of these tiles between two days, with how much of it is cloud or missing."""
    body = {
        "collections": ["sentinel-2-l2a"],
        "bbox": [29.8, 30.2, 32.6, 31.75],
        "datetime": f"{first}T00:00:00Z/{last}T23:59:59Z",
        "limit": 200,
    }
    out = []
    while body:
        page = _post(body)
        for f in page["features"]:
            p = f["properties"]
            tile = p["grid:code"].removeprefix("MGRS-")
            if tile in TILES:
                out.append(
                    {
                        "id": f["id"],
                        "tile": tile,
                        "date": p["datetime"][:10],
                        "cloud": round(p["eo:cloud_cover"], 2),
                        "missing": round(p.get("s2:nodata_pixel_percentage", 0), 2),
                    }
                )
        body = next((x["body"] for x in page.get("links", []) if x["rel"] == "next"), None)
    return sorted(out, key=lambda s: (s["tile"], s["date"], s["id"]))


def choose(found: list[dict], year: int) -> dict[str, dict[str, list[str]]]:
    """For each tile and period, the clearest whole picture, or parts that make one together."""
    out: dict[str, dict[str, list[str]]] = {}
    for tile in TILES:
        out[tile] = {}
        for k in range(PERIODS):
            here = [
                s
                for s in found
                if s["tile"] == tile
                and (dt.date.fromisoformat(s["date"]) - start(year)).days // DAYS == k
                and s["cloud"] <= 30
            ]
            here.sort(key=lambda s: (s["cloud"] > 5, s["missing"] > 10, s["cloud"], s["id"]))
            whole = [s for s in here if s["missing"] <= 10]
            if whole and whole[0]["cloud"] < 2:
                pick = whole[:1]
            else:
                pick = whole[:1] + [s for s in here if s not in whole[:1]][:2]
            out[tile][str(k)] = [s["id"] for s in pick]
    return out


def bands(item: str) -> dict[str, str]:
    url = f"{STAC}/collections/sentinel-2-l2a/items/{item}"
    with urllib.request.urlopen(url, timeout=60) as reply:  # noqa: S310 - fixed https
        d = json.load(reply)
    links = {b: d["assets"][b]["href"] for b in ("red", "nir08", "swir16", "scl")}
    for link in links.values():
        if not link.startswith(STORE):
            raise ValueError(f"{item} is not where the pictures are kept: {link}")
    return links


def _zero(red: np.ndarray) -> float:
    """What stands for no light in one picture. Since 2022 the stored numbers start at 1,000, and
    most files here have been moved back to 0. The label that should say which is sometimes
    wrong, so the darkest squares decide: canals and dense crops reflect under 6% of red."""
    dark = np.percentile(red[red > 0], 0.5)
    return 1000.0 if dark > 1000 else 0.0


def _read(url: str, grid: Grid) -> tuple[np.ndarray, tuple]:
    """The part of one band over the grid, at 20 m."""
    import rasterio
    from rasterio.windows import Window

    with rasterio.open(url) as f:
        zoom = round(STEP / f.res[0])  # red is stored at 10 m; its 20 m copy is in the file
        rows, cols, (r, c) = grid.overlap(*(f.bounds[i] for i in (0, 3, 2, 1)))
        h, w = rows.stop - rows.start, cols.stop - cols.start
        window = Window(c * zoom, r * zoom, w * zoom, h * zoom)
        return f.read(1, window=window, out_shape=(h, w)), (rows, cols)


def signs(red, nir, swir, kind, margin: int = 0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """How green and how wet each square is, and whether it was clearly seen. `margin` squares
    around a cloud are not trusted either."""
    if not (red > 0).any():
        empty = np.zeros(kind.shape, np.float32)
        return empty, empty, np.zeros(kind.shape, bool)
    zero = _zero(red)
    seen = np.isin(kind, CLEAR)
    if margin:
        import cv2

        cloud = np.isin(kind, CLOUD).astype(np.uint8)
        size = 2 * margin + 1
        seen &= cv2.dilate(cloud, np.ones((size, size), np.uint8)) == 0
    red, nir, swir = ((b.astype(np.float32) - zero) / 10_000 for b in (red, nir, swir))
    seen &= (red > 0) & (nir > 0) & (swir > 0)
    green = 2.5 * (nir - red) / (nir + 2.4 * red + 1)
    wet = (nir - swir) / np.maximum(nir + swir, 1e-6)
    return green, wet, seen


def look(item: str, grid: Grid = DELTA) -> tuple[np.ndarray, np.ndarray, tuple]:
    """How green and how wet each square was in one picture, as bytes, and where they belong."""
    links = bands(item)
    with ThreadPoolExecutor(4) as pool:
        got = dict(zip(links, pool.map(lambda u: _read(u, grid), links.values()), strict=True))
    kind, where = got["scl"]
    green, wet, seen = signs(*(got[b][0] for b in ("red", "nir08", "swir16")), kind, MARGIN)
    green, wet = pack(green, GREEN), pack(wet, WET)
    green[~seen] = wet[~seen] = 0
    return green, wet, where


def season(picked: dict, folder: Path, grid: Grid = DELTA, say=print) -> tuple[Path, Path]:
    """Build the two stacks, a period at a time. A period already built is not built again."""
    os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
    folder.mkdir(parents=True, exist_ok=True)
    shape = (PERIODS, grid.height, grid.width)
    paths = folder / "green.npy", folder / "wet.npy"
    stacks = [
        np.lib.format.open_memmap(
            p, "r+" if p.exists() else "w+", dtype=np.uint8, shape=None if p.exists() else shape
        )
        for p in paths
    ]
    done = folder / "done.json"
    have = set(json.loads(done.read_text())) if done.exists() else set()
    jobs = [
        (k, tile, item)
        for k in range(PERIODS)
        for tile in picked
        for item in picked[tile][str(k)]
        if item not in have
    ]
    with ThreadPoolExecutor(2) as pool:
        for (k, _tile, item), (green, wet, (rows, cols)) in zip(
            jobs, pool.map(lambda j: look(j[2], grid), jobs), strict=True
        ):
            old = stacks[0][k, rows, cols]
            fill = (old == 0) & (green > 0)
            for stack, new in zip(stacks, (green, wet), strict=True):
                part = stack[k, rows, cols]
                part[fill] = new[fill]
                stack[k, rows, cols] = part
            have.add(item)
            done.write_text(json.dumps(sorted(have)))
            say(k, item, f"{fill.mean():.0%} new")
    for s in stacks:
        s.flush()
    return paths
