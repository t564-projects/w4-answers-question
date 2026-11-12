"""Browser smoke test for dashboard_v2.html (desktop + phone). Usage: 12_test_dashboard_v2.py [screenshot_dir]"""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
OUT = Path(__file__).resolve().parents[1] / "output" / "dashboard_v2.html"
shots = Path(sys.argv[1]) if len(sys.argv) > 1 else None
bad = []
with sync_playwright() as p:
    br = p.chromium.launch(channel="chrome")
    for name, vp, touch in (("desktop", dict(width=1280, height=900), False), ("phone", dict(width=390, height=844), True)):
        ctx = br.new_context(viewport=vp, has_touch=touch); pg = ctx.new_page()
        errs, ext = [], []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("request", lambda r: ext.append(r.url) if not r.url.startswith("file:") else None)
        pg.goto(OUT.as_uri()); pg.wait_for_timeout(300)
        n = pg.locator(".panel").count()
        ov = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        print(name, "panels", n, "overflow", ov, "errors", errs, "external", ext)
        if n != 4 or ov > 0 or errs or ext: bad.append(name)
        box = pg.locator("#panels svg").first.bounding_box()
        pg.evaluate("window.scrollTo(0, 0)"); pg.locator("#panels").scroll_into_view_if_needed(); box = pg.locator("#panels svg").first.bounding_box()
        (pg.touchscreen.tap if touch else pg.mouse.move)(box["x"] + box["width"] * .6, box["y"] + 40)
        tip = pg.locator("#tip"); print(" tooltip:", tip.inner_text().replace("\n", " | ") if tip.is_visible() else "NOT VISIBLE")
        if not tip.is_visible(): bad.append(name + " tip")
        pg.click("#range button[data-r='6']"); n6 = pg.locator(".panel").count()
        pg.check("#showStr"); pg.wait_for_timeout(100)
        pg.locator("summary", has_text="other measures").click(); pg.locator(".chip", has_text="HRV").click()
        print(" after filters panels", pg.locator(".panel").count(), "legend:", pg.inner_text("#legendNote")[:40])
        if shots:
            pg.click("#range button[data-r='0']"); pg.uncheck("#showStr")
            pg.locator(".chip", has_text="HRV").click()
            pg.screenshot(path=str(shots / f"v2_{name}.png"), full_page=True)
        ctx.close()
    br.close()
print("FAIL" if bad else "OK", bad)
