import numpy as np

from nileplan import reader, rice, sky


def field(green, wet):
    """One square whose season is given as numbers."""
    return (
        sky.pack(np.array(green), sky.GREEN)[:, None, None],
        sky.pack(np.array(wet), sky.WET)[:, None, None],
    )


def seasons():
    k = np.arange(sky.PERIODS)
    grown = 0.1 + 0.5 / (1 + np.exp(-(k - 13) / 1.5)) - 0.4 / (1 + np.exp(-(k - 27) / 0.7))
    flooded = np.where((k >= 7) & (k < 12), 0.35, grown - 0.1)
    return grown, flooded, grown - 0.22


def test_a_flood_that_lasts_is_rice_and_dry_fields_are_not():
    grown, flooded, dry = seasons()
    assert rice.strata(*rice.signs(*field(grown, flooded)))[0, 0] == rice.SURE
    assert rice.strata(*rice.signs(*field(grown, dry)))[0, 0] == rice.OTHER


def test_one_watering_does_not_settle_it():
    grown, _, dry = seasons()
    dry = dry.copy()
    dry[8] = 0.4
    assert rice.strata(*rice.signs(*field(grown, dry)))[0, 0] == rice.MAYBE


def test_bare_ground_is_no_field():
    flat = np.full(sky.PERIODS, 0.12)
    assert rice.strata(*rice.signs(*field(flat, flat - 0.1)))[0, 0] == rice.NEVER


def test_the_network_knows_both_without_help():
    grown, flooded, dry = seasons()
    a = reader.score(*field(grown, flooded), np.ones((1, 1), bool))[0, 0]
    b = reader.score(*field(grown, dry), np.ones((1, 1), bool))[0, 0]
    assert a > 0 > b


def test_only_the_squares_asked_about_are_read():
    grown, flooded, _ = seasons()
    g, w = field(grown, flooded)
    g, w = np.repeat(g, 700, 2), np.repeat(w, 700, 2)
    ask = np.zeros((1, 700), bool)
    ask[0, ::2] = True
    out = reader.score(g, w, ask)
    assert np.isnan(out[0, 1::2]).all()
    assert np.ptp(out[0, ::2]) < 1e-4


def test_strips_cover_every_row_once():
    s = rice.strips(1000, 150)
    assert s[0].start == 0 and s[-1].stop == 1000
    assert all(a.stop == b.start for a, b in zip(s, s[1:], strict=False))
