"""Check dashboard.html against the CSV tables: embedded data, tooltip values, drawn geometry, text, privacy scan.
Writes tables/dashboard_check.csv and prints mismatches."""
import json, re, sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import numpy as np, pandas as pd
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
TAB = ROOT / "output" / "tables"
html_path = ROOT / "output" / "dashboard.html"
wk = pd.read_csv(TAB / "weekly.csv", parse_dates=["week_start"], index_col="week_start"); wk = wk[wk.complete_week]
tr = pd.read_csv(TAB / "weekly_trends.csv").set_index("measure")
st = pd.read_csv(TAB / "wellness_stretches.csv", parse_dates=["start_week", "end_week"]); st = st[st.window_weeks == 6].reset_index(drop=True)
rows = []
def rhu(v, dec):  # round half up, like JavaScript toFixed on exact halves
    return str(Decimal(repr(float(v))).quantize(Decimal(1).scaleb(-dec), rounding=ROUND_HALF_UP)).replace("-", "\u2212")
def chk(name, ok, detail=""): rows.append(dict(check=name, ok=bool(ok), detail=str(detail)))

with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)
    pg = b.new_context(viewport={"width": 1280, "height": 900}).new_page()
    pg.goto(html_path.as_uri()); pg.wait_for_selector("#panels svg")
    D = pg.evaluate("__dash.D")
    # 1. embedded data == CSV, every week x series
    bad = 0; n = 0
    chk("week list matches weekly.csv", D["weeks"] == [d.strftime("%Y-%m-%d") for d in wk.index], f"{len(D['weeks'])} weeks")
    for s in D["series"]:
        csv = wk[s["key"]].tolist()
        for a, c in zip(s["values"], csv):
            n += 1
            if (a is None) != pd.isna(c) or (a is not None and abs(a - c) > 1e-3): bad += 1
    chk("all embedded values equal weekly.csv", bad == 0, f"{n} values compared, {bad} mismatches")
    # 2. tooltip spot values at 5 weeks (raw + 4-wk avg)
    pg.click("text=Show all")           # all 13 panels so every measure is spot-checked
    pg.focus("#panels"); pg.keyboard.press("Home")
    spots = [0, 12, 40, 66, 82]; pos = 0; keyorder = [s["key"] for s in D["series"]]
    for i in spots:
        for _ in range(i - pos): pg.keyboard.press("ArrowRight")
        pos = i
        txt = pg.locator("#tip").inner_text().split("\n")
        wkd = wk.index[i]
        chk(f"tooltip date week {i}", wkd.strftime("%-d %b %Y") in txt[0], txt[0])
        rowsT = [t for t in txt[1:] if not t.startswith(("▲", "▼"))]
        # rows come as: value, label (unit), [· avg x]
        j = 0; found = {}
        vals = [t for t in rowsT]
        for s in D["series"]:
            v = wk[s["key"]].iloc[i]
            raw_txt = "no data" if pd.isna(v) else rhu(v, s['dec'])
            sm = wk[s["key"]].iloc[max(0, i - 3):i + 1].dropna()
            sm_txt = None if (len(sm) < 2 or pd.isna(v)) else rhu(sm.mean(), s['dec'])
            line_ok = raw_txt in vals and (sm_txt is None or ("· avg " + sm_txt) in vals)
            chk(f"tooltip {s['key']} week {i}", line_ok, f"expect {raw_txt}" + (f", avg {sm_txt}" if sm_txt else ""))
        # 3. geometry: cursor dot height vs the axis tick labels of the same panel (all panels)
        geo = pg.evaluate("""()=>[...document.querySelectorAll('#panels .panel')].map(p=>{
          const svg=p.querySelector('svg'); const ticks=[...svg.querySelectorAll('text')].filter(t=>t.getAttribute('text-anchor')==='end').map(t=>[parseFloat(t.textContent.replace('−','-')),parseFloat(t.getAttribute('y'))-4]);
          const dot=[...svg.querySelectorAll('circle')].pop(); return {ticks, cy: dot.getAttribute('display')==='none'?null:parseFloat(dot.getAttribute('cy'))};})""")
        for s, g in zip(D["series"], geo):
            v = wk[s["key"]].iloc[i]; sm = wk[s["key"]].iloc[max(0, i - 3):i + 1].dropna()
            if g["cy"] is None or len(g["ticks"]) < 2 or len(sm) < 2 or pd.isna(v): continue
            t = np.array(g["ticks"]); slope, icpt = np.polyfit(t[:, 0], t[:, 1], 1)
            exp_y = slope * sm.mean() + icpt
            chk(f"drawn point height {s['key']} week {i}", abs(exp_y - g["cy"]) < 0.6, f"dot {g['cy']:.1f}px vs expected {exp_y:.1f}px")
    # 4. text: trends, stands, stretch table, footnote
    page_text = pg.inner_text("body")
    for k, r in tr.iterrows():
        if k not in [s["key"] for s in D["series"]]: continue
        want = f"(ρ {r.spearman_vs_time:.2f}, 95% range {r.ci_lo:.2f} to {r.ci_hi:.2f}, {int(r.n_weeks)} weeks)".replace("-", "−")
        chk(f"trend text {k}", want in page_text, want)
    for s in D["stands"]: chk("stands text rendered", s in page_text)
    nums = {"7.2": tr.loc["sleep_hours", "first_8wk_mean"], "6.0": tr.loc["sleep_hours", "last_8wk_mean"], "6.3": tr.loc["train_hours", "first_8wk_mean"], "6.2": tr.loc["train_hours", "last_8wk_mean"]}
    for k, v in nums.items(): chk(f"stands number {k}", f"{v:.1f}" == k, f"table {v:.3f}")
    pg.click("#stretchDetails summary")
    srows = pg.evaluate("[...document.querySelectorAll('#stretchTable tbody tr')].map(r=>[...r.cells].map(c=>c.textContent))")
    chk("stretch table has 9 rows", len(srows) == len(st), len(srows))
    for r, (_, c) in zip(srows, st.iterrows()):
        z = lambda v: "–" if pd.isna(v) else (("+" if v >= 0 else "−") + f"{abs(v):.2f}")
        want = z(c.train_hours_during_z) + " / " + z(c.train_hours_before4w_z)
        chk(f"stretch {int(c.stretch)} hours z", r[4] == want, f"{r[4]} vs {want}")
        want = z(c.train_load_during_z) + " / " + z(c.train_load_before4w_z)
        chk(f"stretch {int(c.stretch)} load z", r[5] == want, f"{r[5]} vs {want}")
        chk(f"stretch {int(c.stretch)} start date", c.start_week.strftime("%-d %b %Y") in r[1], r[1])
        chk(f"stretch {int(c.stretch)} direction", ("improving" in r[3]) == ("improving" in c.direction), r[3])
    pg.locator("footer summary").click()
    md = (ROOT / "output" / "data_disclaimer.md").read_text()
    nb = len([l for l in md.splitlines() if l.startswith("- ")])
    chk("footnote bullets == disclaimer.md bullets", pg.locator("footer li").count() == nb, f"{nb}")
    b.close()

# 5. privacy / content scan of the file itself
raw = html_path.read_text()
chk("no external URLs except SVG namespace", set(re.findall(r"https?://[^\"' <]+", raw)) == {"http://www.w3.org/2000/svg"})
for pat in ["@gmail", "licafares", "Livia", "latitude", "longitude", "activityId", "hydration", "deviceId", "startLatitude"]:
    chk(f"file does not contain '{pat}'", pat.lower() not in raw.lower())
data_blob = json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>', raw, re.S).group(1).replace("<\\/", "</"))
chk("data keys are aggregate tables only", set(data_blob) == {"weeks", "series", "trends", "stretches", "stands", "meta", "months", "mseries", "chg", "mdir", "stats", "rob", "robcols", "relstands", "tkeys", "wkeys"}, sorted(data_blob))
chk("no per-activity rows (max 83 values per series)", all(len(s["values"]) == 83 for s in data_blob["series"]))

out = pd.DataFrame(rows); out.to_csv(TAB / "dashboard_check.csv", index=False)
print(f"{int(out.ok.sum())} of {len(out)} checks pass")
print(out[~out.ok].to_string() if (~out.ok).any() else "no mismatches")
