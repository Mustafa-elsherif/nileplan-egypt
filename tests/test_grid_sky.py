import datetime as dt

import numpy as np
import pytest

from nileplan import sky
from nileplan.grid import DELTA, Grid


def test_overlap_finds_the_same_ground_in_both():
    small = Grid(left=1000, top=5000, width=10, height=10)
    rows, cols, (r, c) = small.overlap(900, 5100, 1100, 4900)
    assert (rows, cols, r, c) == (slice(0, 5), slice(0, 5), 5, 5)
    assert small.overlap(2000, 5000, 3000, 4000) is None


def test_centre_of_the_first_square():
    assert DELTA.centre(0, 0) == (200_010.0, 3_511_990.0)


def test_a_number_survives_its_byte():
    v = np.array([-0.2, 0.0, 0.33, 0.9])
    assert np.abs(sky.unpack(sky.pack(v, sky.GREEN), sky.GREEN) - v).max() < 0.003
    assert np.isnan(sky.unpack(np.zeros(1, np.uint8), sky.GREEN))[0]


def picture(shift=0):
    """Water, bare soil and a crop, one each, over ground that is dark somewhere."""
    red = np.array([[300, 1800, 400]]) + shift
    nir = np.array([[200, 2600, 4200]]) + shift
    swir = np.array([[100, 3300, 1500]]) + shift
    return red, nir, swir, np.array([[6, 5, 4]])


@pytest.mark.parametrize("shift", [0, 1000])
def test_signs_do_not_depend_on_where_the_file_puts_zero(shift):
    green, wet, seen = sky.signs(*picture(shift))
    assert seen.all()
    assert green[0, 0] < 0 < green[0, 1] < 0.2 < 0.6 < green[0, 2]
    assert wet[0, 1] < 0 < wet[0, 2]


def test_clouds_and_their_edges_are_not_seen():
    red = np.full((9, 9), 500)
    kind = np.full((9, 9), 4)
    kind[4, 4] = 9
    _, _, seen = sky.signs(red, red * 5, red * 2, kind, margin=2)
    assert (~seen).sum() == 25


def test_one_whole_clear_picture_is_enough():
    found = [
        {"id": "a", "tile": "36RUV", "date": "2026-05-02", "cloud": 0.5, "missing": 0},
        {"id": "b", "tile": "36RUV", "date": "2026-05-04", "cloud": 0.1, "missing": 60},
        {"id": "c", "tile": "36RUV", "date": "2026-05-08", "cloud": 20, "missing": 0},
        {"id": "d", "tile": "36RUV", "date": "2026-05-09", "cloud": 80, "missing": 0},
    ]
    chosen = sky.choose(found, 2026)["36RUV"]
    assert chosen["0"] == ["a"]
    assert chosen["1"] == ["c"]


def test_the_season_runs_from_may_to_october():
    assert sky.first_day(2026, 0) == dt.date(2026, 5, 1)
    assert sky.first_day(2026, sky.PERIODS) == dt.date(2026, 10, 18)


def test_pictures_come_from_one_store_only(monkeypatch):
    import io
    import json

    item = {
        "assets": {
            b: {"href": "https://example.org/x.tif"} for b in ("red", "nir08", "swir16", "scl")
        }
    }
    monkeypatch.setattr(
        sky.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(json.dumps(item).encode())
    )
    with pytest.raises(ValueError, match="not where the pictures are kept"):
        sky.bands("S2A_36RTV_20260502_0_L2A")
