"""Write docs/data.js: every number and map that the page shows, from the reference files.

python lab/page.py            write it
python lab/page.py --check    fail if the file no longer says what the numbers say
"""

from __future__ import annotations

import base64
import json
import sys
from pathlib import Path

import numpy as np

from nileplan import plan, report
from nileplan.grid import DELTA
from nileplan.places import DELTA_PARTS, LICENCE, reference

ROOT = Path(__file__).resolve().parents[1]


def _pack(values: np.ndarray) -> str:
    return base64.b64encode(np.asarray(values, np.uint8).tobytes()).decode()


def _part(land: np.ndarray, whole: np.ndarray) -> str:
    """The share of each square kilometre, as a byte: 200 is all of it."""
    return _pack(np.round(np.clip(land / whole, 0, 1) * 200))


def results() -> dict:
    whole, hand = report.area(), report.by_hand()
    water, here = report.water(), report.land()
    with np.load(reference("plan_2027.npz")) as f:
        steady, free = f["steady"][here.row, here.col], f["free"][here.row, here.col]
    ways = report.compare(
        {
            "pattern": plan.same_pattern(here),
            "sea": plan.nearest_first(here),
            "steady": steady,
            "free": free,
        }
    )
    for w in ways.values():
        w["water"] = [round(v) for v in w["water"]]
        for k in ("area", "again", "unwashed"):
            w[k] = round(w[k], -2)
        w["regret"] = round(w["regret"], 1)
    through = json.loads(reference("through_2026.json").read_text())
    return {
        "licence": LICENCE,
        "extra_licence": report.DRY + report.SALINE,
        "delta": [round(v, -2) for v in (whole.value, whole.low, whole.high)],
        "by_hand": [round(v, -2) for v in (hand.value, hand.low, hand.high)],
        "unsure": [round(v, -2) for v in report.unsure()],
        "parts": [
            {
                "code": p.code,
                "name": p.name,
                "ar": p.arabic,
                "licence": p.licence,
                "rice": [round(max(v, 0), -2) for v in (a.value, a.low, a.high)],
                "water": [round(water[p.code][k], -1) for k in ("rice", "other")],
            }
            for p, a in ((p, report.area(p.code)) for p in DELTA_PARTS)
        ],
        "water": [round(water["delta"][k], -1) for k in ("rice", "other")],
        "spared": [round(v, 2) for v in report.spared()],
        "quality": {k: {a: round(b, 3) for a, b in v.items()} for k, v in report.quality().items()},
        "methods": json.loads(reference("methods_2026.json").read_text()),
        "readings": len(report.readings()["read"]),
        "worlds": [w.name for w in plan.WORLDS],
        "ways": ways,
        "belt": [round(here.fields[here.salt].sum(), -2), round(plan.wash(here).sum(), -2)],
        "first_days": through["first_days"],
        "drunk": through["rice_drank_bn_m3"],
    }


def maps() -> dict:
    cells, here = report.cells(), report.land()
    whole = 1e6 / 4200.83
    belt = np.zeros(DELTA.cells, bool)
    belt[here.row[here.salt], here.col[here.salt]] = True
    with np.load(reference("plan_2027.npz")) as f:
        steady = f["steady"]
    return {
        "rows": DELTA.cells[0],
        "cols": DELTA.cells[1],
        "grown": _part(cells.rice, whole),
        "next": _part(steady, whole),
        "zone": _pack(cells.zone),
        "belt": _pack(belt),
    }


def text() -> str:
    def plain(v):
        return v.item() if isinstance(v, np.generic) else str(v)

    out = json.dumps(results() | {"maps": maps()}, ensure_ascii=False, default=plain, indent=1)
    return f"window.NILE = {out};\n"


def close(a, b) -> bool:
    """The same, but for the last digits that another machine may round otherwise."""
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(close(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(map(close, a, b))
    if isinstance(a, float) or isinstance(b, float):
        return abs(a - b) <= max(0.002 * abs(a), 0.11)
    return a == b


def main() -> int:
    path = ROOT / "docs/data.js"
    if "--check" in sys.argv:
        same = close(
            *(json.loads(t[len("window.NILE = ") : -2]) for t in (path.read_text(), text()))
        )
        print("the page says what the numbers say" if same else "docs/data.js is out of date")
        return 0 if same else 1
    path.write_text(text())
    print(path, path.stat().st_size // 1000, "kB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
