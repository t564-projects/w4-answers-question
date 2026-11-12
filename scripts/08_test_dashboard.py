"""Browser test of output/dashboard.html (Playwright + installed Chrome). Usage: python scripts/08_test_dashboard.py [screenshot_dir]"""
import json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
url = (ROOT / "output" / "dashboard.html").as_uri()
shots = Path(sys.argv[1]) if len(sys.argv) > 1 else None
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)
    for name, vp, mobile in [("desktop", {"width": 1280, "height": 900}, False), ("phone", {"width": 390, "height": 844}, True)]:
        ctx = b.new_context(viewport=vp, is_mobile=mobile, has_touch=mobile, device_scale_factor=2 if mobile else 1)
        pg = ctx.new_page(); errs, reqs = [], []
        pg.on("console", lambda m, e=errs: e.append(m.text) if m.type in ("error", "warning") else None)
        pg.on("pageerror", lambda x, e=errs: e.append("PAGEERROR " + str(x)))
        pg.on("request", lambda r, q=reqs: q.append(r.url))
        pg.goto(url); pg.wait_for_selector("#panels svg")
        r = {"console_errors": errs, "external_requests": [u for u in reqs if not u.startswith("file:")]}
        r["panels_default"] = pg.locator("#panels .panel").count()
        r["horizontal_overflow"] = pg.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth")
        r["min_font_px_svgtext"] = pg.evaluate("Math.min(...[...document.querySelectorAll('svg text')].map(t=>parseFloat(getComputedStyle(t).fontSize)))")
        if shots: pg.screenshot(path=str(shots / f"{name}_default.png"), full_page=True)
        # hover / touch cursor
        pg.locator("#panels svg").first.scroll_into_view_if_needed()
        box = pg.locator("#panels svg").first.bounding_box()
        if mobile: pg.touchscreen.tap(box["x"] + box["width"] * 0.6, box["y"] + 40)
        else: pg.mouse.move(box["x"] + box["width"] * 0.6, box["y"] + 40)
        pg.wait_for_timeout(100)
        r["tooltip_visible"] = pg.locator("#tip").is_visible()
        r["tooltip_text"] = pg.locator("#tip").inner_text() if r["tooltip_visible"] else ""
        if shots: pg.screenshot(path=str(shots / f"{name}_hover.png"), full_page=False)
        # range filter
        pg.click("[data-range='13']"); r["weeks_after_3mo"] = pg.evaluate("__dash.state.to-__dash.state.from+1")
        r["from_input"], r["to_input"] = pg.input_value("#dFrom"), pg.input_value("#dTo")
        if shots: pg.screenshot(path=str(shots / f"{name}_3mo.png"), full_page=True)
        pg.click("[data-range='all']")
        # chips: show all
        pg.click("text=Show all"); r["panels_all"] = pg.locator("#panels .panel").count()
        if shots: pg.screenshot(path=str(shots / f"{name}_all.png"), full_page=True)
        pg.click("text=Default six"); r["panels_back"] = pg.locator("#panels .panel").count()
        # raw mode, stretches off
        pg.click("#mRaw"); pg.click("#tStretch")
        r["stretch_rects_off"] = pg.locator("#panels svg rect[stroke]").count()
        pg.click("#tStretch"); pg.click("#mSmooth")
        # table + details
        pg.click("#tableDetails summary"); r["table_rows"] = pg.locator("#dataTable tbody tr").count()
        pg.click("#stretchDetails summary"); r["stretch_rows"] = pg.locator("#stretchTable tbody tr").count()
        # keyboard
        pg.focus("#panels"); pg.keyboard.press("End"); pg.keyboard.press("ArrowLeft")
        r["kbd_tooltip"] = pg.locator("#tip").inner_text().split("\n")[0]
        # footnote
        pg.locator("footer summary").click(); r["footnote_visible"] = pg.locator("footer ul").is_visible()
        if shots: pg.screenshot(path=str(shots / f"{name}_footnote.png"), full_page=True)
        # custom date range via inputs (min 4 weeks enforced)
        pg.fill("#dFrom", "2026-06-01"); pg.fill("#dTo", "2026-06-10"); pg.dispatch_event("#dTo", "change")
        r["weeks_after_short_custom"] = pg.evaluate("__dash.state.to-__dash.state.from+1")
        res[name] = r
        ctx.close()
    b.close()
print(json.dumps(res, indent=1, ensure_ascii=False))
