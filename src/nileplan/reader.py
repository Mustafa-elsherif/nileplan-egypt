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
MANY = 256  # squares read side by side, so that the processor works on all of them at once
NAMES = ("a.weight", "a.bias", "b.weight", "b.bias", "c.weight", "c.bias", "last.weight")


def weights() -> tuple:
    with (resources.files("nileplan") / "reader.npz").open("rb") as f, np.load(f) as w:
        return tuple(w[n] for n in NAMES) + (w["last.bias"][0],)


@njit(fastmath=True, cache=True)
def _layer(x, w, b, gap, out):
    """One convolution along the season, then nothing below zero."""
    last = x.shape[1] - PAD
    for o in range(w.shape[0]):
        for s in range(PAD, last):
            for m in range(MANY):
                out[o, s, m] = b[o]
            for i in range(w.shape[1]):
                for k in range(5):
                    v, q = w[o, i, k], s + (k - 2) * gap
                    for m in range(MANY):
                        out[o, s, m] += v * x[i, q, m]
            for m in range(MANY):
                out[o, s, m] = max(out[o, s, m], np.float32(0))


@njit(parallel=True, fastmath=True, cache=True)
def _score(green, wet, rows, cols, aw, ab, bw, bb, cw, cb, lw, lb):
    periods, wide = green.shape[0], aw.shape[0]
    count = len(rows)
    out = np.empty(count, np.float32)
    look = np.zeros((2, 256), np.float32)
    for v in range(1, 256):
        look[0, v] = (v - 1) / 254 * GREEN[1] + GREEN[0]
        look[1, v] = (v - 1) / 254 * WET[1] + WET[0]
    for j in prange((count + MANY - 1) // MANY):
        first = j * MANY
        n = min(MANY, count - first)
        x = np.zeros((3, periods + 2 * PAD, MANY), np.float32)
        y = np.zeros((wide, periods + 2 * PAD, MANY), np.float32)
        z = np.zeros((wide, periods + 2 * PAD, MANY), np.float32)
        for k in range(periods):
            for m in range(n):
                r, c = rows[first + m], cols[first + m]
                x[0, PAD + k, m] = look[0, green[k, r, c]]
                x[1, PAD + k, m] = look[1, wet[k, r, c]] if green[k, r, c] else 0
                x[2, PAD + k, m] = green[k, r, c] > 0
        _layer(x, aw, ab, 1, y)
        for w, b, gap in ((bw, bb, 2), (cw, cb, 4)):
            _layer(y, w, b, gap, z)
            y += z
        s = np.full(MANY, lb, np.float32)
        for o in range(wide):
            top = np.zeros(MANY, np.float32)
            total = np.zeros(MANY, np.float32)
            for k in range(PAD, PAD + periods):
                for m in range(MANY):
                    top[m] = max(top[m], y[o, k, m])
                    total[m] += y[o, k, m]
            for m in range(MANY):
                s[m] += lw[0, o] * top[m] + lw[0, wide + o] * total[m] / periods
        out[first : first + n] = s[:n]
    return out


def score(green: np.ndarray, wet: np.ndarray, ask: np.ndarray) -> np.ndarray:
    """Above zero for rice, for each square that is asked about; not a number for the others."""
    out = np.full(ask.shape, np.nan, np.float32)
    rows, cols = np.nonzero(ask)
    out[rows, cols] = _score(green, wet, rows, cols, *weights())
    return out
