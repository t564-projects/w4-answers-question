"""Check the Months and Relationships tabs of dashboard.html against the CSV tables + interaction smoke tests.
Writes tables/dashboard_tabs_check.csv; prints mismatches."""
import re, sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import numpy as np, pandas as pd
from scipy import stats
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
TAB = ROOT / "output" / "tables"
url = (ROOT / "output" / "dashboard.html").as_uri()
rows = []
def chk(name, ok, detail=""): rows.append(dict(check=name, ok=bool(ok), detail=str(detail)))
def rhu(v, dec):
    q = Decimal(repr(float(v))).quantize(Decimal(1).scaleb(-dec), rounding=ROUND_HALF_UP)
    return str(abs(q) if q == 0 else q).replace("-", "\u2212")   # no negative zero, like the page

ms = pd.read_csv(TAB / "monthly_summary.csv"); mds = pd.read_csv(TAB / "monthly_direction_summary.csv")
cr = pd.read_csv(TAB / "weekly_correlations.csv"); lg = pd.read_csv(TAB / "weekly_lag.csv"); rb = pd.read_csv(TAB / "robustness_summary.csv")
wk = pd.read_csv(TAB / "weekly.csv", parse_dates=["week_start"], index_col="week_start"); wk = wk[wk.complete_week]
months = sorted(ms.month.unique())
partial = {m: bool(ms[(ms.month == m)].partial_month.iloc[0]) for m in months}
DEC = {"train_hours": 1, "train_load": 0, "sessions_ge10min": 0, "sessions": 0, "vo2max": 0, "sleep_hours": 1, "sleep_score": 1, "sleep_stress": 1,
       "stress_avg": 1, "rhr": 1, "hrv_reliable": 1, "bb_high": 1, "bb_wake": 1}
BETTER_DOWN = {"sleep_stress", "stress_avg", "rhr"}

with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)
    ctx = b.new_context(viewport={"width": 1280, "height": 900}); pg = ctx.new_page()
    errs = []; pg.on("console", lambda m: errs.append(m.text) if m.type in ("error", "warning") else None); pg.on("pageerror", lambda x: errs.append(str(x)))
    pg.goto(url); pg.wait_for_selector("#panels svg")
    D = pg.evaluate("__dash.D")
    # ============ MONTHS ============
    pg.click("#tabM"); pg.click("text=Show all"); pg.wait_for_timeout(200)
    cells = pg.evaluate("""[...document.querySelectorAll('td.c[data-k]')].map(td=>({k:td.dataset.k,m:+td.dataset.m,text:td.childNodes[0].textContent,bg:getComputedStyle(td).backgroundColor,miss:td.classList.contains('miss'),part:td.classList.contains('part')}))""")
    chk("heatmap has 13 x 20 cells", len(cells) == 260, len(cells))
    bad_val = bad_col = bad_part = 0
    for c in cells:
        m = months[c["m"]]; g = ms[(ms.month == m) & (ms.measure == c["k"])].iloc[0]
        if pd.isna(g["mean"]):
            if not c["miss"]: bad_val += 1
            continue
        dec = DEC[c["k"]]; shown = dec if dec > 0 else (1 if abs(g["mean"]) < 100 else 0)
        if c["text"] != rhu(g["mean"], shown): bad_val += 1
        full = ms[(ms.measure == c["k"]) & (~ms.partial_month)]["mean"].dropna()
        z = (g["mean"] - full.mean()) / full.std()
        r_, g_, b_ = [int(x) for x in re.findall(r"\d+", c["bg"])[:3]]
        if abs(z) >= 0.3 and ((z > 0) != (b_ > r_)): bad_col += 1
        if c["part"] != partial[m]: bad_part += 1
    chk("every cell text equals monthly_summary.csv mean", bad_val == 0, f"{bad_val} mismatches of {len(cells)}")
    chk("cell colour direction matches sign of z (neutral mode)", bad_col == 0, f"{bad_col} mismatches")
    chk("partial-month hatching only on Apr 2025 / Nov 2026", bad_part == 0, f"{bad_part}")
    strip = pg.evaluate("""[...document.querySelectorAll('td.s')].map(td=>td.textContent)""")
    n = len(months)
    GT = {"up": "▲", "down": "▼", "mixed/flat": "◆"}; GW = {"better": "▲", "worse": "▼", "mixed": "◆"}
    GR = lambda r: "=" if r.startswith("together") else ("≠" if r == "opposite" else "?")
    bad = 0
    for i, m in enumerate(months):
        if i == 0:
            exp = ["–"] * 3
        else:
            d = mds[mds.month == m].iloc[0]; exp = [GT[d.training_hours_load], GW[d.wellness_label], GR(d.relationship)]
        got = [strip[j * n + i] for j in range(3)]
        if got != exp: bad += 1
    chk("direction strips equal monthly_direction_summary.csv for all 20 months", bad == 0, f"{bad} months differ")
    txt = pg.inner_text("#mCounts")
    vc = mds.relationship.value_counts()
    chk("counts text (all months)", f"{vc['together (same sign)']} together, {vc['opposite']} opposite, {vc['unclear/mixed']} unclear" in txt, txt[:70])
    # range filter -> months in range
    pg.click("[data-range='26']"); pg.wait_for_timeout(150)
    weeks = pd.to_datetime(D["weeks"]); a, z_ = weeks[-26], weeks[-1] + pd.Timedelta(days=6)
    inr = [m for m in months if pd.Period(m).end_time.normalize() >= a and pd.Period(m).start_time <= z_]
    got_cols = pg.evaluate("[...document.querySelectorAll('table.heat thead th.ch')].length")
    chk("6-month range shows the right number of months", got_cols == len(inr), f"{got_cols} vs {len(inr)}")
    d2 = mds[mds.month.isin(inr)].relationship.value_counts()
    chk("counts text recomputed for 6-month range", f"{d2.get('together (same sign)',0)} together, {d2.get('opposite',0)} opposite, {d2.get('unclear/mixed',0)} unclear" in pg.inner_text("#mCounts"), pg.inner_text("#mCounts")[:70])
    pg.click("[data-range='all']")
    # colour mode: better/worse flips lower-is-better rows
    pg.click("#cBetter"); pg.wait_for_timeout(100)
    cb = pg.evaluate("""[...document.querySelectorAll('td.c[data-k]')].map(td=>({k:td.dataset.k,m:+td.dataset.m,bg:getComputedStyle(td).backgroundColor,miss:td.classList.contains('miss')}))""")
    bad = 0
    for c in cb:
        if c["miss"]: continue
        m = months[c["m"]]; g = ms[(ms.month == m) & (ms.measure == c["k"])].iloc[0]
        full = ms[(ms.measure == c["k"]) & (~ms.partial_month)]["mean"].dropna(); z = (g["mean"] - full.mean()) / full.std()
        if c["k"] in BETTER_DOWN: z = -z
        r_, g_, b_ = [int(x) for x in re.findall(r"\d+", c["bg"])[:3]]
        if abs(z) >= 0.3 and ((z > 0) != (b_ > r_)): bad += 1
    chk("better/worse mode flips colours for lower-is-better rows only", bad == 0, f"{bad} mismatches")
    pg.click("#cNeutral")
    # tooltip content
    td = pg.locator("td.c[data-k='sleep_hours'][data-m='19']"); td.hover(); pg.wait_for_timeout(100)
    tt = pg.inner_text("#mtip")
    chk("month tooltip shows partial flag, value, SD, previous-month change", all(s in tt for s in ["Nov 2026", "partial month", "12 days", "SD", "vs previous month"]), tt.replace("\n", " | ")[:140])
    # ============ RELATIONSHIPS ============
    pg.click("#tabR"); pg.wait_for_timeout(200)
    T = D["tkeys"]; W = D["wkeys"]; badn = badr = 0; checked = 0
    for mode in ("same", "next"):
        for detr in ("raw", "lin"):
            for t in T:
                for w in W:
                    pts = pg.evaluate("""([t,w,mode,detr])=>{const s=__dash.state;s.rel={t:t,w:w,mode:mode,detr:detr};__dash.render();return __dash.rel.points.map(p=>[p.i,p.x,p.y])}""", [t, w, mode, detr])
                    pts = np.array(pts)
                    row = (cr[(cr.variant == "main") & (cr.detrend == ("raw" if detr == "raw" else "linear")) & (cr.training == t) & (cr.wellness == w)].iloc[0] if mode == "same"
                           else lg[(lg.variant == "main") & (lg.detrend == ("raw" if detr == "raw" else "linear")) & (lg.training == t) & (lg.wellness == w)].iloc[0])
                    rho_t, n_t = (row.rho, row.n) if mode == "same" else (row.rho_lag1, row.n_lag1)
                    rho = stats.spearmanr(pts[:, 1], pts[:, 2])[0]; checked += 1
                    if len(pts) != n_t: badn += 1
                    if abs(rho - rho_t) > 0.005: badr += 1
    chk("scatter point counts equal the tables' n (128 plots)", badn == 0, f"{badn} mismatches of {checked}")
    chk("Spearman rho recomputed from plotted points equals table rho (128 plots)", badr == 0, f"{badr} mismatches of {checked} (tolerance 0.005)")
    # default view stat box + grid
    pg.evaluate("""()=>{__dash.state.rel={t:'train_hours',w:'stress_avg',mode:'same',detr:'lin'};__dash.render();}""")
    sb = pg.inner_text("#statbox")
    r0 = cr[(cr.variant == "main") & (cr.detrend == "linear") & (cr.training == "train_hours") & (cr.wellness == "stress_avg")].iloc[0]
    f2 = lambda v: rhu(v, 2)
    chk("stat box rho, CI, q, n", all(s in sb for s in [f"ρ = {f2(r0.rho)}", f"95% range {f2(r0.ci_lo)} to {f2(r0.ci_hi)}", f"adjusted q = {r0.q_bh:.3f}", f"n = {int(r0.n)} weeks"]), sb.replace("\n", " | ")[:160])
    chk("verdict wording for CI-excludes-0 but q>=0.05", "Suggestive only" in sb)
    pg.evaluate("""()=>{__dash.state.rel={t:'train_load',w:'rhr',mode:'same',detr:'lin'};__dash.render();}""")
    chk("verdict wording for CI includes 0", "No clear relationship" in pg.inner_text("#statbox"))
    pg.evaluate("""()=>{__dash.state.rel={t:'train_hours',w:'hrv_reliable',mode:'same',detr:'lin'};__dash.render();}""")
    chk("few-data-points badge on HRV pair (57 weeks)", "Few data points (57 weeks)" in pg.inner_text("#statbox"))
    # grid vs table in all 6 combos
    badg = 0
    for mode in ("same", "next", "partial"):
        for detr in ("raw", "lin"):
            pg.evaluate("""([mode,detr])=>{__dash.state.rel.mode=mode;__dash.state.rel.detr=detr;__dash.render();}""", [mode, detr])
            g = pg.evaluate("""[...document.querySelectorAll('#gridWrap button')].map(b=>b.textContent)""")
            k = 0
            for t in T:
                for w in W:
                    dn = "raw" if detr == "raw" else "linear"
                    if mode == "same":
                        c = cr[(cr.variant == "main") & (cr.detrend == dn) & (cr.training == t) & (cr.wellness == w)].iloc[0]; rho, lo, hi, q, n = c.rho, c.ci_lo, c.ci_hi, c.q_bh, c.n
                    else:
                        c = lg[(lg.variant == "main") & (lg.detrend == dn) & (lg.training == t) & (lg.wellness == w)].iloc[0]
                        sfx = "lag1" if mode == "next" else "lag1_partial"; rho, lo, hi, q, n = c["rho_" + sfx], c["ci_lo_" + sfx], c["ci_hi_" + sfx], c["q_" + sfx], c.n_lag1
                    ex = lo > 0 or hi < 0; sup = ex and q < 0.05; few = (w == "hrv_reliable") or n < 60
                    exp = rhu(rho, 2) + (" ✓" if sup else (" ◆" if ex else "")) + (" ▫" if few else "")
                    if g[k] != exp:
                        badg += 1; print("GRID MISMATCH", mode, detr, t, w, repr(g[k]), "expected", repr(exp), "rho", rho, "ci", lo, hi, "q", q, "n", n)
                    k += 1
    chk("grid cells (32 x 6 views) equal tables incl. markers", badg == 0, f"{badg} mismatches of 192")
    # robustness details
    pg.evaluate("""()=>{__dash.state.rel={t:'train_hours',w:'stress_avg',mode:'same',detr:'lin'};__dash.render();}""")
    rr = rb[(rb.training == "train_hours") & (rb.wellness == "stress_avg")].iloc[0]
    rtxt = pg.evaluate("document.querySelector('#statbox details').textContent")
    cols = ["rho_raw", "rho_linear_detrended", "rho_loess_detrended", "rho_excl_partial_months", "rho_hrv_era_only", "rho_hrv_incl_onboarding", "rho_sleep_hours_all", "rho_sessions_raw"]
    chk("robustness table values equal robustness_summary.csv", all(f2(rr[c]) in rtxt for c in cols), [f2(rr[c]) for c in cols])
    for s in D["relstands"]: chk("relationships 'what stands out' rendered", s in pg.inner_text("#relStands"))
    ms_ = cr[(cr.variant == "main") & (cr.detrend == "linear")]
    chk("0 pairs supported", int(ms_.supported.sum()) == 0 and "0 are supported" in D["relstands"][0])
    chk("console errors on desktop", errs == [], errs)
    ctx.close()

    # ============ interaction smoke on desktop + phone ============
    for name, vp, mob in [("desktop", {"width": 1280, "height": 900}, False), ("phone", {"width": 390, "height": 844}, True)]:
        ctx = b.new_context(viewport=vp, is_mobile=mob, has_touch=mob); pg = ctx.new_page(); errs = []
        pg.on("console", lambda m, e=errs: e.append(m.text) if m.type in ("error", "warning") else None); pg.on("pageerror", lambda x, e=errs: e.append(str(x)))
        pg.goto(url); pg.wait_for_selector("#panels svg")
        # tabs via keyboard
        pg.focus("#tabT"); pg.keyboard.press("ArrowRight"); chk(f"[{name}] arrow key switches to Months tab", pg.get_attribute("#tabM", "aria-selected") == "true")
        pg.keyboard.press("ArrowRight"); chk(f"[{name}] arrow key switches to Relationships tab", pg.get_attribute("#tabR", "aria-selected") == "true")
        chk(f"[{name}] chips hidden on Relationships, range note shown", pg.locator("#chips").is_hidden() and pg.locator("#relRangeNote").is_visible())
        # grid click selects pair
        pg.locator("#gridWrap button").nth(3 * 8 + 5).click()   # row 4 (VO2max), col 6 (HRV)
        chk(f"[{name}] grid click selects pair", pg.input_value("#selT") == "vo2max" and pg.input_value("#selW") == "hrv_reliable")
        pg.click("[data-mode='next']"); pg.click("[data-detr='raw']")
        chk(f"[{name}] mode + trend toggles update stat box", "following week" in pg.inner_text("#statbox"))
        pg.click("#relTableDetails summary"); chk(f"[{name}] points table rows == plotted points", pg.locator("#relTable tbody tr").count() == pg.evaluate("__dash.rel.points.length"))
        # scatter hover / tap
        pg.locator("#scatter").scroll_into_view_if_needed(); box = pg.locator("#scatter").bounding_box()
        pts = pg.evaluate("[...document.querySelectorAll('#scatter g circle')].map(c=>[+c.getAttribute('cx'),+c.getAttribute('cy')])")
        cx, cy = pts[10]
        if mob: pg.touchscreen.tap(box["x"] + cx, box["y"] + cy)
        else: pg.mouse.move(box["x"] + cx, box["y"] + cy)
        pg.wait_for_timeout(100); chk(f"[{name}] scatter tooltip appears on nearest point", pg.locator("#stip").is_visible() and "Week of" in pg.inner_text("#stip"))
        # selecting a range fades points
        pg.click("[data-range='13']"); pg.wait_for_timeout(100)
        faded = pg.evaluate("[...document.querySelectorAll('#scatter g circle')].filter(c=>c.getAttribute('opacity')==='0.25').length")
        chk(f"[{name}] range filter fades out-of-range points", faded > 0, f"{faded} faded")
        pg.click("[data-range='all']")
        # months tap/hover
        pg.click("#tabM"); pg.wait_for_timeout(150)
        c = pg.locator("td.c[data-k='train_hours'][data-m='13']"); c.scroll_into_view_if_needed()
        bx = c.bounding_box()
        if mob: pg.touchscreen.tap(bx["x"] + bx["width"] / 2, bx["y"] + bx["height"] / 2)
        else: pg.mouse.move(bx["x"] + bx["width"] / 2, bx["y"] + bx["height"] / 2)
        pg.wait_for_timeout(100); chk(f"[{name}] month cell tooltip", pg.locator("#mtip").is_visible() and "May 2026" in pg.inner_text("#mtip"), pg.inner_text("#mtip")[:40].replace("\n", " "))
        chk(f"[{name}] no page-level horizontal overflow (Months)", not pg.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth"))
        pg.click("#tabR"); chk(f"[{name}] no page-level horizontal overflow (Relationships)", not pg.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth"))
        pg.click("#tabT"); pg.wait_for_selector("#panels svg"); chk(f"[{name}] timeline still renders after tab round-trip", pg.locator("#panels .panel").count() == 6)
        chk(f"[{name}] no console errors", errs == [], errs)
        ctx.close()
    b.close()

# privacy / self-contained scan on the new file
raw = (ROOT / "output" / "dashboard.html").read_text()
chk("no external URLs except SVG namespace", set(re.findall(r"https?://[^\"' <]+", raw)) == {"http://www.w3.org/2000/svg"})
for pat in ["@gmail", "licafares", "Livia", "latitude", "longitude", "activityId", "hydration", "deviceId"]:
    chk(f"file does not contain '{pat}'", pat.lower() not in raw.lower())
out = pd.DataFrame(rows); out.to_csv(TAB / "dashboard_tabs_check.csv", index=False)
print(f"{int(out.ok.sum())} of {len(out)} checks pass")
print(out[~out.ok].to_string() if (~out.ok).any() else "no mismatches")
