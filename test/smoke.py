#!/usr/bin/env python3
"""Browser smoke test: python3 test/smoke.py [site_dir]  (default: repo root).

Serves the folder over HTTP, opens a few real pages in headless Chromium and
fails on console errors or missing UI. Set CHROME_PATH to use a system Chrome.
Needs: pip install playwright && playwright install chromium
"""
import http.server
import os
import socketserver
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent).resolve()


class Quiet(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(ROOT), **k)

    def log_message(self, *a):
        pass


def main() -> int:
    server = socketserver.TCPServer(("127.0.0.1", 0), Quiet)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}/"
    failures = []

    def check(cond, msg):
        if not cond:
            failures.append(msg)

    with sync_playwright() as p:
        opts = {"args": ["--no-sandbox"]}
        if os.environ.get("CHROME_PATH"):
            opts["executable_path"] = os.environ["CHROME_PATH"]
        browser = p.chromium.launch(**opts)

        def open_page(hash_, width=1300, height=900):
            page = browser.new_page(viewport={"width": width, "height": height})
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.goto(base + "#" + hash_)
            page.wait_for_selector("button.bar", state="attached", timeout=15000)
            page.wait_for_timeout(800)
            return page, errors

        # federal: bars, map or grid, coalition, seat card
        page, errors = open_page("/federal/2022")
        check(page.locator("button.bar").count() >= 4, "federal 2022 shows party bars")
        check(page.locator("#heroTitle").inner_text().startswith("15th"), "hero title names GE15")
        check(page.locator(".map-svg .seat").count() >= 200, "map draws at least 200 seats")
        page.click("button.bar >> nth=0")
        check(page.locator("#coalition").is_visible(), "selecting a bar opens the coalition box")
        check("g=" in page.evaluate("location.hash"), "coalition is saved in the URL")
        page.click(".seat-row >> nth=0")
        check(page.locator("#card").is_visible(), "clicking a seat opens its card")
        check(page.locator("#card .cand").count() >= 2, "card lists candidates")
        page.keyboard.press("Escape")
        check(not page.locator("#card").is_visible(), "Escape closes the card")
        check("222 of 222" in page.locator("#mapNote").inner_text(), "every 2022 seat has a shape, Labuan included")
        check("moved closer" in page.locator("#mapNote").inner_text(), "compact layout moves the peninsula (Labuan must not block it)")
        paper = "getComputedStyle(document.body).backgroundColor"
        before = page.evaluate(paper)
        page.click("#themeToggle")
        after = page.evaluate(paper)
        page.reload()
        page.wait_for_selector("button.bar", state="attached", timeout=15000)
        check(before != after and page.evaluate(paper) == after, "the theme switch changes the page and is remembered")
        check(not errors, f"no console errors on federal page: {errors}")
        page.close()

        # state + comparison
        page, errors = open_page("/state/sarawak/2021?cmp=2016")
        check("different party" in page.locator("#changed").inner_text(), "comparison panel renders")
        check(page.locator("button.bar").count() >= 3, "state page shows bars")
        check(not errors, f"no console errors on state page: {errors}")
        page.close()

        # trend
        page, errors = open_page("/state/sabah/2020?tab=trend")
        page.wait_for_selector("#trendChart svg", timeout=15000)
        check(page.locator("#trendChart .col").count() >= 10, "trend chart has a column per election")
        check(page.locator("#trendChart .tick").count() == page.locator("#trendChart .col").count(), "every column marks its majority")
        check(not errors, f"no console errors on trend: {errors}")
        page.close()

        # 1964: the unelected MPs are listed there and on no other election
        page, errors = open_page("/federal/1964")
        page.click("#unelected summary")
        check(page.locator("#unelected li").count() == 62, "1964 lists every unelected member")
        check("Lee Kuan Yew" in page.locator("#unelected").inner_text(), "Singapore's members are named")
        page.select_option("#yearSelect", "1969")
        page.wait_for_function("document.getElementById('unelected').hidden")
        check(not errors, f"no console errors on the 1964 list: {errors}")
        page.close()

        # Singapore 1963: estimated borders, labelled and credited
        page, errors = open_page("/state/singapore/1963")
        check(page.locator(".map-svg path.seat").count() == 51, "Singapore 1963 draws 51 seat shapes")
        check("estimates" in page.locator("#mapNote").inner_text(), "Singapore borders are labelled as estimates")
        check(not errors, f"no console errors on Singapore: {errors}")
        page.close()

        # source rows without a constituency code (1954/55 tables): shown honestly, selectable by internal id
        page, errors = open_page("/state/johor/1954")
        check(page.locator(".seat-row .code.missing").count() >= 1, "Johor 1954 marks seats with no source code")
        check("Seat " not in page.locator("#seatList").inner_text(), "no synthetic 'Seat N' code is displayed")
        page.click(".seat-row >> nth=0")
        check(page.locator("#card").is_visible(), "a code-less seat opens its card")
        sel = page.evaluate("new URLSearchParams(location.hash.split('?')[1] || '').get('sel')")
        check(bool(sel) and sel.startswith("row-"), f"selection uses the internal id (got {sel!r})")
        check(not errors, f"no console errors on Johor 1954: {errors}")
        page.close()

        # legacy 'Seat N' share links keep working
        page, errors = open_page("/state/selangor/1955?sel=Seat%207")
        page.wait_for_timeout(500)
        check(page.locator("#card").is_visible(), "legacy Seat N link opens the matching seat")
        check("row-7" in page.evaluate("location.hash"), "legacy id is migrated to row-7 in the URL")
        check(not errors, f"no console errors on legacy link: {errors}")
        page.close()

        # comparing with a LATER election: same number of changed seats as the forward comparison
        def changed_text(hash_):
            pg, errs = open_page(hash_)
            pg.wait_for_selector("#changed", state="attached", timeout=15000)
            text = pg.locator("#changed").inner_text()
            check(not errs, f"no console errors on {hash_}: {errs}")
            pg.close()
            return text
        fwd = changed_text("/federal/2022?cmp=2018")
        rev = changed_text("/federal/2018?cmp=2022")
        import re as _re
        check(_re.search(r"\d+", fwd) and _re.findall(r"\d+", fwd)[:1] == _re.findall(r"\d+", rev)[:1],
              f"reverse comparison reports the same changed-seat count (forward {fwd[:60]!r}, reverse {rev[:60]!r})")

        # party view and the seat grid
        page, errors = open_page("/federal/2022?mode=party")
        check(page.locator("button.bar").count() >= 8, "party view lists individual parties")
        check(not errors, f"no console errors in party view: {errors}")
        page.close()
        page, errors = open_page("/federal/2022?view=grid")
        check(page.locator(".map-svg .tile").count() >= 200, "grid view draws one tile per seat")
        check(not errors, f"no console errors in grid view: {errors}")
        page.close()

        # documentation pages are real HTML (GitHub Pages serves .md as a download)
        if (ROOT / "methodology" / "data-sources.html").is_file():
            page = browser.new_page()
            page.goto(base + "methodology/data-sources.html")
            check(page.locator("h1").count() == 1, "rendered methodology page has a heading")
            check(page.locator("a.back").count() == 1, "rendered docs link back to the map")
            page.close()
            page = browser.new_page()
            page.goto(base + "DATA_LICENSE.html")
            page.click("a.back")
            page.wait_for_selector("button.bar", state="attached", timeout=15000)
            check(page.url.split("#")[0] == base, f"top-level doc's back link returns to the map (landed on {page.url})")
            page.close()

        # a slow election that the reader has already left must not replace what is on screen
        page, errors = open_page("/federal/2022")
        held = []
        page.route("**/data/build/federal/2018.json", lambda route: held.append(route))
        page.evaluate("location.hash = '#/federal/2018'")
        page.wait_for_timeout(300)
        page.evaluate("location.hash = '#/federal/2022'")
        page.wait_for_timeout(300)
        for route in held:
            route.continue_()
        page.wait_for_timeout(800)
        page.click(".seat-row >> nth=0")
        card = page.locator("#card .sub").first.inner_text()
        check(held and "2022" in card and "2018" not in card, f"a late download does not replace the current election (card: {card!r})")

        check(not errors, f"no console errors while navigating: {errors}")
        page.close()

        # a link that only switches to the history tab draws the chart
        page, errors = open_page("/federal/2022")
        page.evaluate("location.hash = '#/federal/2022?tab=trend'")
        page.wait_for_timeout(800)
        check(page.locator("#trendChart svg").count() == 1, "changing only the tab in the URL draws the trend chart")
        page.close()

        # "Show on map" pressed before the boundaries have arrived
        page = browser.new_page(viewport={"width": 1300, "height": 900})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        stalled = []
        page.route("**/data/boundaries/catalogue.json", lambda route: stalled.append(route))
        page.goto(base + "#/federal/2022")
        page.wait_for_selector(".seat-row", timeout=15000)
        page.click(".seat-row >> nth=0")
        page.click("#card [data-action='zoom']")
        page.wait_for_timeout(300)
        check(not errors, f"'Show on map' is safe while the map is loading: {errors}")
        for route in stalled:
            route.abort()
        page.close()

        # phone width: no horizontal overflow
        page, errors = open_page("/federal/2018", width=390, height=800)
        overflow = page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth + 1")
        check(not overflow, "no horizontal scrolling at 390px")
        page.close()
        browser.close()

    server.shutdown()
    for f in failures:
        print("FAIL:", f)
    print("smoke test:", "FAILED" if failures else "passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
