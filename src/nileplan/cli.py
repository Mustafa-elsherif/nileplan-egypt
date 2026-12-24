"""nileplan: the Delta's rice, its water, and next season, from the command line."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="nileplan", description=__doc__)
    ways = p.add_subparsers(dest="way", required=True)

    a = ways.add_parser("rice", help="rice grown in 2026 against the area licensed")
    a.add_argument("governorate", nargs="?", help="Arabic or English; the whole Delta without it")

    a = ways.add_parser("thirst", help="what one feddan drinks in a week")
    a.add_argument("governorate")
    a.add_argument("--cover", type=float, default=1.0, help="ground hidden by plants, 0 to 1")
    a.add_argument("--pond", action="store_true", help="a rice field with water standing in it")
    a.add_argument("--reference", type=float, help="reference mm a day, if you have a station")

    a = ways.add_parser("next", help="what the plan gives next season")
    a.add_argument("governorate", nargs="?")

    a = ways.add_parser("bulletin", help="write this week's bulletin")
    a.add_argument("--to", type=Path, default=Path("docs/bulletins"))
    a.add_argument("--day", type=dt.date.fromisoformat, default=None)

    ways.add_parser("mcp", help="answer an assistant over the Model Context Protocol")

    a = p.parse_args(argv)
    if a.way == "mcp":
        from .server import build

        build().run()
        return 0
    from . import answers, bulletin

    try:
        if a.way == "rice":
            out = answers.rice(a.governorate)
        elif a.way == "thirst":
            out = answers.thirst(a.governorate, a.cover, a.pond, a.reference)
        elif a.way == "next":
            out = answers.next_season(a.governorate)
        else:
            day = a.day or dt.datetime.now(dt.UTC).date()
            made = bulletin.write(day, a.to, Path("data"))
            out = {"date": made["date"], "pictures": made["pictures"], "weather": made["weather"]}
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
