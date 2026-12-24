"""What the readmes and the method say must be what the numbers say."""

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٫٬", "0123456789.,")


@pytest.fixture(scope="module")
def data():
    text = (ROOT / "docs/data.js").read_text()
    return json.loads(text[len("window.NILE = ") : -2])


def numbers(name: str) -> str:
    return re.sub(r"\s+", " ", (ROOT / name).read_text().translate(DIGITS))


@pytest.mark.parametrize("name", ["README.md", "README.ar.md", "docs/METHOD.md"])
def test_the_main_figures(data, name):
    text = numbers(name)
    area, low, high = (f"{v / 1e6:.2f}" for v in data["delta"])
    if name != "docs/METHOD.md":
        for v in (area, low, high):
            assert v in text, v
        assert all(f"{v:.1f}" in text for v in data["spared"][1:])
        assert f"{data['methods']['right']['network']:.0%}"[:-1] in text
    beyond = data["delta"][0] - data["licence"]
    assert f"{beyond * 5000 / 1e9:.1f}" in text and f"{beyond * 9000 / 1e9:.1f}" in text
    assert f"{data['licence']:,}" in text
    assert str(data["readings"]) in text


def test_the_method_quotes_its_own_tables(data):
    text = numbers("docs/METHOD.md")
    q, m = data["quality"], data["methods"]
    for v in (q["rule"]["right"], q["map"]["right"], q["rule"]["found"], q["map"]["found"]):
        assert f"{v:.1%}" in text
    for v in m["right"].values():
        assert f"{v:.1%}" in text
    for v in (*data["unsure"], *data["by_hand"]):
        assert f"{v:,.0f}" in text
    assert f"{data['spared'][0]:.2f} billion" in text
    assert f"{data['drunk'][-1]:.2f} billion" in text


def test_every_picture_in_the_docs_exists():
    for name in ("README.md", "README.ar.md", "docs/index.html"):
        base = (ROOT / name).parent
        for src in re.findall(r'src="([^"]+)"', (ROOT / name).read_text()):
            assert (base / src).exists(), f"{name}: {src}"
