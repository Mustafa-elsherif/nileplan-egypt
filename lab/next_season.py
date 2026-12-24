"""Plan next season's rice and keep the plan. Takes about ten minutes.

python lab/next_season.py 2027
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

from nileplan import plan, report
from nileplan.grid import DELTA

ROOT = Path(__file__).resolve().parents[1]


def main(year: int) -> None:
    here = report.land()
    out = {}
    for name, free in (("steady", False), ("free", True)):
        x, regret = plan.steady(here, free=free)
        full = np.zeros(DELTA.cells, np.float32)
        full[here.row, here.col] = x
        out[name] = full
        print(name, round(x.sum()), "feddans, regret", round(regret, 1), "million m3", flush=True)
    np.savez_compressed(ROOT / f"reference/plan_{year}.npz", **out)


if __name__ == "__main__":
    main(int(sys.argv[1]))
