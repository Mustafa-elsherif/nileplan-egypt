"""Fill the tables of docs/METHOD.md from the numbers. Under a marker stand the two lines of the
table's head, which stay, and then rows, which belong to this script.

    python lab/tables.py [--check]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WAYS = {
    "pattern": "The pattern of 2026, shrunk to the licence",
    "sea": "All of it nearest the sea",
    "steady": "**Proposed**",
}


def rows() -> dict[str, list[str]]:
    text = (ROOT / "docs/data.js").read_text()
    d = json.loads(text.removeprefix("window.NILE = ").rstrip().removesuffix(";"))
    n = "{:,.0f}".format
    areas = []
    for p in sorted(d["parts"], key=lambda p: -p["rice"][0]):
        mid, low, high = map(n, p["rice"])
        areas.append(f"| {p['name']} | {n(p['licence'])} | {mid} | {low} to {high} |")
    v, a, b = d["delta"]
    areas.append(f"| **The Delta** | **{n(d['licence'])}** | **{n(v)}** | **{n(a)} to {n(b)}** |")
    ways = []
    for key, name in WAYS.items():
        w = d["ways"][key]
        water = f"{n(min(w['water']))} to {n(max(w['water']))}"
        cells = [water, n(w["regret"]), n(w["unwashed"]), n(w["again"]), n(w["blocks"])]
        ways.append(f"| {name} | " + " | ".join(cells) + " |")
    return {"areas": areas, "ways": ways}


def main() -> int:
    path = ROOT / "docs/METHOD.md"
    out, fresh = [], rows()
    lines = iter(path.read_text().split("\n"))
    for line in lines:
        out.append(line)
        name = line.removeprefix("<!-- ").removesuffix(" -->")
        if line.startswith("<!-- ") and name in fresh:
            out += [next(lines), next(lines), *fresh[name]]
            out.append(next(x for x in lines if not x.startswith("|")))
    text = "\n".join(out)
    if "--check" in sys.argv:
        same = text == path.read_text()
        print("the tables say what the numbers say" if same else "docs/METHOD.md is out of date")
        return 0 if same else 1
    path.write_text(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
