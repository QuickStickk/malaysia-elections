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
        check(not errors, f"no console errors on trend: {errors}")
        page.close()

        # no boundaries for Singapore 1963 -> grid fallback, not an error
        page, errors = open_page("/state/singapore/1963")
        check(page.locator(".map-svg .tile").count() == 51, "Singapore 1963 shows 51 tiles")
        check(not errors, f"no console errors on Singapore: {errors}")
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
