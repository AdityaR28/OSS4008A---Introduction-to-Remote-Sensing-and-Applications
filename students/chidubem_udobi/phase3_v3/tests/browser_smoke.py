"""Run with a local dashboard and a Chromium executable.

Example: CHROMIUM=/usr/bin/chromium LIVE_CHECK=1 python tests/browser_smoke.py
"""
from pathlib import Path
import os

from playwright.sync_api import sync_playwright, expect

out = Path(os.getenv("SCREENSHOT_DIR", "work/screenshots"))
out.mkdir(parents=True, exist_ok=True)
base_url = os.getenv("DASHBOARD_URL", "http://localhost:3000/")
chromium = os.getenv("CHROMIUM")
live = os.getenv("LIVE_CHECK") == "1"
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=chromium, args=["--no-sandbox"])
    page = browser.new_page(viewport={"width": 1440, "height": 900}, accept_downloads=True)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("console", lambda msg: errors.append(msg.text) if "Traceback (most recent call last)" in msg.text else None)
    page.goto(base_url, wait_until="domcontentloaded")
    expect(page.locator(".leaflet-container")).to_have_count(1)
    page.wait_for_function("Array.from(document.images).some(img => img.classList.contains('leaflet-tile-loaded') && img.naturalWidth > 0)", timeout=20000)
    page.wait_for_function("document.querySelectorAll('.leaflet-tile-loaded').length >= 8", timeout=20000)
    page.wait_for_timeout(450)
    page.screenshot(path=out/"terra-ai-canada.png", animations="disabled")
    assert page.locator("#region option").count() == 14
    page.locator("#region").select_option("Yukon")
    expect(page.locator("#header-region")).to_have_text("Yukon")
    page.get_by_role("button", name="View All Canada").click()
    expect(page.locator("#header-region")).to_have_text("All of Canada")
    page.locator("#search").fill("45.31, -75.92")
    page.locator("#search").press("Enter")
    expect(page.locator("#coordinates")).to_have_text("45.31000°, -75.92000°")
    page.locator("#search").fill("Ottawa")
    page.locator("#search").press("Enter")
    expect(page.locator("#search-results").get_by_role("button").first).to_contain_text("Ottawa", timeout=16000)
    page.locator("#search-results").get_by_role("button").first.click()
    page.get_by_role("button", name="Draw rectangle").click()
    map_bounds = page.locator("#map").bounding_box()
    x, y = map_bounds["x"] + 320, map_bounds["y"] + 240
    page.mouse.move(x, y); page.mouse.down(); page.mouse.move(x+70, y+60, steps=8); page.mouse.up()
    expect(page.locator("#selection-info")).to_contain_text("RECTANGLE READY")
    page.get_by_text("Study areas & processing").click()
    page.locator("#archive").select_option("2")
    expect(page.locator("#count")).to_have_text("60")
    page.locator("#opacity").fill("0")
    expect(page.locator(".leaflet-overlay-pane path")).to_have_count(1)
    page.locator("#opacity").fill("80")
    expect(page.locator(".leaflet-overlay-pane path")).to_have_count(61)
    page.locator("#exports summary").click()
    with page.expect_download() as download:
        page.locator("#geojson").click()
    assert download.value.suggested_filename == "building-candidates.geojson"
    page.locator("#exports summary").click()
    page.get_by_role("button", name="Analytics").click()
    expect(page.get_by_text("Confidence distribution")).to_be_visible()
    page.locator(".chart-bar").first.click()
    expect(page.locator("#status-text")).to_contain_text("Confidence distribution")
    page.get_by_role("button", name="Ask assistant").click()
    page.get_by_role("button", name="Building results").click()
    expect(page.get_by_role("log")).to_contain_text("60 candidates")
    page.get_by_role("button", name="Homes AI").click()
    page.wait_for_timeout(1500)
    page.screenshot(path=out/"terra-ai-kanata-archive.png", animations="disabled")
    if live:
        page.locator("#pilot").click()
        page.locator("#detect").click()
        expect(page.locator("#status-text")).to_have_text("Analysis complete.", timeout=105000)
        assert int(page.locator("#count").inner_text()) > 0
        page.locator('[data-module="vegetation"]').click()
        page.locator("#vegetation").click()
        expect(page.locator("#status-text")).to_contain_text("no usable Earth Engine credentials", timeout=30000)
    page.get_by_role("button", name="Reset").click()
    expect(page.locator("#selection-info")).to_contain_text("DRAW A RECTANGLE")
    assert not errors, errors
    mobile = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    mobile.goto(base_url, wait_until="domcontentloaded")
    expect(mobile.locator("#map")).to_be_visible()
    expect(mobile.get_by_role("button", name="Homes AI")).to_be_visible()
    assert mobile.evaluate("document.documentElement.scrollWidth <= innerWidth")
    print("Desktop and mobile browser checks passed." + (" Live Ontario and Earth Engine auth checks passed." if live else ""))
