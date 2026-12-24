import datetime as dt

import numpy as np
import pytest

from nileplan import bulletin, water


def test_reference_agrees_with_the_example_in_fao_56():
    """Example 18: Brussels, 6 July. The paper gives 3.9 mm a day."""
    got = water.reference(21.5, 12.3, 73.5, 2.078, 22.07, 100.1, 50.8, 187, height=100)
    assert got == pytest.approx(3.9, abs=0.15)


def test_reading_between_the_points_of_the_weather():
    et0 = np.zeros((1, len(water.LATS), len(water.LONS)))
    et0[0, 1, 1] = 8
    w = water.Weather(dt.date(2026, 5, 1), et0)
    assert w.at(water.LONS[1], water.LATS[1])[0] == 8
    assert w.at((water.LONS[1] + water.LONS[2]) / 2, water.LATS[1])[0] == pytest.approx(4)
    assert w.at(0, 90)[0] == 0


def curves(peak=0.65):
    k = np.arange(34)
    g = 0.12 + (peak - 0.12) * np.exp(-(((k - 19) / 7) ** 2))
    return np.clip((g + 0.2) / 1.2 * 254 + 1.5, 1, 255).astype(np.uint8)


def test_rice_drinks_more_than_the_same_green_without_a_pond():
    c = np.stack([curves(), curves()])
    et0 = np.full((2, 34), 30.0)
    rice, other = water.through_season(c, np.array([True, False]), et0).sum(1)
    assert 1.2 * other < rice < 34 * 30 * water.RICE


def test_a_square_hardly_seen_is_left_out():
    c = np.zeros((1, 34), np.uint8)
    c[0, :4] = 100
    assert water.through_season(c, np.array([True]), np.ones((1, 34))).sum() == 0


def test_the_whole_strip_agrees_with_single_squares():
    c = curves()
    green = np.tile(c[:, None, None], (1, 3, 4))
    kind = np.full((3, 4), 2, np.uint8)
    kind[0, 0] = 0
    et0 = np.full((34, 1, 1), 25.0, np.float32)
    mm = water.drunk(green, kind, et0)
    one = water.through_season(c[None], np.array([True]), np.full((1, 34), 25.0)).sum()
    assert mm[0, 0] == 0
    assert mm[1, 1] == pytest.approx(one, rel=1e-5)


def test_need_grows_with_cover_and_with_standing_water():
    bare, half, full = (bulletin.need(6, c) for c in (0, 0.5, 1))
    assert bare < half < full
    assert bulletin.need(6, 0.1, pond=True, rice=True) > 2 * bulletin.need(6, 0.1)
    assert full == pytest.approx(6 * water.OTHER / 1000 * 4200.83)
