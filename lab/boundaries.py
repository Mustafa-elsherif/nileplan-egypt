"""Take the Delta's governorates out of Overture Maps' boundaries and make them small.

python lab/boundaries.py divisions.parquet
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pyarrow.parquet as pq
import shapely
from pyproj import Transformer

from nileplan.grid import CRS
from nileplan.places import DELTA_PARTS

NEAR = 60  # metres that a simplified border may move


def main(source: str) -> None:
    there = Transformer.from_crs(4326, CRS, always_xy=True).transform
    back = Transformer.from_crs(CRS, 4326, always_xy=True).transform
    found = {}
    for x in pq.read_table(source).to_pylist():
        if x["subtype"] == "region" and x["class"] == "land":
            found[x["region"]] = shapely.transform(
                shapely.from_wkb(x["geometry"]), there, interleaved=False
            )
    shapes = [found[p.code] for p in DELTA_PARTS]
    small = shapely.coverage_simplify(shapes, NEAR)
    features = []
    for part, shape in zip(DELTA_PARTS, small, strict=True):
        flat = shapely.set_precision(shapely.transform(shape, back, interleaved=False), 0.0001)
        features.append(
            {
                "type": "Feature",
                "properties": {"code": part.code, "name": part.name, "name_ar": part.arabic},
                "geometry": json.loads(shapely.to_geojson(flat)),
            }
        )
    out = Path(__file__).resolve().parents[1] / "reference/governorates.geojson"
    lines = ",\n".join(json.dumps(f, ensure_ascii=False, separators=(",", ":")) for f in features)
    out.write_text('{"type":"FeatureCollection","features":[\n' + lines + "\n]}\n")
    print(out, out.stat().st_size)


if __name__ == "__main__":
    main(sys.argv[1])
