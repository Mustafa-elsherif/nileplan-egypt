import asyncio
import json

import pytest

from nileplan import answers, bulletin, cli, report
from nileplan.places import LICENCE


@pytest.mark.parametrize(
    "name, code",
    [
        ("kafr el sheikh", "EG-KFS"),
        ("كفر الشيخ", "EG-KFS"),
        ("الشرقيه", "EG-SHR"),
        ("dakahleya", "EG-DK"),
        ("محافظة الغربية", "EG-GH"),
        ("بور سعيد", "EG-PTS"),
    ],
)
def test_governorates_are_found_however_they_are_spelled(name, code):
    assert answers.find(name).code == code


def test_a_place_outside_the_delta_is_refused():
    with pytest.raises(ValueError, match="not a governorate"):
        answers.find("Aswan")


def test_the_parts_add_up_to_the_whole():
    whole = report.area().value
    parts = [report.area(p.code).value for p in report.DELTA_PARTS]
    assert sum(parts) == pytest.approx(whole, rel=1e-6)
    a = report.area()
    assert a.low < a.value < a.high
    assert a.low > LICENCE


def test_the_readings_carry_no_place():
    first = report.reference("readings_2026.csv").read_text().splitlines()[3]
    assert first == "id,stratum,rice,sure,green,wet"


def test_strata_of_the_readings_are_those_they_were_drawn_from():
    r = report.readings()
    assert (r["stratum"] == r["drawn"]).all()


def test_thirst_uses_the_last_bulletin_and_checks_what_it_is_given():
    a = answers.thirst("Gharbia", 0.5)
    assert a["reference_mm_a_day"] == bulletin.last()["parts"]["EG-GH"]["reference"]
    with pytest.raises(ValueError, match="cover"):
        answers.thirst("Gharbia", 5)
    with pytest.raises(ValueError, match="reference"):
        answers.thirst("Gharbia", 0.5, reference_mm=90)


def test_command_line_answers_and_refuses(capsys):
    assert cli.main(["rice", "Damietta"]) == 0
    assert json.loads(capsys.readouterr().out)["licensed_feddans"] == 42_000
    assert cli.main(["rice", "Luxor"]) == 2
    assert "Known:" in capsys.readouterr().err


def test_an_assistant_can_ask():
    pytest.importorskip("mcp")
    from mcp import Client

    from nileplan.server import build

    async def talk():
        async with Client(build()) as c:
            names = {t.name for t in (await c.list_tools()).tools}
            assert names == {"rice_grown", "water_this_week", "next_season"}
            got = await c.call_tool("next_season", {"governorate": "الدقهلية"})
            assert json.loads(got.content[0].text)["place"] == "Dakahlia"
            got = await c.call_tool("water_this_week", {"governorate": "Sharqia", "cover": 3})
            assert got.is_error

    asyncio.run(talk())
