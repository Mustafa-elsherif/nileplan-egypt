"""Hold the network against boosted trees taught from the same lessons, on the squares read by eye.

python lab/compare.py LAB_FOLDER
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier

from nileplan import report, rice, sky

ROOT = Path(__file__).resolve().parents[1]


def table(green: np.ndarray, wet: np.ndarray) -> np.ndarray:
    return np.concatenate([sky.unpack(green, sky.GREEN), sky.unpack(wet, sky.WET)], 1)


def main(lab: str) -> None:
    with np.load(Path(lab) / "lessons.npz") as f:
        green, wet, y = f["green"], f["wet"], f["y"]
    with open(ROOT / "reference/readings_2026.csv") as f:
        rows = list(csv.DictReader(x for x in f if x[0] != "#"))
    ask = [
        np.stack([np.frombuffer(bytes.fromhex(x[n]), np.uint8) for x in rows])
        for n in ("green", "wet")
    ]
    r = report.readings()
    rng = np.random.default_rng(0)
    part = rng.choice(len(y), 60_000, replace=False)
    trees = HistGradientBoostingClassifier(max_iter=200, random_state=0)
    trees.fit(table(green[part], wet[part]), y[part])
    hard = r["stratum"] == rice.MAYBE
    right = {
        "rule": (r["rule"] == r["read"])[hard],
        "network": (r["map"] == r["read"])[hard],
        "trees": ((trees.predict(table(*ask)) > 0) == (r["read"] == 1))[hard],
    }
    n = int(hard.sum())
    draws = rng.integers(0, n, (10_000, n))
    gap = right["trees"].astype(float) - right["network"]
    out = {
        "hard_squares": n,
        "right": {k: round(float(v.mean()), 4) for k, v in right.items()},
        "trees_minus_network": [
            round(float(q), 4) for q in np.percentile(gap[draws].mean(1), [2.5, 97.5])
        ],
        "own_lessons_held_out": json.loads((Path(lab) / "train.json").read_text()),
    }
    (ROOT / "reference/methods_2026.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
