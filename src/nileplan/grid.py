"""The squares everything is counted on: 20 m, in UTM zone 36 north, over the Nile Delta."""

from __future__ import annotations

from dataclasses import dataclass

STEP = 20  # metres
CELL = 50  # squares along one side of a cell: results are only ever shown by the kilometre
FEDDAN = 4200.83  # square metres
CRS = "EPSG:32636"


@dataclass(frozen=True)
class Grid:
    left: int
    top: int
    width: int
    height: int

    @property
    def right(self) -> int:
        return self.left + self.width * STEP

    @property
    def bottom(self) -> int:
        return self.top - self.height * STEP

    def centre(self, row: int, col: int) -> tuple[float, float]:
        """The middle of a square, in metres of the projection."""
        return self.left + (col + 0.5) * STEP, self.top - (row + 0.5) * STEP

    @property
    def cells(self) -> tuple[int, int]:
        return self.height // CELL, self.width // CELL

    def overlap(self, left: float, top: float, right: float, bottom: float):
        """The part of this grid that a picture covers: (rows, columns) here, and the first row
        and column of the same part in the picture. None when they do not meet."""
        c0, c1 = max(0, round((left - self.left) / STEP)), round((right - self.left) / STEP)
        r0, r1 = max(0, round((self.top - top) / STEP)), round((self.top - bottom) / STEP)
        c1, r1 = min(c1, self.width), min(r1, self.height)
        if c0 >= c1 or r0 >= r1:
            return None
        first = (
            r0 - round((self.top - top) / STEP),
            c0 - round((left - self.left) / STEP),
        )
        return slice(r0, r1), slice(c0, c1), first


DELTA = Grid(left=200_000, top=3_512_000, width=12_500, height=8_100)
