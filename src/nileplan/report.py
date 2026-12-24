"""Everything the season says, worked out again from the files kept in reference/."""

from __future__ import annotations

import csv
from functools import cache

import numpy as np

from . import count, plan, reader, rice
from .measure import Cells
from .places import DELTA_PARTS, LICENCE, number, reference

FIELDS = range(rice.NEVER)  # the strata that could hold a field
DRY, SALINE = 200_000, 150_000  # feddans more, allowed for dry-rice trials and on saline water


@cache
def cells() -> Cells:
    return Cells.load(reference("cells_2026.npz"))


@cache
def ground() -> tuple[np.ndarray, np.ndarray]:
    with np.load(reference("land_2026.npz")) as f:
        return f["height"], f["km_to_water"]


@cache
def tally() -> np.ndarray:
    """Feddans by governorate, stratum and whether the map calls it rice."""
    out = np.zeros((len(DELTA_PARTS) + 1, rice.STRATA, 2))
    with open(reference("count_2026.csv")) as f:
        for x in csv.DictReader(f):
            out[number(x["code"]), int(x["stratum"]), int(x["rice"])] = float(x["feddans"])
    return out


@cache
def readings() -> dict[str, np.ndarray]:
    """The squares read by eye, with their curves and what each method says of them."""
    with open(reference("readings_2026.csv")) as f:
        rows = list(csv.DictReader(x for x in f if not x.startswith("#")))

    def stack(name: str) -> np.ndarray:
        bytes_ = [np.frombuffer(bytes.fromhex(x[name]), np.uint8) for x in rows]
        return np.stack(bytes_, 1)[:, None, :]

    green, wet = stack("green"), stack("wet")
    signs = rice.signs(green, wet)
    strata = rice.strata(*signs)[0]
    most, times, peak = (s[0] for s in signs)
    says = reader.score(green, wet, np.ones((1, len(rows)), bool))[0]
    crop = strata != rice.NEVER
    return {
        "stratum": strata,
        "read": np.array([int(x["rice"]) for x in rows]),
        "sure": np.array([int(x["sure"]) for x in rows]),
        "rule": ((most > 0) & (times >= 2) & crop).astype(int),
        "map": is_rice(strata, most, says).astype(int),
        "score": says,
        "drawn": np.array([int(x["stratum"]) for x in rows]),
    }


def is_rice(strata: np.ndarray, most: np.ndarray, score: np.ndarray) -> np.ndarray:
    ask = (strata == rice.MAYBE) | ((strata == rice.THIN) & (most > rice.HOPE))
    return (strata == rice.SURE) | (ask & (np.nan_to_num(score, nan=-1.0) > 0))


def sample(name: str = "map", read: np.ndarray | None = None) -> count.Sample:
    r = readings()
    k = r["stratum"] < rice.NEVER
    return count.Sample(r["stratum"][k], (r["read"] if read is None else read)[k], r[name][k])


def _sizes(codes: list[int]) -> tuple[dict[int, float], dict[int, float]]:
    t = tally()[codes].sum(0)
    return {s: float(t[s].sum()) for s in FIELDS}, {s: float(t[s, 1]) for s in FIELDS}


def area(code: str | None = None) -> count.Answer:
    """Rice in a governorate, or in the whole Delta, in feddans."""
    codes = [number(code)] if code else list(range(1, len(DELTA_PARTS) + 1))
    return count.area(*_sizes(codes), sample())


def unsure() -> tuple[float, float]:
    """The Delta's rice if every square the reader hesitated over was not rice, or was."""
    r = readings()
    size, mapped = _sizes(list(range(1, len(DELTA_PARTS) + 1)))
    hard = r["sure"] == 0
    return tuple(
        count.area(size, mapped, sample(read=np.where(hard, v, r["read"]))).value for v in (0, 1)
    )


def by_hand() -> count.Answer:
    """The same area from the readings alone, without the map."""
    size, _ = _sizes(list(range(1, len(DELTA_PARTS) + 1)))
    s = sample()
    return count.area(size, {}, count.Sample(s.stratum, s.read, np.zeros_like(s.mapped)))


def quality() -> dict[str, dict[str, float]]:
    """How the plain rule and the map do on the readings: over all fields, and on the hard ones."""
    size, _ = _sizes(list(range(1, len(DELTA_PARTS) + 1)))
    out = {}
    for name in ("rule", "map"):
        s = sample(name)
        hard = s.stratum == rice.MAYBE
        out[name] = count.agreement(size, s) | {
            "hard": float((s.read == s.mapped)[hard].mean()),
        }
    return out


def water() -> dict[str, dict[str, float]]:
    """Cubic metres that a feddan evaporated from 1 May to 17 October, by governorate."""
    c, out = cells(), {}
    for i, p in enumerate(DELTA_PARTS, 1):
        k = c.zone == i
        out[p.code] = {
            "rice": float(c.rice_water[k].sum() / max(c.rice[k].sum(), 1)),
            "other": float(c.field_water[k].sum() / max(c.field[k].sum(), 1)),
        }
    out["delta"] = {
        "rice": float(c.rice_water.sum() / c.rice.sum()),
        "other": float(c.field_water.sum() / c.field.sum()),
    }
    return out


def spared() -> tuple[float, float, float]:
    """The water that would truly be saved, in billions of m3, had each governorate kept to its
    licence and grown what its other fields grew: as measured, and the range over the worlds."""
    h = land()
    grown = {i: area(p.code).value for i, p in enumerate(DELTA_PARTS, 1) if p.licence}
    out = []
    for w in plan.WORLDS:
        each = plan.cost(h, w)
        total = 0.0
        for i, now in grown.items():
            k = h.part == i
            mean = np.average(each[k], weights=np.maximum(h.before[k], 1e-9))
            total += max(now - DELTA_PARTS[i - 1].licence, 0) * mean
        out.append(total / 1e9)
    return out[0], min(out), max(out)


@cache
def land() -> plan.Land:
    height, km = ground()
    return plan.land(cells(), km, height)


def compare(plans: dict[str, np.ndarray]) -> dict[str, dict]:
    """Each plan's water in every world, its blocks, and what it leaves unwashed or unrested."""
    h = land()
    least = [plan.floor(h, w) for w in plan.WORLDS]
    spare = h.fields - h.before
    out = {}
    for name, p in plans.items():
        cost = [float(plan.cost(h, w) @ p) / plan.SCALE for w in plan.WORLDS]
        bill = [plan.bill(h, p, w) for w in plan.WORLDS]
        out[name] = {
            "area": float(p.sum()),
            "water": cost,
            "regret": max(b - a for b, a in zip(bill, least, strict=True)),
            "blocks": int(len(np.unique(h.block[p > 1]))),
            "again": float(np.maximum(p - spare, 0)[~h.salt].sum()),
            "unwashed": float(np.maximum(plan.wash(h) - p, 0).sum()),
        }
    return out


__all__ = ["DRY", "LICENCE", "SALINE", "area", "by_hand", "compare", "quality", "spared", "water"]
