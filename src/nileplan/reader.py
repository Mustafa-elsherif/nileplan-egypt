"""Read a field's whole season, and say whether it was rice.

The flood sign misses a field when cloud hid the flood or the water stood under taller plants. A
small network, taught in lab/train.py, reads the rest of the season as well. It is 2,881 numbers,
kept beside this file, and it runs here without any learning library.
"""

from __future__ import annotations

from importlib import resources

import numpy as np
from numba import njit, prange

from .sky import GREEN, WET

PAD = 8
NAMES = ("a.weight", "a.bias", "b.weight", "b.bias", "c.weight", "c.bias", "last.weight")


def weights() -> tuple:
    with (resources.files("nileplan") / "reader.npz").open("rb") as f, np.load(f) as w:
        return tuple(w[n] for n in NAMES) + (float(w["last.bias"][0]),)


@njit(fastmath=True, cache=True)
def _layer(x, w, b, gap, out):
    """One convolution along the season, then nothing below zero."""
    t = x.shape[1] - 2 * PAD
    out[:] = 0
    for o in range(w.shape[0]):
        for i in range(w.shape[1]):
            for k in range(5):
                at, v = PAD + (k - 2) * gap, w[o, i, k]
                for s in range(t):
                    out[o, PAD + s] += v * x[i, at + s]
        for s in range(t):
            v = out[o, PAD + s] + b[o]
            out[o, PAD + s] = v if v > 0 else 0


@njit(parallel=True, fastmath=True, cache=True)
def _score(green, wet, ask, aw, ab, bw, bb, cw, cb, lw, lb):
    periods, height, width = green.shape
    wide = aw.shape[0]
    out = np.full((height, width), np.float32(np.nan))
    for r in prange(height):
        x = np.zeros((3, periods + 2 * PAD), np.float32)
        y, z = np.zeros((2, wide, periods + 2 * PAD), np.float32)
        for c in range(width):
            if not ask[r, c]:
                continue
            for k in range(periods):
                seen = green[k, r, c] > 0
                x[0, PAD + k] = (green[k, r, c] - 1) / 254 * GREEN[1] + GREEN[0] if seen else 0
                x[1, PAD + k] = (wet[k, r, c] - 1) / 254 * WET[1] + WET[0] if seen else 0
                x[2, PAD + k] = seen
            _layer(x, aw, ab, 1, y)
            for w, b, gap in ((bw, bb, 2), (cw, cb, 4)):
                _layer(y, w, b, gap, z)
                y += z
            s = lb
            for o in range(wide):
                top, total = np.float32(-1e9), np.float32(0)
                for k in range(PAD, PAD + periods):
                    top = max(top, y[o, k])
                    total += y[o, k]
                s += lw[0, o] * top + lw[0, wide + o] * total / periods
            out[r, c] = s
    return out


def score(green: np.ndarray, wet: np.ndarray, ask: np.ndarray) -> np.ndarray:
    """Above zero for rice, for each square that is asked about; not a number for the others."""
    return _score(green, wet, ask, *weights())
