"""Build output/dashboard_v2.html - a simpler, single-file view (3 headlines + 4 weekly charts by default).

Embeds only pre-aggregated weekly values (weekly.csv complete weeks), the 6-week wellness stretches and
numbers read from weekly_trends.csv / monthly_summary.csv / weekly_correlations.csv. No raw activity records,
locations, hydration or identifiers; no external requests.
"""
import html, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pandas as pd
from common import OUT, TAB

HERE = Path(__file__).resolve().parent
wk = pd.read_csv(TAB / "weekly.csv", parse_dates=["week_start"], index_col="week_start"); wk = wk[wk.complete_week]
daily = pd.read_csv(TAB / "daily.csv", parse_dates=["date"])
tr = pd.read_csv(TAB / "weekly_trends.csv").set_index("measure")
st = pd.read_csv(TAB / "wellness_stretches.csv", parse_dates=["start_week", "end_week"]); st = st[st.window_weeks == 6].reset_index(drop=True)
ms = pd.read_csv(TAB / "monthly_summary.csv")
cr = pd.read_csv(TAB / "weekly_correlations.csv")

SERIES = [  # key, label, group, unit, short, decimals
    ("train_hours", "Training hours", "training", "per week", "h", 1),
    ("train_load", "Training load", "training", "Garmin units per week", "", 0),
    ("sessions_ge10min", "Sessions of 10+ min", "training", "per week", "", 0),
    ("vo2max", "VO2max", "training", "ml/kg/min, estimate", "", 0),
    ("sleep_hours", "Sleep", "wellness", "hours per night", "h", 1),
    ("sleep_score", "Sleep score", "wellness", "0–100", "", 0),
    ("stress_avg", "Daily stress", "wellness", "0–100, lower = calmer", "", 0),
    ("sleep_stress", "Stress during sleep", "wellness", "0–100, lower = calmer", "", 0),
    ("rhr", "Resting heart rate", "wellness", "beats per minute", "bpm", 0),
    ("hrv_reliable", "HRV (from Oct 2025)", "wellness", "ms, higher = more recovered", "ms", 0),
    ("bb_high", "Body Battery (daily high)", "wellness", "0–100", "", 0),
    ("bb_wake", "Body Battery at wake-up", "wellness", "0–100", "", 0),
]
series = []
for k, label, g, unit, short, dec in SERIES:
    v = wk[k]; valid = v.dropna()
    first, last = valid.iloc[:8].mean(), valid.iloc[-8:].mean()
    if k in tr.index and not pd.isna(tr.loc[k, "first_8wk_mean"]) and len(valid) == 83:
        assert abs(first - tr.loc[k, "first_8wk_mean"]) < 1e-6 and abs(last - tr.loc[k, "last_8wk_mean"]) < 1e-6, k
    p = lambda x: f"{x:.{dec}f}"
    change = f"first 8 weeks {p(first)} → last 8 weeks {p(last)}"
    series.append(dict(key=k, label=label, group=g, unit=unit, short=short, dec=dec, change=change,
                       values=[None if pd.isna(x) else round(float(x), 6) for x in v]))

widx = {d: i for i, d in enumerate(wk.index)}
stretches = [dict(start_i=widx[r.start_week], end_i=widx[r.end_week], dir="improving" if "improving" in r.direction else "worsening") for _, r in st.iterrows()]

fmt = lambda d: f"{d.day} {d.strftime('%B %Y')}"
span = f"{fmt(daily.date.min())} to {fmt(daily.date.max())} · {len(wk)} complete weeks shown"
mv = lambda m, c: float(ms[(ms.month == m) & (ms.measure == c)]["mean"].iloc[0])
sh, th = tr.loc["sleep_hours"], tr.loc["train_hours"]
lin = cr[(cr.variant == "main") & (cr.detrend == "linear")]
best = lin.loc[lin.rho.abs().idxmax()]
lab = {k: l for k, l, *_ in SERIES}
direction = "lower" if best.rho < 0 else "higher"
cards = [
    dict(tag="Sleep", head=f"Sleep fell from {sh.first_8wk_mean:.1f} to {sh.last_8wk_mean:.1f} hours a night",
         body="Average of the first 8 weeks compared with the last 8. This is the clearest long-term change in the data."),
    dict(tag="Training", head="Training stayed roughly the same overall",
         body=f"{th.first_8wk_mean:.1f} hours a week at the start, {th.last_8wk_mean:.1f} at the end, with a busier stretch in July–August 2026 ({mv('2026-07','train_hours'):.1f} and {mv('2026-08','train_hours'):.1f} h/week)."),
    dict(tag="Together?", head="No reliable week-to-week link between training and wellness",
         body=f"The strongest hint: weeks with more {lab[best.training].lower()} tended to have {direction} {lab[best.wellness].lower()}. It is weak and could easily be chance given how many pairs were compared ({len(lin)}); {int(lin.supported.sum())} held up after correction."),
]

out_html = []
for line in (OUT / "data_disclaimer.md").read_text().splitlines():
    line = line.rstrip()
    if not line or line.startswith("#"): continue
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html.escape(line.lstrip("- ").strip(), quote=False))
    out_html.append(("<li>%s</li>" if line.startswith("- ") else "<p>%s</p>") % t)
notes = re.sub(r"((?:<li>.*?</li>)+)", r"<ul>\1</ul>", "".join(out_html))

data = dict(weeks=[d.strftime("%Y-%m-%d") for d in wk.index], series=series, stretches=stretches, cards=cards, span=span,
            defaults=["train_hours", "sleep_hours", "stress_avg", "bb_high"])
blob = json.dumps(data, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
page = (HERE / "dashboard_v2_template.html").read_text().replace("/*__DATA__*/", blob).replace("<!--__NOTES__-->", notes)
(OUT / "dashboard_v2.html").write_text(page, encoding="utf-8")
print(f"dashboard_v2.html {len(page)/1024:.0f} KB"); [print("-", c["head"], "|", c["body"]) for c in cards]
