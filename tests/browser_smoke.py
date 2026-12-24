"""Open the page in a real browser, on a phone and a desktop, served and straight from the disk, in
both languages, and use everything on it.

    BROWSER_CHANNEL=chrome python tests/browser_smoke.py
"""

import os
import re
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright

DOCS = Path(__file__).resolve().parents[1] / "docs"


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def ink(page) -> int:
    """How many of the lattice's pixels are painted. Not to be asked of a page opened from disk."""
    return page.evaluate(
        """() => { const c = document.getElementById('lattice');
        const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
        let n = 0; for (let i = 3; i < d.length; i += 4) n += d[i] > 200; return n; }"""
    )


def walk(page, url: str, served: bool) -> None:
    wrong = []
    page.on("pageerror", lambda e: wrong.append(str(e)))
    page.on("console", lambda m: m.type == "error" and wrong.append(m.text))
    page.on("requestfailed", lambda r: wrong.append(r.url))
    page.goto(url)
    for lang, title, way in (
        ("ar", "كم شرب الأرز؟", "rtl"),
        ("en", "What did the rice drink?", "ltr"),
    ):
        if page.get_attribute("html", "lang") != lang:
            page.click("#lang")
        expect(page.locator("h1")).to_contain_text(title)
        assert page.get_attribute("html", "dir") == way
        wide = page.evaluate("document.documentElement.scrollWidth - innerWidth")
        assert wide <= 1, f"{lang}: the page is {wide} px wider than the screen"
        expect(page.locator("#three div")).to_have_count(3)
        expect(page.locator(".bar")).to_have_count(9)
        expect(page.locator("#ways tbody tr")).to_have_count(3)

    page.locator(".screen").scroll_into_view_if_needed()
    page.locator("#when").fill("0")  # also stops the film
    early = page.locator("#drunk").inner_text()
    expect(page.locator("#frame")).to_have_attribute("src", re.compile(r"season/00\.webp$"))
    page.locator("#when").fill("33")
    expect(page.locator("#date")).to_have_text("13 October 2026")
    assert page.locator("#drunk").inner_text() != early
    page.click("#play")  # from the end it starts again
    expect(page.locator("#play")).to_have_attribute("aria-pressed", "true")
    expect(page.locator("#when")).to_have_value("4", timeout=20_000)
    page.click("#play")
    expect(page.locator("#play")).to_have_attribute("aria-pressed", "false")

    grown = ink(page) if served else 0
    page.click("[data-view=next]")
    expect(page.locator("[data-view=next]")).to_have_attribute("aria-pressed", "true")
    page.wait_for_timeout(900)
    if served:
        assert 0.3 * grown < ink(page) < grown, "half the rice should leave a sparser lattice"
    box = page.locator("#lattice").bounding_box()
    page.mouse.move(box["x"] + box["width"] * 0.42, box["y"] + box["height"] * 0.33)
    expect(page.locator("#lattice-say")).to_contain_text("licensed")

    page.locator("#cover").fill("0")
    low = page.locator("#answer b").inner_text()
    page.locator("#cover").fill("100")
    high = page.locator("#answer b").inner_text()
    assert float(low.split()[0]) < float(high.split()[0])
    page.select_option("#where", "EG-DK")
    expect(page.locator("#answer")).to_contain_text("m³")

    blank = page.evaluate("[...document.images].filter((i) => !i.alt.trim()).length")
    assert blank == 0, "a picture has no description"
    assert not wrong, wrong


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=DOCS))
    Thread(target=server.serve_forever, daemon=True).start()
    served = f"http://127.0.0.1:{server.server_port}/"
    with sync_playwright() as p:
        channel = os.environ.get("BROWSER_CHANNEL")
        browser = p.chromium.launch(channel=channel, args=["--no-sandbox"])
        for width, height in ((390, 844), (1440, 900)):
            for url in (served, (DOCS / "index.html").as_uri()):
                page = browser.new_context(viewport={"width": width, "height": height}).new_page()
                walk(page, url, url == served)
                print(f"{width} px, {'served' if url == served else 'from disk'}: fine")
        still = browser.new_context(reduced_motion="reduce").new_page()
        still.goto(served)
        still.locator(".screen").scroll_into_view_if_needed()
        still.wait_for_timeout(700)
        expect(still.locator("#play")).to_have_attribute("aria-pressed", "false")
        print("motion turned off: the film waits to be asked")
        browser.close()


if __name__ == "__main__":
    main()
