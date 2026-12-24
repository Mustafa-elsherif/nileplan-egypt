"""Which fields are rice.

Rice is the only summer crop here that stands in water. For weeks after planting, a rice field
looks wetter than it is green; then the plants close over the water. Every other crop is watered
now and then and never shows it. This is the sign Xiao and colleagues found in 2005.
"""

from __future__ import annotations

import numpy as np
from numba import njit, prange

from .sky import GREEN, WET

FLOOD = (2, 17)  # periods when fields may be under water: 11 May to 24 July
PEAK = (14, 28)  # periods when a summer crop is at its greenest: 10 July to 17 September
CROP = 0.45  # EVI2 that a good field reaches at its greenest
SPARSE = 0.30  # and that even a poor one does
OTHER, MAYBE, SURE, THIN, NEVER = 0, 1, 2, 3, 4
STRATA = 5
HOPE = -0.08  # a square never came nearer than this to being wetter than green: not rice


@njit(parallel=True, cache=True)
def _signs(green: np.ndarray, wet: np.ndarray):
    periods, height, width = green.shape
    most = np.full((height, width), np.float32(-1))
    times = np.zeros((height, width), np.uint8)
    peak = np.full((height, width), np.float32(-1))
    for r in prange(height):
        for k in range(periods):
            for c in range(width):
                if green[k, r, c] == 0:
                    continue
                g = (green[k, r, c] - 1) / 254 * GREEN[1] + GREEN[0]
                if PEAK[0] <= k < PEAK[1] and g > peak[r, c]:
                    peak[r, c] = g
                if FLOOD[0] <= k < FLOOD[1]:
                    d = (wet[k, r, c] - 1) / 254 * WET[1] + WET[0] - g
                    if d > most[r, c]:
                        most[r, c] = d
                    if d > 0:
                        times[r, c] += 1
    return most, times, peak


def strips(height: int, rows: int = 150):
    """The season is larger than memory, so it is always read a strip of rows at a time."""
    return [slice(r, min(r + rows, height)) for r in range(0, height, rows)]


def signs(green: np.ndarray, wet: np.ndarray):
    """For each square: the most it was ever wetter than green while fields flood, in how many
    periods it was wetter than green, and how green it became."""
    parts = [_signs(np.array(green[:, s]), np.array(wet[:, s])) for s in strips(green.shape[1])]
    return tuple(np.concatenate(p) for p in zip(*parts, strict=True))


def strata(most, times, peak) -> np.ndarray:
    """Five kinds of square: surely rice by the flood sign, surely another crop, a crop that the
    sign cannot settle, thin growth that may be a poor field, and nothing that could be one."""
    out = np.full(most.shape, MAYBE, np.uint8)
    out[most <= HOPE] = OTHER
    out[(most > 0.15) & (times >= 2)] = SURE
    out[peak < CROP] = THIN
    out[peak < SPARSE] = NEVER
    return out
