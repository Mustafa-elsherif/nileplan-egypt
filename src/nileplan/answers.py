"""Plain answers for the command line and for the MCP server, from the same numbers as the page."""

from __future__ import annotations

import difflib
import unicodedata

import numpy as np

from . import bulletin, plan, report, water
from .places import DELTA_PARTS, LICENCE, Part, number, reference
from .sky import DAYS, PERIODS, first_day

YEAR, NEXT = 2026, 2027


def _plain(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower().replace("محافظة", "").replace("ال", "")
    for a, b in (("أ", "ا"), ("إ", "ا"), ("ة", "ه"), ("ى", "ي")):
        text = text.replace(a, b)
    return "".join(c for c in text if c.isalnum())


def find(name: str) -> Part:
    """A governorate by its Arabic or English name, spelled more or less right."""
    names = {_plain(v): p for p in DELTA_PARTS for v in (p.name, p.arabic, p.code)}
    near = difflib.get_close_matches(_plain(name), names, 1, 0.6)
    if not near:
        known = ", ".join(p.name for p in DELTA_PARTS)
        raise ValueError(f"{name!r} is not a governorate of the Delta. Known: {known}")
    return names[near[0]]


def _round(v: float, to: int = 100) -> int:
    return int(round(v / to) * to)


def rice(name: str | None = None) -> dict:
    """Rice grown in 2026 against the area licensed."""
    part = find(name) if name else None
    a = report.area(part.code if part else None)
    licence = part.licence if part else LICENCE
    drank = report.water()[part.code if part else "delta"]
    return {
        "place": part.name if part else "Nile Delta",
        "season": YEAR,
        "rice_feddans": _round(a.value),
        "from": _round(a.low),
        "to": _round(a.high),
        "licensed_feddans": licence,
        "rice_m3_per_feddan": _round(drank["rice"], 10),
        "other_summer_crops_m3_per_feddan": _round(drank["other"], 10),
        "note": "Measured from satellite pictures and corrected with squares read by eye. Water is "
        "what evaporated from 1 May to 17 October, not what was pumped.",
    }


def thirst(name: str, cover: float, pond: bool = False, reference_mm: float | None = None) -> dict:
    """What one feddan drinks in a week. Without a reference, that of the last bulletin."""
    if not 0 <= cover <= 1:
        raise ValueError("cover is the part of the ground that plants hide, from 0 to 1")
    part = find(name)
    when = "given"
    if reference_mm is None:
        last = bulletin.last()
        reference_mm = last["parts"][part.code]["reference"]
        when = " to ".join(last["weather"])
    if not 0 < reference_mm < 20:
        raise ValueError("a reference of 0 to 20 mm a day is expected")
    return {
        "place": part.name,
        "weather": when,
        "reference_mm_a_day": reference_mm,
        "cover": cover,
        "standing_water": pond,
        "m3_per_feddan_a_week": round(7 * bulletin.need(reference_mm, cover, pond, rice=pond)),
        "note": "What evaporates. Add what seeps and what is lost on the way to the field.",
    }


def next_season(name: str | None = None) -> dict:
    """What the plan gives a governorate for next season, in square kilometres and feddans."""
    here = report.land()
    with np.load(reference(f"plan_{NEXT}.npz")) as f:
        chosen = f["steady"][here.row, here.col]
    k = np.ones(len(chosen), bool)
    part = find(name) if name else None
    if part:
        if not part.licence:
            raise ValueError(f"{part.name} has no licence for rice")
        k = here.part == number(part.code)
    need = plan.wash(here)
    before = plan.same_pattern(here)
    return {
        "place": part.name if part else "Nile Delta",
        "season": NEXT,
        "rice_feddans": _round(chosen[k].sum()),
        "in_the_salt_belt": _round(chosen[k & here.salt].sum()),
        "salt_belt_left_unwashed": _round(np.maximum(need - chosen, 0)[k].sum()),
        "unwashed_if_the_pattern_of_2026_is_kept": _round(np.maximum(need - before, 0)[k].sum()),
        "blocks_of_25_km2_open": int(len(np.unique(here.block[k & (chosen > 1)]))),
        "note": "A proposal under the 2026 licence, from stated assumptions about salt and "
        "drainage. The ministry decides where rice is grown.",
    }


def season() -> list[tuple[str, str]]:
    """First and last day of each period."""
    return [(str(first_day(YEAR, k)), str(first_day(YEAR, k + 1))) for k in range(PERIODS)]


__all__ = ["DAYS", "find", "next_season", "rice", "season", "thirst", "water"]
