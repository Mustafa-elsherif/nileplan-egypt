"""What the Delta looks like now, and what its fields need to drink this week.

The bulletin reads the last days' pictures in their small copies, 160 m to a square, and the last
week of NASA's weather. It speaks of whole governorates, never of a field.
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import numpy as np

from . import report, sky, water
from .grid import CELL, CRS, DELTA, FEDDAN, STEP
from .places import DELTA_PARTS, reference

BACK = 12  # days of pictures to look through
SMALL = 160  # metres
COVERS = (0.25, 0.5, 0.75, 1.0)


def need(reference_mm: float, cover: float, pond: bool = False, rice: bool = False) -> float:
    """Cubic metres a day for one feddan whose plants hide `cover` of the ground."""
    full = water.RICE if rice else water.OTHER
    ground = water.POND if pond else water.DAMP
    return reference_mm * (cover * full + (1 - cover) * ground) / 1000 * FEDDAN


def latest(today: dt.date) -> dict[str, dict]:
    """The clearest recent picture of each tile."""
    first = today - dt.timedelta(BACK)
    found = [s for s in sky.search(first, today) if s["cloud"] <= 40]
    out = {}
    for tile in sky.TILES:
        here = [s for s in found if s["tile"] == tile]
        if here:
            out[tile] = min(here, key=lambda s: (s["cloud"] + s["missing"], s["date"]))
    return out


def glance(item: str) -> tuple[np.ndarray, ...]:
    """Row and column of the kilometre cell, greenness and wetness of each clear small square."""
    import rasterio

    links = sky.bands(item)
    got = {}
    for name, url in links.items():
        with rasterio.open(url) as f:
            shape = (round(f.height * f.res[0] / SMALL), round(f.width * f.res[0] / SMALL))
            got[name] = f.read(1, out_shape=shape)
            left, top = f.bounds.left, f.bounds.top
            if f.crs != CRS:
                raise ValueError(f"{item} is in {f.crs}")
    green, wet, seen = sky.signs(got["red"], got["nir08"], got["swir16"], got["scl"])
    r, c = np.nonzero(seen)
    y, x = top - (r + 0.5) * SMALL, left + (c + 0.5) * SMALL
    row = ((DELTA.top - y) // (CELL * STEP)).astype(int)
    col = ((x - DELTA.left) // (CELL * STEP)).astype(int)
    rows, cols = DELTA.cells
    k = (row >= 0) & (row < rows) & (col >= 0) & (col < cols)
    return row[k], col[k], green[r[k], c[k]], wet[r[k], c[k]]


def fields_now(pictures: dict[str, dict]) -> dict[str, dict[str, float]]:
    """For each governorate: how much of its field land was seen, how green it is, and how much
    of it stands in water."""
    cells = report.cells()
    land = cells.rice + cells.field
    total = np.zeros((4, *DELTA.cells))
    for p in pictures.values():
        row, col, green, wet = glance(p["id"])
        cover = np.clip((green - water.SOIL) / (water.FULL - water.SOIL), 0, 1)
        for k, v in enumerate((np.ones_like(green), cover, wet > green)):
            np.add.at(total[k], (row, col), v)
    n = np.maximum(total[0], 1)
    out = {}
    for i, p in enumerate(DELTA_PARTS, 1):
        w = np.where((cells.zone == i) & (total[0] > 0), land, 0.0)
        whole = land[cells.zone == i].sum()
        if w.sum() > 0:
            out[p.code] = {
                "seen": float(w.sum() / whole),
                "cover": float((w * total[1] / n).sum() / w.sum()),
                "water": float((w * total[2] / n).sum() / w.sum()),
            }
    return out


def weather_now(today: dt.date, folder: Path) -> tuple[dt.date, dt.date, dict[str, float]]:
    """The reference in the fields over the last seven days NASA has filled in, mm a day."""
    first = today - dt.timedelta(14)
    w = water.fetch(first, today, folder / f"weather_{today}.npz", whole=False)
    last = w.first + dt.timedelta(len(w.et0) - 1)
    cells = report.cells()
    et0 = water.FIELD * w.at(*water.cell_places())[-7:].mean(0)
    out = {}
    for i, p in enumerate(DELTA_PARTS, 1):
        k = cells.zone == i
        out[p.code] = float(np.average(et0[k], weights=cells.rice[k] + cells.field[k]))
    return last - dt.timedelta(6), last, out


def check(b: dict) -> None:
    """Refuse a bulletin that no weather in the Delta could make true. It is published without
    anyone reading it first."""
    if not b["pictures"]:
        raise ValueError("no clear picture in the last days")
    for code, p in b["parts"].items():
        if not 0.3 < p["reference"] < 12:
            raise ValueError(f"{code}: a reference of {p['reference']} mm a day")
        if not 0 <= p.get("cover", 0) <= 1 or not 0 <= p.get("water", 0) <= 1:
            raise ValueError(f"{code}: a share outside 0 to 1")
    behind = dt.date.fromisoformat(b["date"]) - dt.date.fromisoformat(b["weather"][1])
    if behind > dt.timedelta(12):
        raise ValueError(f"the weather is {behind.days} days old")


def write(today: dt.date, folder: Path, cache: Path) -> dict:
    """Make the bulletin of the day and keep it as data and as text."""
    pictures = latest(today)
    first, last, reference = weather_now(today, cache)
    now = fields_now(pictures)
    out = {
        "date": str(today),
        "weather": [str(first), str(last)],
        "pictures": sorted({p["date"] for p in pictures.values()}),
        "parts": {
            p.code: {
                "name": p.name,
                "name_ar": p.arabic,
                "reference": round(reference[p.code], 2),
                **{k: round(v, 3) for k, v in now.get(p.code, {}).items()},
                "m3_a_week": [round(7 * need(reference[p.code], c)) for c in COVERS],
            }
            for p in DELTA_PARTS
        },
    }
    check(out)
    folder.mkdir(parents=True, exist_ok=True)
    text = json.dumps(out, ensure_ascii=False, indent=1) + "\n"
    (folder / f"{today}.json").write_text(text)
    (folder / "latest.json").write_text(text)
    (folder / "latest.js").write_text(f"window.BULLETIN = {text.rstrip()};\n")  # for the page
    (folder / f"{today}.md").write_text(page(out))
    return out


def last() -> dict:
    """The newest bulletin that came with the package or was written since."""
    near = Path(__file__).resolve().parents[2] / "docs/bulletins/latest.json"
    return json.loads((near if near.exists() else reference("bulletin.json")).read_text())


def page(b: dict) -> str:
    """The bulletin as a page of text, Arabic first."""
    head = [
        f"# نشرة الري، {b['date']}",
        "",
        "كم يشرب الفدان في الأسبوع الآن، بالمتر المكعب، على قدر ما يغطي الزرع من الأرض. "
        f"الطقس من {b['weather'][0]} إلى {b['weather'][1]}، والصور من {'، '.join(b['pictures'])}.",
        "",
        "How much one feddan drinks in a week now, in cubic metres, by how much of the ground the "
        f"plants cover. Weather from {b['weather'][0]} to {b['weather'][1]}; pictures of "
        f"{', '.join(b['pictures'])}.",
        "",
        "| المحافظة · Governorate | الخضرة · Green "
        "| ربع · 25% | نصف · 50% | ثلاثة أرباع · 75% | كله · 100% |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    rows = []
    for p in b["parts"].values():
        green = f"{p['cover']:.0%}" if "cover" in p else "غيوم · cloud"
        cells = " | ".join(str(v) for v in p["m3_a_week"])
        rows.append(f"| {p['name_ar']} · {p['name']} | {green} | {cells} |")
    tail = [
        "",
        "هذا ما يتبخر من الحقل، وليس ما يُضخ إليه: زد عليه ما يتسرب وما يضيع في الطريق. "
        "وهو تقدير من الأقمار الصناعية، لا يغني عن مهندس الري.",
        "",
        "This is what leaves the field for the air, not what is pumped to it: add what seeps and "
        "what is lost on the way. It is an estimate from satellites and does not replace the "
        "irrigation engineer.",
        "",
    ]
    return "\n".join([*head, *rows, *tail])
