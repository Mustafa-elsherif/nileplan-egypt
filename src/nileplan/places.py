"""The Delta's governorates, and what each was allowed to plant in 2026."""

from __future__ import annotations

import json
from dataclasses import dataclass
from importlib import resources
from pathlib import Path

import numpy as np

from .grid import CRS, DELTA, STEP, Grid


@dataclass(frozen=True)
class Part:
    code: str
    name: str
    arabic: str
    licence: int  # feddans of rice allowed in 2026; 0 where rice is not allowed


# Decree 32 of 2026 of the Ministry of Water Resources and Irrigation: 724,200 feddans in nine
# governorates. Menoufia and Qalyubia lie in the Delta and are allowed none.
DELTA_PARTS = (
    Part("EG-ALX", "Alexandria", "الإسكندرية", 2_000),
    Part("EG-BH", "Beheira", "البحيرة", 106_650),
    Part("EG-KFS", "Kafr El Sheikh", "كفر الشيخ", 189_800),
    Part("EG-GH", "Gharbia", "الغربية", 40_600),
    Part("EG-DK", "Dakahlia", "الدقهلية", 182_550),
    Part("EG-DT", "Damietta", "دمياط", 42_000),
    Part("EG-SHR", "Sharqia", "الشرقية", 127_850),
    Part("EG-PTS", "Port Said", "بورسعيد", 30_000),
    Part("EG-IS", "Ismailia", "الإسماعيلية", 2_750),
    Part("EG-MNF", "Menoufia", "المنوفية", 0),
    Part("EG-KB", "Qalyubia", "القليوبية", 0),
)
LICENCE = sum(p.licence for p in DELTA_PARTS)


def number(code: str) -> int:
    """Its number on the map of zones, counted from 1; 0 is outside the Delta."""
    return next(i for i, p in enumerate(DELTA_PARTS, 1) if p.code == code)


def zones(borders: Path, grid: Grid = DELTA) -> np.ndarray:
    """Which governorate each square lies in."""
    import cv2
    from pyproj import Transformer

    there = Transformer.from_crs(4326, CRS, always_xy=True)
    out = np.zeros((grid.height, grid.width), np.uint8)
    for f in json.loads(Path(borders).read_text())["features"]:
        shape = f["geometry"]
        pieces = shape["coordinates"] if shape["type"] == "MultiPolygon" else [shape["coordinates"]]
        for rings in pieces:
            lines = []
            for ring in rings:
                x, y = there.transform(*np.array(ring).T)
                at = np.c_[(x - grid.left) / STEP - 0.5, (grid.top - y) / STEP - 0.5]
                lines.append(np.round(at * 256).astype(np.int32))
            inside = np.zeros_like(out)
            cv2.fillPoly(inside, lines, 1, shift=8)
            out[(inside > 0) & (out == 0)] = number(f["properties"]["code"])
    return out


def reference(name: str) -> Path:
    """A file kept with the package, or beside it in the repository."""
    near = Path(__file__).resolve().parents[2] / "reference" / name
    return near if near.exists() else Path(str(resources.files("nileplan") / "reference" / name))
