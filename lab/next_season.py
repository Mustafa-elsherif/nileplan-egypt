"""Plan next season's rice and keep the plan. Takes a minute or two.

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
        p = plan.steady(here, free=free)
        full = np.zeros(DELTA.cells, np.float32)
        full[here.row, here.col] = p.rice
        out[name] = full
        print(
            f"{name}: {p.rice.sum():.0f} feddans, regret {p.regret:.1f} million m3, "
            f"at least {p.bound:.1f} for any plan",
            flush=True,
        )
    np.savez_compressed(ROOT / f"reference/plan_{year}.npz", **out)


if __name__ == "__main__":
    main(int(sys.argv[1]))
