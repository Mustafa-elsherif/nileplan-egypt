import numpy as np
import pytest

from nileplan import plan
from nileplan.places import DELTA_PARTS


@pytest.fixture(scope="module")
def land():
    """A small Delta: two governorates, the sea to the north, hotter to the south."""
    rng = np.random.default_rng(3)
    row, col = (a.ravel() for a in np.mgrid[0:60, 0:40])
    fields = rng.uniform(120, 230, len(row))
    parts = [i for i, p in enumerate(DELTA_PARTS, 1) if p.name in ("Gharbia", "Damietta")]
    _, block = np.unique(row // plan.BLOCK * 100 + col // plan.BLOCK, return_inverse=True)
    return plan.Land(
        fields=fields,
        before=fields * rng.uniform(0, 0.6, len(row)),
        part=np.where(col < 20, *parts),
        extra=700 + 8.0 * row + rng.normal(0, 20, len(row)),
        km=row.astype(float),
        salt=row < 12,
        block=block,
        row=row,
        col=col,
    )


@pytest.fixture(scope="module")
def steady(land):
    return plan.steady(land)


def test_the_plan_keeps_every_rule(land, steady):
    x, most = steady.rice, plan.room(land)
    assert (x >= -1e-6).all() and (x <= most + 1e-6).all()
    for i, want in plan.quotas(land).items():
        assert x[land.part == i].sum() == pytest.approx(want, rel=1e-6)
    grown = np.bincount(land.block, x)
    whole = np.bincount(land.block, land.fields)
    cap = np.bincount(land.block, most)
    opened = grown > 1e-6
    assert (grown[opened] >= plan.WORTH * np.minimum(whole, cap)[opened] - 1e-6).all()


def test_fields_that_had_rice_rest_outside_the_salt_belt(land, steady):
    k = ~land.salt
    assert (steady.rice[k] <= (land.fields - land.before)[k] + 1e-6).all()


def test_the_salt_belt_is_washed(land, steady):
    assert np.maximum(plan.wash(land) - steady.rice, 0).sum() < 1


def test_it_regrets_less_than_plain_plans(land, steady):
    least = [plan.floor(land, w) for w in plan.WORLDS]
    for other in (plan.same_pattern(land), plan.nearest_first(land)):
        worst = max(plan.bill(land, other, w) - a for w, a in zip(plan.WORLDS, least, strict=True))
        assert steady.regret < worst


def test_its_regret_is_what_it_says_and_near_the_bound(land, steady):
    least = [plan.floor(land, w) for w in plan.WORLDS]
    pairs = zip(plan.WORLDS, least, strict=True)
    worst = max(plan.bill(land, steady.rice, w) - a for w, a in pairs)
    assert worst == pytest.approx(steady.regret, abs=1e-3)
    assert (
        steady.bound - 1e-6
        <= steady.regret
        <= steady.bound + 0.05 * plan.floor(land, plan.WORLDS[0])
    )


def test_water_lost_near_the_sea_costs_more(land):
    flat = plan.World("flat", slope=0)
    each = plan.cost(land, flat)
    assert each[land.row == 0].mean() > each[land.row == 59].mean() + 1000
