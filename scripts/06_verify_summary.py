"""Re-check every number quoted in output/summary.md against output/tables/*.csv.

Each claim = (id, where it is used, value computed from a CSV, number as written in the summary, decimals).
Writes tables/summary_number_check.csv and prints FAIL lines.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
import pandas as pd
from common import TAB

r = lambda f, **k: pd.read_csv(TAB / f, **k)
ms, tr, cr, lg = r("monthly_summary.csv"), r("weekly_trends.csv").set_index("measure"), r("weekly_correlations.csv"), r("weekly_lag.csv")
st, nl, mx, er = r("wellness_stretches.csv"), r("stretch_null_rates.csv"), r("mix_monthly.csv"), r("mix_eras.csv")
dsum, ic = r("monthly_direction_summary.csv"), r("weekly_wellness_intercorr.csv", index_col=0)
rob, srob, wide = r("robustness_summary.csv"), r("stretches_robustness.csv"), r("audit_coverage_monthly_wide.csv")
mixall, unit, vol = r("audit_activity_mix_overall.csv").set_index("activity_group"), r("audit_unit_checks.csv"), r("audit_monthly_volume_check.csv")

M = lambda m, c, col="mean": float(ms[(ms.month == m) & (ms.measure == c)][col].iloc[0])
CR = lambda v, d, t, w, col: float(cr[(cr.variant == v) & (cr.detrend == d) & (cr.training == t) & (cr.wellness == w)][col].iloc[0])
LG = lambda t, w, col, v="main", d="linear": float(lg[(lg.variant == v) & (lg.detrend == d) & (lg.training == t) & (lg.wellness == w)][col].iloc[0])
S6 = lambda k, col: st[(st.window_weeks == 6) & (st.stretch == k)][col].iloc[0]
ER = lambda era, g, col: float(er[(er.era.str.startswith(era)) & (er.activity_group == g)][col].iloc[0])
T = lambda m, c: tr.loc[m, c]
main_lin = cr[(cr.variant == "main") & (cr.detrend == "linear")]
claims = []


def add(cid, actual, written, dec=1):
    claims.append((cid, actual, written, dec))


# --- headline 1 / section 3
for m, c, v in [("2026-05", "train_hours", 3.3), ("2026-07", "train_hours", 7.1), ("2026-08", "train_hours", 7.7), ("2026-09", "train_hours", 6.8),
                ("2026-10", "train_hours", 5.7), ("2026-11", "train_hours", 6.4), ("2025-05", "train_hours", 8.0), ("2025-06", "train_hours", 3.2),
                ("2025-04", "train_hours", 4.2), ("2025-10", "train_hours", 4.3), ("2025-11", "train_hours", 5.8), ("2026-01", "train_hours", 3.9),
                ("2026-03", "train_hours", 2.5), ("2026-04", "train_hours", 3.7),
                ("2026-05", "train_load", 249.7), ("2026-07", "train_load", 459.8), ("2026-08", "train_load", 465.6), ("2026-09", "train_load", 384.8),
                ("2026-10", "train_load", 383.8), ("2026-11", "train_load", 474.1), ("2025-10", "train_load", 325.7), ("2025-11", "train_load", 306.1),
                ("2026-01", "train_load", 211.4), ("2026-03", "train_load", 145.6),
                ("2025-10", "sessions", 10.6), ("2025-11", "sessions", 15.2), ("2026-04", "sessions", 17.7),
                ("2025-10", "sessions_ge10min", 7.9), ("2025-11", "sessions_ge10min", 10.0), ("2026-04", "sessions_ge10min", 6.3)]:
    add(f"monthly {c} {m}", M(m, c), v)
add("May 2025 total hours", M("2025-05", "train_hours", "total"), 35, 0)
for m in ["2025-06", "2025-07", "2025-08", "2025-09"]:
    pass
loads = [M(m, "train_load") for m in ["2025-06", "2025-07", "2025-08", "2025-09"]]
add("Jun-Sep 2025 load min", min(loads), 391, 0); add("Jun-Sep 2025 load max", max(loads), 473, 0)
ha = [M(m, "train_hours") for m in sorted(ms.month.unique()) if "2025-04" <= m <= "2025-09"]
add("Apr-Sep 2025 hours min", min(ha), 3.2); add("Apr-Sep 2025 hours max", max(ha), 8.0)
allh = ms[ms.measure == "train_hours"].set_index("month")["mean"]; alll = ms[ms.measure == "train_load"].set_index("month")["mean"]
add("lowest hours month is 2026-03", float(allh.idxmin() == "2026-03"), 1, 0); add("lowest load month is 2026-03", float(alll.idxmin() == "2026-03"), 1, 0)
v = ms[ms.measure == "vo2max"].set_index("month")["mean"]
add("vo2max lowest month Jul 2025", float(v.idxmin() == "2025-07"), 1, 0); add("vo2max low value", v.min(), 41.3)
add("vo2max highest month Oct 2026", float(v.idxmax() == "2026-10"), 1, 0); add("vo2max high value", v.max(), 44.6)
# trends
for m, col, v_, d in [("train_hours", "spearman_vs_time", 0.31, 2), ("train_hours", "ci_lo", -0.04, 2), ("train_hours", "ci_hi", 0.53, 2),
                      ("train_hours", "first_8wk_mean", 6.3, 1), ("train_hours", "last_8wk_mean", 6.2, 1),
                      ("train_load", "spearman_vs_time", -0.05, 2), ("train_load", "ci_lo", -0.38, 2), ("train_load", "ci_hi", 0.21, 2),
                      ("sessions", "first_8wk_mean", 6.6, 1), ("sessions", "last_8wk_mean", 15.8, 1), ("sessions", "spearman_vs_time", 0.59, 2),
                      ("sessions", "ci_lo", 0.31, 2), ("sessions", "ci_hi", 0.73, 2),
                      ("vo2max", "first_8wk_mean", 41.9, 1), ("vo2max", "last_8wk_mean", 44.4, 1), ("vo2max", "spearman_vs_time", 0.64, 2),
                      ("vo2max", "ci_lo", 0.23, 2), ("vo2max", "ci_hi", 0.83, 2),
                      ("sleep_hours", "first_8wk_mean", 7.2, 1), ("sleep_hours", "last_8wk_mean", 6.0, 1), ("sleep_hours", "spearman_vs_time", -0.46, 2),
                      ("sleep_hours", "ci_lo", -0.62, 2), ("sleep_hours", "ci_hi", -0.16, 2),
                      ("sleep_score", "first_8wk_mean", 72.9, 1), ("sleep_score", "last_8wk_mean", 67.7, 1), ("sleep_score", "spearman_vs_time", -0.25, 2),
                      ("sleep_score", "ci_lo", -0.45, 2), ("sleep_score", "ci_hi", 0.01, 2),
                      ("bb_high", "first_8wk_mean", 75.4, 1), ("bb_high", "last_8wk_mean", 63.8, 1), ("bb_high", "spearman_vs_time", -0.27, 2),
                      ("bb_high", "ci_lo", -0.49, 2), ("bb_high", "ci_hi", 0.01, 2),
                      ("rhr", "spearman_vs_time", -0.09, 2), ("hrv_reliable", "spearman_vs_time", -0.02, 2), ("stress_avg", "spearman_vs_time", 0.13, 2)]:
    add(f"trend {m} {col}", T(m, col), v_, d)
add("sessions_ge10 first8 (not quoted as 6.0->9.3; check 6.0)", T("sessions_ge10min", "first_8wk_mean"), 6.0)
add("hrv/rhr/stress CIs include 0", float(not tr.loc[["rhr", "hrv_reliable", "stress_avg"], "ci_excludes_0"].any()), 1, 0)
add("hours trend CI includes 0", float(not tr.loc["train_hours", "ci_excludes_0"]), 1, 0)
# mix
for era, g, col, v_ in [("A", "cycling", "sessions_share_pct", 33.6), ("B", "cycling", "sessions_share_pct", 63.6), ("A", "cycling", "hours_share_pct", 17.2),
                        ("B", "cycling", "hours_share_pct", 37.8), ("A", "cycling", "load_share_pct", 10.5), ("B", "cycling", "load_share_pct", 40.9),
                        ("A", "running", "load_share_pct", 63.1), ("B", "running", "load_share_pct", 42.7), ("A", "swimming", "hours_share_pct", 8.8),
                        ("B", "swimming", "hours_share_pct", 0.0), ("A", "strength", "hours_share_pct", 28.2), ("B", "strength", "hours_share_pct", 36.4),
                        ("B", "swimming", "sessions_per_week", 0.0)]:
    add(f"mix era {era} {g} {col}", ER(era, g, col), v_)
add("cramers v", er.cramers_v_sessions.iloc[0], 0.36, 2)
for g, col, v_ in [("cycling", "sessions", 49.9), ("cycling", "hours", 25.8), ("cycling", "load", 23.2)]:
    add(f"overall cycling share {col}", mixall.loc[g, col], v_)
# --- section 4 wellness monthly
for m, c, v_ in [("2025-07", "sleep_hours", 7.0), ("2025-08", "sleep_hours", 7.2), ("2025-10", "sleep_hours", 6.5), ("2026-09", "sleep_hours", 6.0), ("2026-10", "sleep_hours", 5.7),
                 ("2025-08", "sleep_score", 80.1), ("2025-10", "sleep_score", 66.1), ("2025-12", "sleep_score", 66.4), ("2026-09", "sleep_score", 67.5), ("2026-10", "sleep_score", 67.7),
                 ("2026-08", "stress_avg", 28.6), ("2025-12", "stress_avg", 38.5), ("2026-05", "stress_avg", 36.8),
                 ("2025-09", "rhr", 53.7), ("2026-06", "rhr", 60.1), ("2026-08", "rhr", 54.5),
                 ("2025-10", "hrv_reliable", 55.8), ("2026-02", "hrv_reliable", 61.6), ("2026-06", "hrv_reliable", 50.9), ("2026-08", "hrv_reliable", 63.5), ("2026-10", "hrv_reliable", 55.1),
                 ("2025-08", "bb_high", 86.3), ("2026-02", "bb_high", 84.9), ("2026-08", "bb_high", 85.4), ("2025-10", "bb_high", 59.8), ("2025-12", "bb_high", 59.4), ("2026-10", "bb_high", 62.8)]:
    add(f"monthly {c} {m}", M(m, c), v_)
sh = ms[ms.measure == "sleep_hours"].set_index("month")["mean"]
add("sleep hours Oct 2026 is lowest month overall", float(sh.idxmin() == "2026-10"), 1, 0)
sr = ms[(ms.measure == "stress_avg")].set_index("month")["mean"]
add("stress lowest Aug 2026 / highest Dec 2025", float(sr.idxmin() == "2026-08" and sr.idxmax() == "2025-12"), 1, 0)
rh = ms[(ms.measure == "rhr") & (ms.month != "2025-04") & (ms.month != "2026-11")].set_index("month")["mean"]
add("rhr full-month lowest Sep 2025 / highest Jun 2026", float(rh.idxmin() == "2025-09" and rh.idxmax() == "2026-06"), 1, 0)
# --- stretches
nine = st[st.window_weeks == 6]
add("number of 6-wk stretches", len(nine), 9, 0); add("all stretches >=6 weeks", float((nine.n_weeks >= 6).all()), 1, 0)
exp = {1: ("2025-04-07", "improving"), 2: ("2025-05-26", "worsening"), 3: ("2025-09-08", "worsening"), 4: ("2025-10-13", "improving"), 5: ("2025-11-10", "worsening"),
       6: ("2026-01-05", "improving"), 7: ("2026-02-23", "worsening"), 8: ("2026-06-29", "improving"), 9: ("2026-08-03", "worsening")}
ends = {3: "2025-10-27", 4: "2025-11-24", 5: "2025-12-22", 6: "2026-02-23", 7: "2026-05-18", 8: "2026-08-03", 9: "2026-09-21", 2: "2025-06-30", 1: "2025-05-12"}
for k, (s_, d_) in exp.items():
    add(f"stretch {k} start/dir/end", float(str(S6(k, "start_week")) == s_ and d_ in S6(k, "direction") and str(S6(k, "end_week")) == ends[k]), 1, 0)
add("stretch 7 length 13 weeks", S6(7, "n_weeks"), 13, 0)
for k, col, v_ in [(8, "train_hours_during_z", 0.98), (8, "train_hours_before4w_z", -0.28), (9, "train_hours_during_z", 0.87), (9, "train_hours_before4w_z", 1.11),
                   (2, "train_hours_during_z", 0.57), (7, "train_hours_during_z", -0.70), (6, "train_load_during_z", -0.84)]:
    add(f"stretch {k} {col}", float(S6(k, col)), v_, 2)
n6 = nl[nl.window_weeks == 6].iloc[0]
add("share windows flagged (6wk) %", 100 * n6.observed_share_flagged, 25.6); add("null mean share %", 100 * n6.null_mean, 1.6)
add("BBhigh vs daily stress", ic.loc["Body Battery high", "Daily stress"], -0.87, 2); add("BBwake vs sleep score", ic.loc["Body Battery at wake", "Sleep score"], 0.80, 2)
# --- monthly direction
cnt = dsum.relationship.value_counts()
add("together", cnt["together (same sign)"], 8, 0); add("opposite", cnt["opposite"], 4, 0); add("unclear", cnt["unclear/mixed"], 7, 0); add("n changes", len(dsum), 19, 0)
dx = dsum[~dsum.month.isin(["2025-05", "2026-11"])]; c2 = dx.relationship.value_counts()
add("excl partial together", c2["together (same sign)"], 7, 0); add("excl partial opposite", c2["opposite"], 3, 0); add("excl partial unclear", c2["unclear/mixed"], 7, 0)
t_ = dsum.set_index("month")
for m in ["2025-05", "2025-10", "2026-02", "2026-03", "2026-05", "2026-06", "2026-07", "2026-09"]:
    add(f"together {m}", float(t_.loc[m, "relationship"].startswith("together")), 1, 0)
for m in ["2025-08", "2026-01", "2026-04", "2026-11"]:
    add(f"opposite {m}", float(t_.loc[m, "relationship"] == "opposite"), 1, 0)
add("Feb 2026 8 better", t_.loc["2026-02", "n_wellness_better"], 8, 0); add("Sep 2026 8 worse", t_.loc["2026-09", "n_wellness_worse"], 8, 0)
add("Aug 2025 7 better", t_.loc["2025-08", "n_wellness_better"], 7, 0); add("Apr 2026 none better", t_.loc["2026-04", "n_wellness_better"], 0, 0)
add("Apr 2026 4 worse", t_.loc["2026-04", "n_wellness_worse"], 4, 0); add("Nov 2026 5 worse", t_.loc["2026-11", "n_wellness_worse"], 5, 0)
# --- weekly correlations
add("supported main pairs", main_lin.supported.sum(), 0, 0); add("pairs per family", len(main_lin), 32, 0)
for col, v_ in [("rho", -0.34), ("ci_lo", -0.55), ("ci_hi", -0.08), ("q_bh", 0.055)]:
    add(f"hours x stress {col}", CR("main", "linear", "train_hours", "stress_avg", col), v_, 3 if col == "q_bh" else 2)
add("hours x stress raw q", CR("main", "raw", "train_hours", "stress_avg", "q_bh"), 0.10, 2)
oth = main_lin[~((main_lin.training == "train_hours") & (main_lin.wellness == "stress_avg"))]
add("every other pair max |rho|", oth.rho.abs().max(), 0.26, 2); add("median |rho| (32 pairs)", main_lin.rho.abs().median(), 0.12, 2); add("max |rho|", main_lin.rho.abs().max(), 0.34, 2)
sl_ = main_lin[main_lin.wellness.isin(["sleep_hours", "sleep_score"])]
add("sleep pairs max |rho|", sl_.rho.abs().max(), 0.13, 2); add("weeks complete", main_lin.n.max(), 83, 0); add("HRV weeks", main_lin[main_lin.wellness == "hrv_reliable"].n.iloc[0], 57, 0)
# lags
lm = lg[(lg.variant == "main") & (lg.detrend == "linear")]
add("lag1 CIs excluding 0", lm.ci_excludes_0_lag1.sum(), 8, 0); add("lag0 CIs excluding 0", lm.ci_excludes_0_lag0.sum(), 2, 0)
add("min q lag1", lm.q_lag1.min(), 0.13, 2)
for t_n, w_n, col, v_ in [("train_hours", "hrv_reliable", "rho_lag1", 0.31), ("train_hours", "bb_wake", "rho_lag1", 0.21), ("train_hours", "stress_avg", "rho_lag1", -0.22),
                          ("train_hours", "bb_high", "rho_lag1", 0.20), ("train_load", "bb_high", "rho_lag1", 0.25), ("train_load", "bb_wake", "rho_lag1", 0.24),
                          ("train_load", "stress_avg", "rho_lag1", -0.31), ("train_hours", "rhr", "rho_lag1_partial", -0.27), ("train_hours", "rhr", "ci_lo_lag1_partial", -0.47),
                          ("train_hours", "rhr", "ci_hi_lag1_partial", -0.06)]:
    add(f"lag {t_n} {w_n} {col}", LG(t_n, w_n, col), v_, 2)
add("hours-HRV lag CI lower ~0", abs(LG("train_hours", "hrv_reliable", "ci_lo_lag1")), 0.0, 2)
# --- robustness
add("survive all variants", rob.survives_all_variants.sum(), 0, 0)
hs = cr[(cr.training == "train_hours") & (cr.wellness == "stress_avg")]
add("hours-stress rho min across 18", hs.rho.min(), -0.36, 2); add("hours-stress rho max across 18", hs.rho.max(), -0.26, 2); add("combos", len(hs), 18, 0)
add("hours-stress CI incl 0 count", (~hs.ci_excludes_0).sum(), 3, 0)
bad = hs[~hs.ci_excludes_0]
add("those 3 are expected combos", float(set(zip(bad.variant, bad.detrend)) == {("excl_partial_months", "raw"), ("hrv_era_only", "linear"), ("hrv_era_only", "loess")}), 1, 0)
add("hrv era linear rho", CR("hrv_era_only", "linear", "train_hours", "stress_avg", "rho"), -0.26, 2)
add("hrv era linear ci lo", CR("hrv_era_only", "linear", "train_hours", "stress_avg", "ci_lo"), -0.57, 2); add("hrv era linear ci hi", CR("hrv_era_only", "linear", "train_hours", "stress_avg", "ci_hi"), 0.10, 2)
add("min q across 18 >= .05", float(hs.q_bh.min() >= 0.05), 1, 0)
for col, v_ in [("rho", -0.26), ("ci_lo", -0.45), ("ci_hi", -0.02)]:
    add(f"sessions x stress main {col}", CR("main", "linear", "sessions_ge10min", "stress_avg", col), v_, 2)
add("raw sessions x stress CI excl 0 (expect False)", float(CR("sessions_raw", "linear", "sessions_ge10min", "stress_avg", "ci_excludes_0")), 0, 0)
for t_n, w_n, d_, v_ in [("vo2max", "sleep_hours", "raw", -0.30), ("vo2max", "bb_high", "raw", -0.27), ("vo2max", "sleep_hours", "linear", -0.01), ("vo2max", "bb_high", "linear", -0.07)]:
    add(f"vo2max {w_n} {d_}", CR("main", d_, t_n, w_n, "rho"), v_, 2)
for var, col, v_ in [("main", "rho", -0.20), ("main", "ci_lo", -0.46), ("main", "ci_hi", 0.13), ("hrv_incl_onboarding", "rho", 0.00), ("hrv_incl_onboarding", "ci_lo", -0.34), ("hrv_incl_onboarding", "ci_hi", 0.26)]:
    add(f"load x HRV {var} {col}", CR(var, "linear", "train_load", "hrv_reliable", col), v_, 2)
dly = r("daily.csv")
add("onboarding days", (dly.hrv_status == "ONBOARDING").sum(), 18, 0)
for var, w_n, v_ in [("main", "sleep_score", 0.12), ("main", "sleep_hours", 0.01), ("sleep_hours_all", "sleep_hours", 0.07)]:
    add(f"hours x {w_n} ({var})", CR(var, "linear", "train_hours", w_n, "rho"), v_, 2)
add("stretch rob: hrv_dropped all True", float(srob.hrv_dropped.astype(str).eq("True").all()), 1, 0)
add("stretch rob: sleep dropped all True", float(srob.sleep_score_dropped_hours_all_used.astype(str).eq("True").all()), 1, 0)
add("stretch 3 not found in HRV era", float(str(srob.set_index("stretch").loc[3, "hrv_era_only"]) == "False"), 1, 0)
add("stretch 1 untestable in 2 variants", float(sum(str(srob.set_index("stretch").loc[1, c]).startswith("not testable") for c in ["excl_partial_months", "hrv_era_only"]) == 2), 1, 0)
add("stretch 2 untestable in HRV era", float(str(srob.set_index("stretch").loc[2, "hrv_era_only"]).startswith("not testable")), 1, 0)
# --- section 7
add("fragmentary nights", (dly.sleep_score.notna() & dly.sleep_hours.isna()).sum(), 31, 0)
act = r("activities_clean.csv"); cyc = act[act.activity_group == "cycling"]
add("cycling <10 min share %", 100 * (cyc.hours < 10 / 60).mean(), 57, 0)
add("fragmentary median window h", dly[dly.sleep_score.notna() & dly.sleep_hours.isna()].sleep_window_h.median(), 3.5, 1)
nd = ms[ms.measure == "train_hours"].set_index("month").n_days
add("Apr 2025 days", nd["2025-04"], 26, 0); add("Nov 2026 days", nd["2026-11"], 12, 0)
add("RPE coverage min %", wide["days with RPE"].min(), 33, 0); add("RPE coverage max %", wide["days with RPE"].max(), 84, 0)

rows = []
for cid, actual, written, dec in claims:
    ok = abs(float(actual) - written) <= 0.5 * 10 ** (-dec) + 1e-9
    rows.append(dict(claim=cid, value_in_table=float(actual), written_in_summary=written, decimals=dec, ok=ok))
out = pd.DataFrame(rows)
out.to_csv(TAB / "summary_number_check.csv", index=False)
print(f"{out.ok.sum()} of {len(out)} claims match")
# --- scan summary.md for numbers not covered by any claim (excluding years, dates, section numbers)
import re
txt = (TAB.parent / "summary.md").read_text()
txt = re.sub(r"`[^`]*`", " ", txt)                                  # drop file names
txt = re.sub(r"\b(20\d\d)\b", " ", txt)                              # years
txt = re.sub(r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{1,2}", " ", txt)   # dates like Jun 29
txt = re.sub(r"^#+ \d+\.", " ", txt, flags=re.M)
vals = [abs(c[2]) for c in claims]
unc = []
for m in re.finditer(r"(?<![\w.])[-\u2212]?\d+(?:\.\d+)?", txt):
    x = abs(float(m.group().replace("\u2212", "-")))
    if not any(abs(x - v) < 1e-9 or abs(x - v) < 0.0051 for v in vals):
        unc.append((x, txt[max(0, m.start() - 40):m.end() + 25].replace("\n", " ")))
print(f"{len(unc)} numbers in summary.md not matched to a claim value:")
for x, ctx in unc: print(f"  {x:g}  ...{ctx}...")
print(out[~out.ok].to_string())
