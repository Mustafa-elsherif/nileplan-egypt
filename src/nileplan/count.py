"""How much rice there was, and how sure that is.

A map counts wrong in both directions, and the errors do not cancel. So the map is corrected with
a random sample read by eye: within each stratum, the mean of (read - mapped) is what the map
misses there. This is the difference estimator of survey sampling, the good practice that Olofsson
and colleagues set out for areas from satellite maps.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

SURE = 1.96  # standard errors on each side for 95%


@dataclass(frozen=True)
class Sample:
    stratum: np.ndarray  # of each square read
    read: np.ndarray  # 1 for rice
    mapped: np.ndarray  # what the map says of it: 1 or 0


@dataclass(frozen=True)
class Answer:
    value: float
    low: float
    high: float

    @classmethod
    def around(cls, value: float, error: float) -> Answer:
        return cls(value, max(value - SURE * error, 0.0), value + SURE * error)


def missed(sample: Sample) -> dict[int, tuple[float, float]]:
    """For each stratum, the mean of what the map misses and the variance of that mean.

    A stratum where the sample found no error still may hold some, so its variance is not taken as
    nothing: one error more than was seen is counted."""
    out = {}
    for s in np.unique(sample.stratum):
        d = (sample.read - sample.mapped)[sample.stratum == s].astype(float)
        n = len(d)
        spread = d.var(ddof=1) if d.any() else 1 / n
        out[int(s)] = float(d.mean()), float(spread / n)
    return out


def area(size: dict[int, float], mapped: dict[int, float], sample: Sample) -> Answer:
    """The area of rice. `size` is the area of each stratum and `mapped` the part of it that the
    map calls rice, in the same unit; the answer is in that unit too."""
    gap = missed(sample)
    value = sum(mapped.get(s, 0.0) + size[s] * gap[s][0] for s in size)
    error = np.sqrt(sum(size[s] ** 2 * gap[s][1] for s in size))
    return Answer.around(value, float(error))


def agreement(size: dict[int, float], sample: Sample) -> dict[str, float]:
    """How often the map is right, weighing each square by how many it stands for."""
    n = {s: (sample.stratum == s).sum() for s in size}
    w = np.array([size[int(s)] / n[int(s)] for s in sample.stratum])
    y, m = sample.read == 1, sample.mapped == 1
    return {
        "right": float(w[y == m].sum() / w.sum()),
        "found": float(w[y & m].sum() / w[y].sum()),
        "true": float(w[y & m].sum() / w[m].sum()),
    }
