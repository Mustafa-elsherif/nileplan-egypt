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
from scipy.optimize import linprog
from scipy.sparse import csr_matrix, hstack, vstack

from .grid import FEDDAN
from .measure import Cells
from .places import DELTA_PARTS

BLOCK = 5  # kilometres along one side of the block that a turn of water serves
WORTH = 0.25  # part of a block's fields that must be rice for its turn to be worth opening
WASH = 1 / 3  # part of the salt belt's fields in rice each season
UNWASHED = 8_000.0  # m3 charged for each feddan short of that, so it goes short only if it must
CUTS = (0.1, 0.25, 0.4, 0.5, 0.6, 0.75, 0.9)  # of the rice that makes a block worth opening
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


def _diag(v: np.ndarray) -> csr_matrix:
    return csr_matrix((v, (np.arange(len(v)), np.arange(len(v)))))


@dataclass(frozen=True)
class Found:
    rice: np.ndarray | None  # feddans in each cell
    cost: float  # or regret, millions of m3
    pull: np.ndarray | None  # how the cost changes as each block's door opens


@dataclass
class Shape:
    """The rules of a plan as rows of a linear programme. Unknowns: rice in each cell, how far
    each block is open, how far each cell of the salt belt falls short of its washing, and the
    regret."""

    here: Land
    free: bool = False  # True lets the licensed area move between governorates

    def __post_init__(self):
        here = self.here
        n, b = len(here.fields), here.blocks
        belt = np.flatnonzero(here.salt)
        m = len(belt)
        self.n, self.b, self.m, self.size = n, b, m, n + b + m + 1
        self.most, self.need = room(here), wash(here)[belt]
        self.own = csr_matrix((np.ones(n), (here.block, np.arange(n))), (b, n))
        cap = self.own @ self.most
        self.enough = WORTH * np.minimum(self.own @ here.fields, cap)
        goal = quotas(here)
        want = np.array(list(goal.values()))
        parts = csr_matrix(np.stack([(here.part == i).astype(float) for i in goal]))
        if self.free:
            parts, want = csr_matrix(np.ones((1, n))), want.sum(keepdims=True)
        washed = csr_matrix((np.ones(m), (np.arange(m), belt)), (m, n))
        self.below = [
            (self._wide([self.own, -_diag(cap)]), np.zeros(b)),
            (self._wide([-self.own, _diag(self.enough)]), np.zeros(b)),
            (self._wide([-washed, csr_matrix((m, b)), -_diag(np.ones(m))]), -self.need),
        ]
        self.equal = self._wide([parts]), want

    def _wide(self, pieces: list) -> csr_matrix:
        row = hstack(pieces)
        return hstack([row, csr_matrix((row.shape[0], self.size - row.shape[1]))], format="csr")

    def solve(self, prices, best=None, doors: np.ndarray | None = None) -> Found:
        """The cheapest plan for one price per cell, or, given what each world costs at `best`,
        the least regret over several. `doors` says which blocks are open; without it they may
        be half open."""
        n, b, m = self.n, self.b, self.m
        short = np.full(m, UNWASHED / SCALE)
        below = list(self.below)
        target = np.zeros(self.size)
        if best is None:
            target[:n], target[n + b : n + b + m] = prices, short
        else:
            w = len(prices)
            line = [csr_matrix(prices), csr_matrix((w, b)), csr_matrix(np.tile(short, (w, 1)))]
            line.append(csr_matrix(-np.ones((w, 1))))
            below.append((hstack(line, format="csr"), best))
            target[-1] = 1
        low = np.zeros(self.size)
        high = np.r_[self.most, np.ones(b), self.need, np.inf]
        if doors is not None:
            low[n : n + b] = high[n : n + b] = doors
        done = linprog(
            target,
            A_ub=vstack([a for a, _ in below], format="csr"),
            b_ub=np.concatenate([v for _, v in below]),
            A_eq=self.equal[0],
            b_eq=self.equal[1],
            bounds=np.c_[low, high],
            method="highs",
        )
        if done.x is None:
            return Found(None, np.inf, None)
        pull = (done.lower.marginals + done.upper.marginals)[n : n + b]
        return Found(done.x[:n], float(done.fun), pull)


def bill(here: Land, plan: np.ndarray, world: World) -> float:
    """What a plan costs in a world, millions of m3, with the charge for land left unwashed."""
    short = np.maximum(wash(here) - plan, 0).sum()
    return float(cost(here, world) @ plan + UNWASHED * short) / SCALE


def floor(here: Land, world: World, free: bool = False) -> float:
    """What no plan can cost less than in this world: blocks may be half open here, which no
    real plan can do."""
    return Shape(here, free).solve(cost(here, world) / SCALE).cost


@dataclass(frozen=True)
class Steady:
    rice: np.ndarray  # feddans in each cell
    regret: float  # the most it can lose in any of the worlds, millions of m3
    bound: float  # no plan can promise less than this


def steady(here: Land, worlds=WORLDS, free: bool = False, rounds: int = 60) -> Steady:
    """The plan whose largest regret over the worlds is smallest.

    With half-open blocks the answer comes in a second and is a bound for every real plan. Its
    blocks are then opened or closed for good at a few cuts, and the best of these is improved:
    the solver tells which doors it would rather have the other way, those are turned together,
    and the change is kept if it helps and halved if it does not."""
    shape = Shape(here, free)
    prices = np.stack([cost(here, w) for w in worlds]) / SCALE
    least = np.array([shape.solve(p).cost for p in prices])
    loose = shape.solve(prices, least)
    share = (shape.own @ loose.rice) / np.maximum(shape.enough, 1e-9)
    doors, best = None, Found(None, np.inf, None)
    for cut in CUTS:
        now = shape.solve(prices, least, (share >= cut).astype(float))
        if now.cost < best.cost:
            doors, best = (share >= cut).astype(float), now
    many = 32
    for _ in range(rounds):
        gain = np.where(doors > 0, best.pull, -best.pull)
        turn = np.argsort(-gain)[:many]
        turn = turn[gain[turn] > 1e-9]
        if not len(turn):
            break
        other = doors.copy()
        other[turn] = 1 - other[turn]
        now = shape.solve(prices, least, other)
        if now.cost < best.cost - 1e-6:
            doors, best = other, now
        elif many > 1:
            many //= 2
        else:
            break
    return Steady(best.rice, best.cost, loose.cost)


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
