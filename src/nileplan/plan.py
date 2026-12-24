"""Where next season's rice should go.

Rice costs water twice. It evaporates more than the crop it replaces, and more so inland, where
the air is hot and dry. It also lets water through to the drains; far from the sea that water is
pumped up and used again, near the sea it is gone. The two costs pull in opposite directions, and
nobody knows either exactly. The plan therefore does not chase the best answer to one guess: over
a set of worlds that each could be true, it keeps the most it can lose by being wrong as small as
possible.

What it must respect: each governorate's licensed area; a rest of one season for fields that grew
rice, except in the salt belt; enough rice in the salt belt to wash every field once in three
years; and rice in blocks worth opening a canal for, not in scattered fields.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csr_matrix, hstack

from .grid import FEDDAN
from .measure import Cells
from .places import DELTA_PARTS

BLOCK = 5  # kilometres along one side of the block that a turn of water serves
WORTH = 0.25  # part of a block's fields that must be rice for its turn to be worth opening
WASH = 1 / 3  # part of the salt belt's fields in rice each season
UNWASHED = 8_000.0  # m3 charged for each feddan short of that, so it goes short only if it must
TIME, SHOW = 300, False  # seconds for one solution, and whether to print the solver's progress
SCALE = 1e6  # costs are solved in millions of m3
SEEP = 420.0  # mm that seep through a rice field in a season; Sakha's lysimeters, 385 to 457
USUAL = 100.0  # mm that seep under another summer crop


@dataclass(frozen=True)
class World:
    """One state of affairs that could be true."""

    name: str
    slope: float = 1.0  # how much of the inland rise in evaporation is real
    reach: float = 30.0  # km from the sea at which half of the drainage is lost
    seep: float = SEEP


WORLDS = (
    World("as measured"),
    World("half the inland rise", slope=0.5),
    World("no inland rise", slope=0.0),
    World("drainage lost only near the sea", reach=12.0),
    World("drainage lost far inland", reach=60.0),
    World("tight clay", seep=330.0),
    World("leaky soil", seep=560.0),
    World("no inland rise, lost far inland", slope=0.0, reach=60.0),
    World("no inland rise, lost only near the sea", slope=0.0, reach=12.0),
)


@dataclass
class Land:
    """The cells that a plan may use, one line each."""

    fields: np.ndarray  # feddans of summer field crops, rice included
    before: np.ndarray  # feddans of rice last season
    part: np.ndarray  # number of the governorate
    extra: np.ndarray  # m3 that a feddan of rice evaporates beyond the crops around it
    km: np.ndarray  # distance to salt water
    salt: np.ndarray  # True in the salt belt
    block: np.ndarray  # number of the block
    row: np.ndarray
    col: np.ndarray
    blocks: int = field(init=False)

    def __post_init__(self):
        self.blocks = int(self.block.max()) + 1


def _around(values: np.ndarray, reach: int) -> np.ndarray:
    """Sums over a square window of cells, by running totals."""
    wide = 2 * reach + 1
    for axis in (0, 1):
        pad = [(reach + 1, reach) if a == axis else (0, 0) for a in (0, 1)]
        run = np.cumsum(np.pad(values, pad), axis)
        first = np.take(run, np.arange(values.shape[axis]), axis)
        values = np.take(run, np.arange(values.shape[axis]) + wide, axis) - first
    return values


def land(cells: Cells, km: np.ndarray, height: np.ndarray, near=20.0, low=2.0) -> Land:
    """Gather what the plan needs. The salt belt is land within `near` km of salt water that
    lies lower than `low` metres."""
    rice_m3 = _around(cells.rice_water, 5) / np.maximum(_around(cells.rice, 5), 1)
    other_m3 = _around(cells.field_water, 5) / np.maximum(_around(cells.field, 5), 1)
    known = (_around(cells.rice, 5) > 50) & (_around(cells.field, 5) > 50)
    extra = np.where(known, rice_m3 - other_m3, np.nan)
    fields_ = cells.rice + cells.field
    allowed = np.array([0] + [p.licence for p in DELTA_PARTS])[cells.zone] > 0
    use = allowed & (fields_ >= 10)
    extra[use & ~known] = np.nanmedian(extra[use])
    row, col = np.nonzero(use)
    _, block = np.unique(row // BLOCK * 1000 + col // BLOCK, return_inverse=True)
    return Land(
        fields=fields_[use].astype(float),
        before=cells.rice[use].astype(float),
        part=cells.zone[use].astype(int),
        extra=extra[use].astype(float),
        km=km[use].astype(float),
        salt=((km <= near) & (height <= low))[use],
        block=block,
        row=row,
        col=col,
    )


def cost(here: Land, world: World) -> np.ndarray:
    """Cubic metres of the Nile that a feddan of rice uses up beyond another crop, in a world."""
    middle = np.average(here.extra, weights=here.fields)
    evaporated = middle + world.slope * (here.extra - middle)
    lost = 1 / (1 + np.exp((here.km - world.reach) / (world.reach / 4)))
    return evaporated + lost * (world.seep - USUAL) / 1000 * FEDDAN


def room(here: Land) -> np.ndarray:
    """The most rice each cell may have next season: outside the salt belt, fields that had
    rice rest."""
    return np.where(here.salt, here.fields, here.fields - here.before)


def wash(here: Land) -> np.ndarray:
    """The rice each cell needs next season to keep salt down."""
    return np.where(here.salt, WASH * here.fields, 0.0)


def quotas(here: Land) -> dict[int, float]:
    """Each governorate's licensed area, or what its land can hold if that is less."""
    most = room(here)
    out = {}
    for i, p in enumerate(DELTA_PARTS, 1):
        if p.licence:
            out[i] = min(p.licence, 0.98 * float(most[here.part == i].sum()))
    return out


def _wide(m, size: int) -> csr_matrix:
    """The same rows with empty columns added for the unknowns they do not touch."""
    return hstack([m, csr_matrix((m.shape[0], size - m.shape[1]))], format="csr")


def _diag(v: np.ndarray) -> csr_matrix:
    return csr_matrix((v, (np.arange(len(v)), np.arange(len(v)))))


def _solve(here: Land, prices, best=None, free=False, gap=1e-3, whole=True):
    """The cheapest plan for one price per cell, or the least regret over several.

    Unknowns: rice in each cell, whether each block is open, how far each cell of the salt belt
    falls short of its washing, and the regret. Unless `whole`, a block may be half open: no real
    plan costs less than that one, so it is a floor to measure others against."""
    n, b = len(here.fields), here.blocks
    belt = np.flatnonzero(here.salt)
    m = len(belt)
    size = n + b + m + 1
    most, need = room(here), wash(here)[belt]
    goal = quotas(here)
    own = csr_matrix((np.ones(n), (here.block, np.arange(n))), (b, n))
    cap = own @ most
    enough = WORTH * np.minimum(own @ here.fields, cap)
    want = np.array(list(goal.values()))
    parts = csr_matrix(np.stack([(here.part == i).astype(float) for i in goal]))
    if free:
        parts, want = csr_matrix(np.ones((1, n))), want.sum(keepdims=True)
    washed = csr_matrix((np.ones(m), (np.arange(m), belt)), (m, n))
    short = np.full(m, UNWASHED / SCALE)
    limits = [
        LinearConstraint(_wide(hstack([own, -_diag(cap)]), size), -np.inf, 0),
        LinearConstraint(_wide(hstack([own, -_diag(enough)]), size), 0, np.inf),
        LinearConstraint(_wide(parts, size), want, want),
        LinearConstraint(
            _wide(hstack([washed, csr_matrix((m, b)), _diag(np.ones(m))]), size), need, np.inf
        ),
    ]
    target = np.zeros(size)
    if best is None:
        target[:n] = prices
        target[n + b : n + b + m] = short
    else:
        w = len(prices)
        lines = [csr_matrix(prices), csr_matrix((w, b)), csr_matrix(np.tile(short, (w, 1)))]
        lines.append(csr_matrix(-np.ones((w, 1))))
        limits.append(LinearConstraint(hstack(lines, format="csr"), -np.inf, best))
        target[-1] = 1
    done = milp(
        target,
        constraints=limits,
        integrality=np.r_[np.zeros(n), np.full(b, whole), np.zeros(m + 1)],
        bounds=Bounds(0, np.r_[most, np.ones(b), need, np.inf]),
        options={"mip_rel_gap": gap, "time_limit": TIME, "disp": SHOW},
    )
    if done.x is None:
        raise RuntimeError(done.message)
    return done.x[:n], float(done.fun)


def bill(here: Land, plan: np.ndarray, world: World) -> float:
    """What a plan costs in a world, millions of m3, with the charge for land left unwashed."""
    short = np.maximum(wash(here) - plan, 0).sum()
    return float(cost(here, world) @ plan + UNWASHED * short) / SCALE


def best_for(here: Land, world: World, free: bool = False) -> np.ndarray:
    """The plan one would choose if this world were known to be true."""
    return _solve(here, cost(here, world) / SCALE, free=free)[0]


def floor(here: Land, world: World, free: bool = False) -> float:
    """What no plan can cost less than in this world, millions of m3."""
    return _solve(here, cost(here, world) / SCALE, free=free, whole=False)[1]


def steady(here: Land, worlds=WORLDS, free: bool = False) -> tuple[np.ndarray, float]:
    """The plan whose largest regret over the worlds is smallest, and that regret."""
    prices = np.stack([cost(here, w) for w in worlds]) / SCALE
    least = np.array([floor(here, w, free) for w in worlds])
    return _solve(here, prices, least, free)


def same_pattern(here: Land) -> np.ndarray:
    """Last season's pattern, shrunk in each governorate to its licensed area."""
    goal = quotas(here)
    out = np.zeros(len(here.fields))
    for i, want in goal.items():
        k = here.part == i
        out[k] = here.before[k] * want / max(here.before[k].sum(), 1)
    return out


def nearest_first(here: Land) -> np.ndarray:
    """A plain rule to beat: fill each governorate from the sea inland."""
    most = room(here)
    out = np.zeros(len(here.fields))
    for i, want in quotas(here).items():
        k = np.flatnonzero(here.part == i)
        k = k[np.argsort(here.km[k], kind="stable")]
        before = np.cumsum(most[k]) - most[k]
        out[k] = np.clip(want - before, 0, most[k])
    return out
