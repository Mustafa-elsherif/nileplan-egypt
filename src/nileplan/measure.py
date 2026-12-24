"""Measure one season: what grew on every square, and what it drank.

Everything is worked out on 20 m squares and added up by the square kilometre. Only the sums leave
this module: a map of single fields would point at the farmers who planted without a licence, and
that is not what it is for.
"""

from __future__ import annotations

from dataclasses import dataclass, fields
from pathlib import Path

import numpy as np

from . import reader, rice, water
from .grid import CELL, DELTA, FEDDAN, STEP, Grid
from .places import DELTA_PARTS
from .sky import GREEN, PERIODS, unpack

NONE, FIELD, RICE, TREES = 0, 1, 2, 3
FALLOW = 0.28  # a field is barer than this at some time before its summer crop; an orchard never is
SQUARE = STEP**2 / FEDDAN  # feddans


@dataclass
class Cells:
    """Sums for each square kilometre: feddans of each kind, and cubic metres drunk."""

    rice: np.ndarray
    field: np.ndarray  # summer crops that are not rice
    trees: np.ndarray
    rice_water: np.ndarray
    field_water: np.ndarray
    rice_peak: np.ndarray  # mean greenness of rice at its best
    zone: np.ndarray  # number of the governorate that holds most of the cell

    def save(self, path: Path) -> None:
        np.savez_compressed(path, **{f.name: getattr(self, f.name) for f in fields(self)})

    @classmethod
    def load(cls, path: Path) -> Cells:
        with np.load(path) as f:
            return cls(**{x.name: f[x.name] for x in fields(cls)})


def kinds(green: np.ndarray, wet: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """For a strip of squares: what grew there, its stratum, and how green it became."""
    most, times, peak = rice.signs(green, wet)
    strata = rice.strata(most, times, peak)
    says = reader.score(green, wet, strata == rice.MAYBE)
    is_rice = (strata == rice.SURE) | (np.nan_to_num(says, nan=-1.0) > 0)
    early = np.nanmin(np.where(green[2:17] > 0, unpack(green[2:17], GREEN), 9.0), 0)
    out = np.full(most.shape, NONE, np.uint8)
    crop = strata != rice.BARE
    out[crop & (early < FALLOW)] = FIELD
    out[crop & (early >= FALLOW)] = TREES
    out[is_rice & crop] = RICE
    return out, strata, peak


def _by_cell(values: np.ndarray, grid: Grid) -> np.ndarray:
    rows, cols = values.shape[0] // CELL, grid.cells[1]
    return values.reshape(rows, CELL, cols, CELL).sum((1, 3), dtype=np.float64)


def season(green, wet, zones, et0, grid: Grid = DELTA, say=print):
    """Go down the Delta a strip at a time. Returns the cells, and a table of feddans by
    governorate, stratum and whether the map calls it rice."""
    count = np.zeros((len(DELTA_PARTS) + 1, 4, 2))
    parts = []
    height = grid.cells[0] * CELL
    for s in rice.strips(height, rows=3 * CELL):
        g, w, z = np.array(green[:, s]), np.array(wet[:, s]), np.asarray(zones[s])
        kind, strata, peak = kinds(g, w)
        kind[z == 0] = NONE
        mm = water.drunk(g, w, np.where(kind == TREES, 0, kind).astype(np.uint8), et0, s.start)
        for stratum in range(4):
            for called in (0, 1):
                here = z[(strata == stratum) & ((kind == RICE) == called)]
                count[:, stratum, called] += np.bincount(here, minlength=len(count)) * SQUARE
        is_rice, is_field = kind == RICE, kind == FIELD
        m3 = mm * (STEP**2 / 1000)
        n = _by_cell(is_rice, grid)
        votes = np.stack([_by_cell(z == i, grid) for i in range(len(count))])
        parts.append(
            [
                n * SQUARE,
                _by_cell(is_field, grid) * SQUARE,
                _by_cell(kind == TREES, grid) * SQUARE,
                _by_cell(m3 * is_rice, grid),
                _by_cell(m3 * is_field, grid),
                _by_cell(np.maximum(peak, 0) * is_rice, grid) / np.maximum(n, 1),
                votes.argmax(0).astype(np.uint8),
            ]
        )
        say(f"rows {s.start} to {s.stop}")
    sums = [np.concatenate(p) for p in zip(*parts, strict=True)]
    return Cells(*[a.astype(np.float32) for a in sums[:-1]], sums[-1]), count


def periods_ok(green: np.ndarray) -> bool:
    return green.shape[0] == PERIODS
