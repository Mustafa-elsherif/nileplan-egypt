import numpy as np
import pytest

from nileplan import count


def world(seed, n=200_000):
    """Squares whose truth is known, and a map that is wrong in both directions."""
    rng = np.random.default_rng(seed)
    stratum = rng.choice(3, n, p=[0.5, 0.3, 0.2])
    truth = rng.random(n) < np.array([0.01, 0.4, 0.95])[stratum]
    wrong = rng.random(n) < np.where(truth, 0.1, 0.2)
    return stratum, truth.astype(int), np.where(wrong, 1 - truth, truth).astype(int), rng


def ask(stratum, truth, mapped, rng, each=80):
    at = np.concatenate([rng.choice(np.flatnonzero(stratum == s), each) for s in range(3)])
    size = {s: float((stratum == s).sum()) for s in range(3)}
    called = {s: float(mapped[stratum == s].sum()) for s in range(3)}
    return count.area(size, called, count.Sample(stratum[at], truth[at], mapped[at]))


def test_the_sample_puts_right_what_the_map_gets_wrong():
    inside, values = 0, []
    for seed in range(200):
        stratum, truth, mapped, rng = world(seed, 20_000)
        a = ask(stratum, truth, mapped, rng)
        inside += a.low <= truth.sum() <= a.high
        values.append(a.value / truth.sum())
        assert mapped.sum() > 1.1 * truth.sum()
    assert np.mean(values) == pytest.approx(1, abs=0.01)
    assert inside >= 184  # 95% of 200 is 190


def test_no_error_seen_is_not_no_error():
    s = count.Sample(np.zeros(50, int), np.zeros(50, int), np.zeros(50, int))
    assert count.missed(s)[0] == (0.0, pytest.approx(1 / 2500))


def test_agreement_weighs_squares_by_what_they_stand_for():
    s = count.Sample(np.array([0, 0, 1, 1]), np.array([1, 0, 1, 1]), np.array([1, 0, 0, 1]))
    a = count.agreement({0: 90.0, 1: 10.0}, s)
    assert a["right"] == pytest.approx(0.95)
    assert a["true"] == 1
    assert a["found"] == pytest.approx(50 / 55)
