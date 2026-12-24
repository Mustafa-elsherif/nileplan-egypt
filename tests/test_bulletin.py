import copy

import pytest

from nileplan import bulletin


def test_the_published_bulletin_is_sound():
    b = bulletin.last()
    bulletin.check(b)
    assert len(b["parts"]) == 11
    text = bulletin.page(b)
    assert text.count("\n| ") == 12
    assert "كفر الشيخ · Kafr El Sheikh" in text


@pytest.mark.parametrize(
    "path, value, words",
    [
        (("parts", "EG-GH", "reference"), 40.0, "mm a day"),
        (("parts", "EG-GH", "cover"), 1.4, "share"),
        (("weather",), ["2026-01-01", "2026-01-07"], "days old"),
        (("pictures",), [], "no clear picture"),
    ],
)
def test_what_no_weather_could_make_true_is_not_published(path, value, words):
    b = copy.deepcopy(bulletin.last())
    place = b
    for k in path[:-1]:
        place = place[k]
    place[path[-1]] = value
    with pytest.raises(ValueError, match=words):
        bulletin.check(b)
