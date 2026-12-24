# Contributing

**If you know the Delta's fields**, the most useful thing is a check on the ground. Pick a square kilometre you know
and say what part of it was rice in the summer of 2026. Please do not name a farmer or give a field's place: this
project deliberately cannot use it.

**If you have a weather station or lysimeters** anywhere but Sakha, one summer of daily reference evapotranspiration
would fix the weakest link in the water numbers.

## Code

```bash
pip install -e ".[dev,mcp,sky]"
pytest
ruff check . && ruff format --check .
```

* **Numbers come from files.** `lab/page.py` writes the page's numbers and `lab/tables.py` the tables of the method.
  Run both and commit what they write; the checks refuse a difference.
* **A better way to find rice** is measured on `reference/readings_2026.csv`. Do not teach from those squares.
* **An assumption about water or salt** belongs in `water.py` or `plan.py` as a named constant with its source, and in
  the limits of `docs/METHOD.md`.
* **Nothing finer than a square kilometre** is published.

`python tests/browser_smoke.py` opens the page in a real browser (`pip install playwright` first).

Arabic and English on the page say the same thing.
