"""Build output/dashboard.html (timeline + months + relationships) - a single self-contained file.

Embeds ONLY pre-aggregated tables: weekly.csv (complete weeks), weekly_trends.csv, wellness_stretches.csv (6-week windows),
monthly_summary.csv, monthly_direction_*.csv, weekly_correlations.csv, weekly_lag.csv, robustness_summary.csv
and the text of output/data_disclaimer.md. No per-activity records, no locations,
no identifiers, no external requests.
"""
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
import pandas as pd
from common import OUT, TAB

HERE = Path(__file__).resolve().parent
wk = pd.read_csv(TAB / "weekly.csv", parse_dates=["week_start"], index_col="week_start")
wk = wk[wk.complete_week]
daily = pd.read_csv(TAB / "daily.csv", parse_dates=["date"])
trends = pd.read_csv(TAB / "weekly_trends.csv").set_index("measure")
st = pd.read_csv(TAB / "wellness_stretches.csv", parse_dates=["start_week", "end_week"])
st = st[st.window_weeks == 6].reset_index(drop=True)
ms = pd.read_csv(TAB / "monthly_summary.csv")

# key, label, group, unit, short_unit, better, decimals, step-line
SERIES = [
    ("train_hours", "Training hours", "training", "hours per week", "h/wk", None, 1, False),
    ("train_load", "Training load", "training", "Garmin load units per week", "load/wk", None, 0, False),
    ("sessions_ge10min", "Sessions ≥10 min", "training", "sessions of 10+ minutes per week", "per wk", None, 0, False),
    ("sessions", "All sessions", "training", "all sessions per week (includes very short ones)", "per wk", None, 0, False),
    ("vo2max", "VO2max", "training", "ml/kg/min, whole-number estimate", "ml/kg/min", None, 0, True),
    ("sleep_hours", "Sleep hours", "wellness", "hours asleep per night, weekly mean", "h", "up", 1, False),
    ("sleep_score", "Sleep score", "wellness", "Garmin score 0–100, weekly mean", "score", "up", 1, False),
    ("sleep_stress", "Sleep stress", "wellness", "stress during sleep 0–100, weekly mean", "0–100", "down", 1, False),
    ("stress_avg", "Daily stress", "wellness", "Garmin all-day stress 0–100, weekly mean", "0–100", "down", 1, False),
    ("rhr", "Resting heart rate", "wellness", "beats per minute, weekly mean", "bpm", "down", 1, False),
    ("hrv_reliable", "HRV", "wellness", "overnight HRV in ms, weekly mean", "ms", "up", 1, False),
    ("bb_high", "Body Battery high", "wellness", "daily peak 0–100, weekly mean", "0–100", "up", 1, False),
    ("bb_wake", "Body Battery at wake", "wellness", "at wake-up 0–100, weekly mean", "0–100", "up", 1, False),
]
series = []
for key, label, group, unit, short, better, dec, step in SERIES:
    vals = [None if pd.isna(v) else round(float(v), 6) for v in wk[key]]
    series.append(dict(key=key, label=label, group=group, unit=unit, short_unit=short, better=better, dec=dec, step=step, values=vals))

tr = {}
for k in [s[0] for s in SERIES]:
    r = trends.loc[k]
    tr[k] = dict(rho=round(float(r.spearman_vs_time), 6), ci_lo=round(float(r.ci_lo), 6), ci_hi=round(float(r.ci_hi), 6), n_weeks=int(r.n_weeks))

widx = {d: i for i, d in enumerate(wk.index)}
stretches = []
for _, r in st.iterrows():
    z = lambda v: None if pd.isna(v) else round(float(v), 3)
    stretches.append(dict(id=int(r.stretch), start_i=widx[r.start_week], end_i=widx[r.end_week], dir="improving" if "improving" in r.direction else "worsening",
                          n_weeks=int(r.n_weeks), exceeds_8=bool(r.exceeds_8_weeks),
                          agreement_txt=f"{round(100 * r.agreement)}% of {int(r.n_measures)} measures agree",
                          hours_during_z=z(r.train_hours_during_z), hours_before_z=z(r.train_hours_before4w_z),
                          load_during_z=z(r.train_load_during_z), load_before_z=z(r.train_load_before4w_z)))

fmt = lambda d: f"{d.day} {d.strftime('%B %Y')}"
d0, d1 = daily.date.min(), daily.date.max()
first_wk, last_wk_end = wk.index.min(), wk.index.max() + pd.Timedelta(days=6)
span_text = f"{fmt(d0)} to {fmt(d1)} ({len(wk)} complete weeks)"
edge_note = (f"Only complete Monday–Sunday weeks are plotted ({first_wk.day} {first_wk.strftime('%b %Y')} to {last_wk_end.day} {last_wk_end.strftime('%b %Y')}). "
             f"The first {(first_wk - d0).days} days and last {(d1 - last_wk_end).days} days of data are not shown.")
mv = lambda m, c: float(ms[(ms.month == m) & (ms.measure == c)]["mean"].iloc[0])
sh, th = trends.loc["sleep_hours"], trends.loc["train_hours"]
stands = [
    f"Sleep: average sleep fell from {sh.first_8wk_mean:.1f} hours a night in the first 8 weeks to {sh.last_8wk_mean:.1f} in the last 8 weeks, a clear downward drift over the whole period.",
    f"Training hours were about the same at the start and end ({th.first_8wk_mean:.1f} vs {th.last_8wk_mean:.1f} hours a week), with a bump to {mv('2026-07','train_hours'):.1f} and {mv('2026-08','train_hours'):.1f} hours a week in July and August 2026.",
    f"Wellness measures rose and fell together in {len(stretches)} multi-week stretches (shaded). Several of these measures overlap heavily, so this is closer to one or two signals than eight.",
]

# ---------------------------------------------------------------- months (stage 2)
keys = [x[0] for x in SERIES]
mlong = pd.read_csv(TAB / "monthly_summary.csv")
mdl = pd.read_csv(TAB / "monthly_direction_long.csv")
mds = pd.read_csv(TAB / "monthly_direction_summary.csv")
month_ids = sorted(mlong.month.unique())
nn = lambda v: None if pd.isna(v) else round(float(v), 6)
months = []
for m in month_ids:
    per = pd.Period(m)
    rowm = mlong[(mlong.month == m) & (mlong.measure == "train_hours")].iloc[0]
    months.append(dict(id=m, label=per.strftime("%b %Y"), short=per.strftime("%b"), yr=per.strftime("%y"), partial=bool(rowm.partial_month),
                       days=int(rowm.n_days), start=per.start_time.strftime("%Y-%m-%d"), end=per.end_time.strftime("%Y-%m-%d")))
full_ids = [m["id"] for m in months if not m["partial"]]
mseries = {}
for k in keys:
    g = mlong[mlong.measure == k].set_index("month").reindex(month_ids)
    full = g.loc[full_ids, "mean"].dropna()
    mu, sd = full.mean(), full.std()
    mseries[k] = dict(mean=[nn(v) for v in g["mean"]], sd=[nn(v) for v in g["sd"]], n=[int(v) for v in g["n_days"]],
                      z=[nn((v - mu) / sd) if not pd.isna(v) else None for v in g["mean"]], basis=str(g["spread_basis"].iloc[-3]).split(" ")[0],
                      mu=round(float(mu), 6), sdm=round(float(sd), 6), n_full=int(len(full)))
chg = {}
for k in keys:
    g = mdl[mdl.measure == k].set_index("month").reindex(month_ids)
    chg[k] = [None if pd.isna(r.change) else dict(c=round(float(r.change), 6), p=nn(r["pct_change"]), d=r.direction, wb=None if pd.isna(r.wellness_better_worse) else r.wellness_better_worse)
              for _, r in g.iterrows()]
mdir = {}
for _, r in mds.iterrows():
    mdir[r.month] = dict(t=r.training_hours_load, nb=int(r.n_wellness_better), nw=int(r.n_wellness_worse), nm=int(r.n_wellness_measured),
                         w=r.wellness_label, rel=r.relationship, part=bool(r.involves_partial_month))

# ---------------------------------------------------------------- relationships (stage 3)
cr = pd.read_csv(TAB / "weekly_correlations.csv")
lg = pd.read_csv(TAB / "weekly_lag.csv")
rb = pd.read_csv(TAB / "robustness_summary.csv")
TK = ["sessions_ge10min", "train_hours", "train_load", "vo2max"]
WK = [x[0] for x in SERIES if x[2] == "wellness"]
rr = lambda v: None if pd.isna(v) else round(float(v), 6)
stats = {m: {d: {} for d in ("raw", "lin")} for m in ("same", "next", "partial")}
for dname, dkey in (("raw", "raw"), ("linear", "lin")):
    for t in TK:
        for w in WK:
            c = cr[(cr.variant == "main") & (cr.detrend == dname) & (cr.training == t) & (cr.wellness == w)].iloc[0]
            l = lg[(lg.variant == "main") & (lg.detrend == dname) & (lg.training == t) & (lg.wellness == w)].iloc[0]
            kk = f"{t}|{w}"
            stats["same"][dkey][kk] = [rr(c.rho), rr(c.ci_lo), rr(c.ci_hi), rr(c.q_bh), int(c.n)]
            stats["next"][dkey][kk] = [rr(l.rho_lag1), rr(l.ci_lo_lag1), rr(l.ci_hi_lag1), rr(l.q_lag1), int(l.n_lag1)]
            stats["partial"][dkey][kk] = [rr(l.rho_lag1_partial), rr(l.ci_lo_lag1_partial), rr(l.ci_hi_lag1_partial), rr(l.q_lag1_partial), int(l.n_lag1)]
ROBCOLS = [("rho_raw", "Raw weekly values"), ("rho_linear_detrended", "Long-term trend removed (main)"), ("rho_loess_detrended", "Smoother trend removed (LOESS)"),
           ("rho_excl_partial_months", "Excluding partial months"), ("rho_hrv_era_only", "Only weeks from Oct 2025 (HRV era)"),
           ("rho_hrv_incl_onboarding", "HRV including onboarding weeks"), ("rho_sleep_hours_all", "Sleep hours incl. 31 fragmentary nights"),
           ("rho_sessions_raw", "All sessions instead of ≥10 min")]
rob = {f"{r.training}|{r.wellness}": dict({c: rr(r[c]) for c, _ in ROBCOLS}, survives=bool(r.survives_all_variants), supported=bool(r.supported_detrended)) for _, r in rb.iterrows()}
main_lin = cr[(cr.variant == "main") & (cr.detrend == "linear")]
lag_lin = lg[(lg.variant == "main") & (lg.detrend == "linear")]
best = main_lin.loc[main_lin.rho.abs().idxmax()]
lab = {x[0]: x[1] for x in SERIES}
relstands = [
    f"Of {len(main_lin)} training × wellness pairs, {int(main_lin.supported.sum())} are supported once we allow for the number of comparisons (same week, long-term trend removed).",
    f"The strongest is {lab[best.training].lower()} vs {lab[best.wellness].lower()}: ρ {best.rho:.2f} (95% range {best.ci_lo:.2f} to {best.ci_hi:.2f}, adjusted q = {best.q_bh:.3f}). Even this one does not clear the usual 0.05 bar.".replace("-", "−"),
    f"Looking at the following week instead, {int(lag_lin.ci_excludes_0_lag1.sum())} of {len(lag_lin)} ranges exclude 0 (vs {int(lag_lin.ci_excludes_0_lag0.sum())} for the same week), but none passes the correction. With this many comparisons, a few ranges missing 0 are expected by chance alone.",
]

# disclaimer: tiny markdown -> html (escape first, then allow **bold**)
paras, bullets = [], []
out_html = []
for line in (OUT / "data_disclaimer.md").read_text().splitlines():
    line = line.rstrip()
    if not line or line.startswith("#"):
        continue
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html.escape(line.lstrip("- ").strip(), quote=False))
    out_html.append(("<li>%s</li>" if line.startswith("- ") else "<p>%s</p>") % t)
disc = "".join(out_html)
disc = re.sub(r"((?:<li>.*?</li>)+)", r"<ul>\1</ul>", disc)

data = dict(weeks=[d.strftime("%Y-%m-%d") for d in wk.index], series=series, trends=tr, stretches=stretches, stands=stands,
            months=months, mseries=mseries, chg=chg, mdir=mdir, stats=stats, rob=rob, robcols=[[c, l] for c, l in ROBCOLS], relstands=relstands,
            tkeys=TK, wkeys=WK, meta=dict(span_text=span_text, edge_note=edge_note))
blob = json.dumps(data, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
page = (HERE / "dashboard_template.html").read_text().replace("/*__DATA__*/", blob).replace("<!--__DISCLAIMER__-->", disc)
(OUT / "dashboard.html").write_text(page, encoding="utf-8")
print(f"dashboard.html: {len(page)/1024:.0f} KB, {len(wk)} weeks, {len(series)} series, {len(stretches)} stretches")
print(span_text); print(edge_note)
for s in stands: print("-", s)
