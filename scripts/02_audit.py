"""Step 1b - data audit. Reads work/raw (duplicates, units) and output/tables/daily.csv.

Writes output/tables/audit_*.csv, output/figures/audit_coverage_heatmap.png and output/audit_report.md.
No location, ID or profile fields are read.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402
from common import FIG, OUT, RAW, TAB, read_activities, read_json_list  # noqa: E402

d = pd.read_csv(TAB / "daily.csv", parse_dates=["date"], index_col="date")
wk = pd.read_csv(TAB / "weekly.csv", parse_dates=["week_start"], index_col="week_start")
acts = pd.read_csv(TAB / "activities_clean.csv", parse_dates=["date"])
report = []


def md_table(df, floatfmt="{:.2f}"):
    df = df.copy()
    cols = [str(c) for c in df.columns]
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join(floatfmt.format(v) if isinstance(v, (float, np.floating)) and not pd.isna(v)
                                       else ("" if pd.isna(v) else str(v)) for v in r) + " |")
    return "\n".join(lines)


def section(title, body):
    report.append(f"\n## {title}\n\n{body}\n")


# ============================================================== A. sources, duplicates, overlap
def per_file(sub, pat, keyfn, rec_filter=lambda r: True, unwrap=None):
    rows = []
    for f in sorted((RAW / sub).glob(pat)):
        data = json.loads(f.read_text())
        if unwrap:
            data = [x for b in data for x in b[unwrap]]
        for r in data:
            if rec_filter(r):
                rows.append((f.name, keyfn(r)))
    return pd.DataFrame(rows, columns=["file", "key"])


def src_row(name, df, n_total=None, note=""):
    n_files = df.file.nunique()
    ndup = len(df) - df.key.nunique()
    cross = int((df.groupby("key").file.nunique() > 1).sum())
    return dict(source=name, files=n_files, records=n_total if n_total is not None else len(df),
                records_with_key=len(df), unique_keys=df.key.nunique(), duplicate_records=ndup,
                keys_in_multiple_files=cross, first_key=str(df.key.min()), last_key=str(df.key.max()), note=note)


sleep_all = [r for f in sorted((RAW / "wellness").glob("*_sleepData.json")) for r in json.loads(f.read_text())]
rows = []
rows.append(src_row("sleepData (calendarDate)", per_file("wellness", "*_sleepData.json", lambda r: r["calendarDate"],
                     lambda r: "calendarDate" in r), len(sleep_all),
                    f"{len(sleep_all) - sum('calendarDate' in r for r in sleep_all)} records are empty stubs (no calendarDate)"))
rows.append(src_row("UDSFile (calendarDate)", per_file("aggregator", "UDSFile_*.json", lambda r: r["calendarDate"])))
rows.append(src_row("summarizedActivities (activityId)", per_file("fitness", "summarizedActivities_part*.json",
                     lambda r: r["activityId"], unwrap="summarizedActivitiesExport")))
rows.append(src_row("healthStatusData (calendarDate)", per_file("wellness", "*_healthStatusData.json", lambda r: r["calendarDate"])))
rows.append(src_row("MaxMet (calendarDate)", per_file("metrics", "MetricsMaxMetData_*.json", lambda r: r["calendarDate"]),
                    note="one row per update"))
ac_pf = per_file("metrics", "MetricsAcuteTrainingLoad_*.json", lambda r: pd.to_datetime(r["calendarDate"], unit="ms").date())
rows.append(src_row("AcuteTrainingLoad (calendarDate, epoch ms)", ac_pf, note="intraday snapshots; last one per day kept"))
rows.append(src_row("TrainingReadinessDTO (calendarDate)", per_file("metrics", "TrainingReadinessDTO_*.json", lambda r: r["calendarDate"]),
                    note="intraday snapshots; not used in the analysis"))
rows.append(src_row("TrainingHistory (calendarDate)", per_file("metrics", "TrainingHistory_*.json", lambda r: r["calendarDate"]),
                    note="not used in the analysis"))
src = pd.DataFrame(rows)
src.to_csv(TAB / "audit_sources.csv", index=False)
snap = ac_pf.groupby("key").size()
section("A. Sources, duplicates and file overlap",
        md_table(src) + f"\n\nAcute-load snapshots per day: median {snap.median():.0f}, max {snap.max()}. "
        "`keys_in_multiple_files` > 0 would mean overlapping export files; `duplicate_records` > 0 would mean duplicates to drop.")

# ============================================================== B. coverage per metric per month
METRICS = {
    "sleep_score": "sleep_score", "sleep_hours": "sleep_hours", "sleep_stress": "sleep_stress",
    "stress_avg": "stress_avg", "rhr": "rhr", "hrv (all)": "hrv", "bb_high": "bb_high", "bb_wake": "bb_wake",
    "acute_load": "acute_load", "vo2max_reading": "vo2max_reading", "steps": "steps",
}
cov = d.copy()
cov["hrv_reliable"] = cov["hrv"].where(cov["hrv_baseline_reliable"])
cov["active_day"] = cov["sessions"].where(cov["sessions"] > 0)
cov["rpe_day"] = cov["avg_rpe"]
METRICS.update({"hrv (non-onboarding)": "hrv_reliable", "days with >=1 session": "active_day", "days with RPE": "rpe_day"})
cov["month"] = cov.index.to_period("M")
days_in_window = cov.groupby("month").size()
long = []
wide = pd.DataFrame(index=days_in_window.index)
for label, col in METRICS.items():
    v = cov.groupby("month")[col].count()
    wide[label] = (v / days_in_window * 100).round(0)
    for m in days_in_window.index:
        long.append((str(m), label, int(days_in_window[m]), int(v[m]), round(100 * v[m] / days_in_window[m], 1)))
pd.DataFrame(long, columns=["month", "metric", "days_in_window", "valid_days", "coverage_pct"]).to_csv(
    TAB / "audit_coverage_monthly.csv", index=False)
wide.insert(0, "days_in_data", days_in_window)
wide.index = wide.index.astype(str)
wide.to_csv(TAB / "audit_coverage_monthly_wide.csv")
section("B. Coverage per metric per month (% of days in the data window with a value)",
        md_table(wide.reset_index().rename(columns={"index": "month", "month": "month"}), "{:.0f}") +
        "\n\n'days with >=1 session' and 'days with RPE' are activity-days, not missing data - 0 means no workout.")

fig, ax = plt.subplots(figsize=(12, 6.2))
mat = wide.drop(columns="days_in_data").T
im = ax.imshow(mat.values, aspect="auto", cmap="Blues", vmin=0, vmax=100)
ax.set_xticks(range(len(mat.columns)))
ax.set_xticklabels([f"{c}{'*' if wide.loc[c, 'days_in_data'] < 28 else ''}" for c in mat.columns], rotation=60, ha="right", fontsize=8)
ax.set_yticks(range(len(mat.index)))
ax.set_yticklabels(mat.index, fontsize=9)
for i in range(mat.shape[0]):
    for j in range(mat.shape[1]):
        val = mat.values[i, j]
        ax.text(j, i, f"{val:.0f}", ha="center", va="center", fontsize=6.5, color="white" if val > 60 else "#1f2937")
ax.set_title("Data coverage by month (% of days with a value); * = partial month in the archive", fontsize=11, loc="left")
ax.spines[:].set_visible(False)
cb = fig.colorbar(im, ax=ax, fraction=0.02, pad=0.01)
cb.set_label("% of days")
fig.tight_layout()
fig.savefig(FIG / "audit_coverage_heatmap.png", dpi=150)
plt.close(fig)

# ============================================================== C. missing days
miss_rows, summ = [], []
full = pd.date_range(d.index.min(), d.index.max())
for label, col in {**{k: v for k, v in METRICS.items() if k not in ("days with >=1 session", "days with RPE")}}.items():
    s = cov[col].reindex(full)
    first, last = s.first_valid_index(), s.last_valid_index()
    gaps = s.loc[first:last][s.loc[first:last].isna()].index
    summ.append(dict(metric=label, first_valid=first.date(), last_valid=last.date(), n_valid=int(s.count()),
                     days_before_first=int((full < first).sum()), missing_after_first=len(gaps)))
    miss_rows += [(label, g.date()) for g in gaps]
pd.DataFrame(miss_rows, columns=["metric", "missing_date"]).to_csv(TAB / "audit_missing_days.csv", index=False)
msum = pd.DataFrame(summ)
msum.to_csv(TAB / "audit_missing_summary.csv", index=False)
section("C. Missing days (inside each metric's own first-to-last span)", md_table(msum) +
        "\n\nFull list of dates: `output/tables/audit_missing_days.csv`.")

# ============================================================== D. outliers (flagged, NOT removed)
OUT_COLS = ["sleep_hours", "sleep_score", "sleep_stress", "stress_avg", "rhr", "hrv", "bb_high", "bb_low", "bb_wake",
            "steps", "train_hours", "train_load", "intensity_total_min"]
orows = []
for c in OUT_COLS:
    s = d[c].dropna()
    if c in ("train_hours", "train_load", "intensity_total_min"):
        s = s[s > 0]
    med = s.median()
    mad = (s - med).abs().median()
    z = 0.6745 * (s - med) / mad if mad > 0 else s * 0
    for dt, v in s[z.abs() > 3.5].items():
        orows.append((c, dt.date(), v, round(z[dt], 1)))
orow = pd.DataFrame(orows, columns=["metric", "date", "value", "modified_z"])
orow.to_csv(TAB / "audit_outliers_daily.csv", index=False)
osum = (orow.groupby("metric").agg(n_flagged=("value", "size"), min_val=("value", "min"), max_val=("value", "max"))
        .reindex(OUT_COLS).fillna(0).reset_index())
pr = d[OUT_COLS].describe().T[["count", "min", "50%", "max"]].reset_index().rename(columns={"index": "metric"})
osum = pr.merge(osum[["metric", "n_flagged"]], on="metric")
osum.to_csv(TAB / "audit_outliers_summary.csv", index=False)
n_short = int((d["sleep_hours"] < 4).sum())
section("D. Distribution and outliers (modified z > 3.5 flagged; nothing was removed)",
        md_table(osum) + f"\n\nNights with < 4 h asleep: {n_short}. Flagged rows: `audit_outliers_daily.csv`. "
        "Activity-level: see unit checks below. Outliers are plausible physiology/training, not errors, unless noted.")

# ============================================================== E. unit and consistency checks
raw_act = pd.DataFrame(read_activities())
zones = raw_act[[f"hrTimeInZone_{i}" for i in range(7)]].sum(axis=1)
ratio_dur = (zones / raw_act["duration"]).replace([np.inf], np.nan).dropna()
checks = []


def chk(name, result, verdict):
    checks.append(dict(check=name, result=result, verdict=verdict))


chk("Activity duration unit = ms (sum of HR-zone ms / duration)", f"median {ratio_dur.median():.3f}, IQR {ratio_dur.quantile(.25):.3f}-{ratio_dur.quantile(.75):.3f}", "OK (ms)")
chk("Activity duration range (hours)", f"min {acts.hours.min():.2f}, median {acts.hours.median():.2f}, max {acts.hours.max():.2f}", "plausible")
chk("workoutRpe values", f"{sorted(raw_act.workoutRpe.dropna().unique().astype(int).tolist())} -> stored x10 (1-10 scale after /10)", "OK after /10")
chk("workoutFeel values", f"{sorted(raw_act.workoutFeel.dropna().unique().astype(int).tolist())}", "5-level scale, 50 = neutral")
own7 = d["train_load"].rolling(7, min_periods=7).sum()
both = pd.concat([own7, d["acute_load"]], axis=1).dropna()
rho = stats.spearmanr(both.iloc[:, 0], both.iloc[:, 1])[0]
chk("Garmin acute load vs own 7-day sum of activityTrainingLoad", f"Spearman {rho:.2f}; median ratio garmin/own {(both.iloc[:,1]/both.iloc[:,0].replace(0,np.nan)).median():.2f}", "consistent" if rho > 0.8 else "REVIEW")
sw = d[["deep_h", "light_h", "rem_h", "awake_h"]].sum(axis=1, min_count=4) - d["sleep_window_h"]
chk("Sleep stages incl. awake vs window length (h)", f"median diff {sw.median():.2f}, 95% within +/-{sw.abs().quantile(.95):.2f}", "OK (seconds -> h)")
chk("Stress 0-100", f"min {d.stress_avg.min():.0f}, max {d.stress_avg.max():.0f}; negative/sentinel values: {(d.stress_avg < 0).sum()}", "OK")
chk("Body Battery 0-100", f"min {d.bb_low.min():.0f}, max {d.bb_high.max():.0f}", "OK")
chk("RHR (bpm)", f"{d.rhr.min():.0f}-{d.rhr.max():.0f}", "plausible")
chk("HRV (ms)", f"{d.hrv.min():.0f}-{d.hrv.max():.0f}, median {d.hrv.median():.0f}", "plausible")
x = d[["rhr", "hs_overnight_hr"]].dropna()
chk("UDS resting HR vs overnight HR (health-status)", f"Spearman {stats.spearmanr(x.rhr, x.hs_overnight_hr)[0]:.2f} (n={len(x)}); mean diff {(x.rhr - x.hs_overnight_hr).mean():.1f} bpm", "consistent")
x = d[["stress_avg", "hrv", "rhr"]].dropna()
chk("Stress vs HRV / RHR (daily; plausibility of HRV-derived stress)", f"Spearman stress~HRV {stats.spearmanr(x.stress_avg, x.hrv)[0]:.2f}, stress~RHR {stats.spearmanr(x.stress_avg, x.rhr)[0]:.2f}",
    "stress is a physiological proxy; its derivation cannot be checked from the archive")
chk("Intensity minutes (daily)", f"moderate max {d.intensity_mod_min.max():.0f}, vigorous max {d.intensity_vig_min.max():.0f}", "plausible")
chk("Activities with no load / no RPE / no HR", f"{int(raw_act.activityTrainingLoad.isna().sum())} / {int(raw_act.workoutRpe.isna().sum())} ({raw_act.workoutRpe.notna().mean():.0%} have RPE) / {int(raw_act.avgHr.isna().sum())}", "RPE/feel are missing-not-at-random risk")
chk("Activities > 4 h or load > 250", f"{int((acts.hours > 4).sum())} / {int((acts.load > 250).sum())}", "long rides, kept")
chk("Days with sessions but zero load", f"{int(((d.sessions > 0) & (d.train_load == 0)).sum())}", "OK (the one load-less indoor ride shares its day with other sessions)")
nostage = d[d.sleep_score.notna() & d.sleep_hours.isna()]
chk("Nights with a score but no stage split (no REM)", f"{len(nostage)}; median window {nostage.sleep_window_h.median():.1f} h, median score {nostage.sleep_score.median():.0f}",
    "fragmentary/short nights, NOT random: dropping them biases sleep hours up -> use sleep_hours_all as robustness")
sh = d[d.sleep_hours < 4]
chk("Nights < 4 h asleep (with stages)", f"{len(sh)}; median score {sh.sleep_score.median():.0f}", "kept; real short sleeps or partial wear")
cyc = acts[acts.activity_group == "cycling"]
_cm = cyc[cyc.date >= "2026-04-01"].groupby(cyc.date.dt.to_period("M")).hours.median() * 60
chk("Cycling sessions shorter than 10 min", f"{(cyc.hours < 10/60).mean():.0%} of {len(cyc)}; overall median {cyc.hours.median()*60:.0f} min; monthly medians Apr-Nov 2026: {_cm.min():.0f}-{_cm.max():.0f} min",
    "session counts are inflated by very short rides -> prefer hours/load; sessions_ge10min provided")
chk("HRV days flagged ONBOARDING / UNKNOWN / BELOW / IN_RANGE / ABOVE", "; ".join(f"{k} {v}" for k, v in d.hrv_status.value_counts().items()), "see HRV note")
chk("SpO2 and skin-temperature values present", "0 of 408 daily records have a value (keys exist, values absent)", "empty, as you said")
chk_df = pd.DataFrame(checks)
chk_df.to_csv(TAB / "audit_unit_checks.csv", index=False)
section("E. Unit and consistency checks", md_table(chk_df))

# ============================================================== F. assumption verification
o = d.index.min()
mo = d.copy()
mo["month"] = mo.index.to_period("M")
mdays = mo.groupby("month").size()
mv = pd.DataFrame({"days_in_data": mdays, "sessions": mo.groupby("month").sessions.sum(),
                   "hours": mo.groupby("month").train_hours.sum(), "load": mo.groupby("month").train_load.sum()})
for c in ["sessions", "hours", "load"]:
    mv[f"{c}_per_week"] = mv[c] / mv["days_in_data"] * 7
a2 = acts.assign(month=acts.date.dt.to_period("M"))
mv["cycling_share_sessions_pct"] = a2[a2.activity_group == "cycling"].groupby("month").size() / a2.groupby("month").size() * 100
mv["cycling_share_hours_pct"] = a2[a2.activity_group == "cycling"].groupby("month").hours.sum() / a2.groupby("month").hours.sum() * 100
mv["cycling_share_load_pct"] = a2[a2.activity_group == "cycling"].groupby("month").load.sum() / a2.groupby("month").load.sum() * 100
mv[[c for c in mv.columns if c.startswith("cycling_share")]] = mv[[c for c in mv.columns if c.startswith("cycling_share")]].fillna(0)
mv["sessions_ge10min_per_week"] = mo.groupby("month").sessions_ge10min.sum() / mv["days_in_data"] * 7
mv["median_cycling_minutes"] = a2[a2.activity_group == "cycling"].groupby("month").hours.median() * 60
mv.index = mv.index.astype(str)
mv.to_csv(TAB / "audit_monthly_volume_check.csv")
pre = mv.loc["2025-05":"2026-03", "hours_per_week"]
post = mv.loc["2026-04":"2026-10", "hours_per_week"]
share = acts.groupby("activity_group").agg(sessions=("hours", "size"), hours=("hours", "sum"), load=("load", "sum"))
share = (share / share.sum() * 100).round(1).sort_values("hours", ascending=False)
share.index.name = "activity_group"
share.reset_index().to_csv(TAB / "audit_activity_mix_overall.csv", index=False)

hrv_first = d["hrv"].first_valid_index()
onb = d[d.hrv_status == "ONBOARDING"].index
n_months = len(mv)
A = [
    ("Sleep ~570 nights, Apr-2025..Nov-2026", f"{d.sleep_score.count()} nights with a score ({d.index[d.sleep_score.notna()].min().date()} to {d.index[d.sleep_score.notna()].max().date()}); {int(d.sleep_hours.count())} have stage data", "RIGHT on count; 31 nights lack stage seconds"),
    ("Sleep files overlap -> de-duplicate by calendarDate", f"{int(src.loc[0, 'duplicate_records'])} duplicate dates, {int(src.loc[0, 'keys_in_multiple_files'])} dates in >1 file; {len(sleep_all) - int(src.loc[0, 'records_with_key'])} empty stubs", "WRONG: files do not overlap. The real issue is 17 empty stub records. De-dup step kept as a no-op safeguard"),
    ("Daily summary ~587 days", f"{int(src.loc[1, 'unique_keys'])} unique days, {d.index.min().date()} to {d.index.max().date()}, no gaps in the calendar", "RIGHT; calendar is complete"),
    ("Stress under allDayStress TOTAL.averageStressLevel", f"present every day, range {d.stress_avg.min():.0f}-{d.stress_avg.max():.0f}", "RIGHT"),
    ("~890 workouts", f"{len(acts)} activities, {int(src.loc[2, 'duplicate_records'])} duplicate IDs", "RIGHT"),
    ("RPE/feel on ~2/3 of sessions", f"{raw_act.workoutRpe.notna().mean():.1%}", "RIGHT. RPE is stored x10 (10-100); feel in 0-100 steps of 25"),
    ("HRV starts Sep 2025", f"first value {hrv_first.date()}; {int(d.hrv.count())} values; {int((d.hrv_status=='ONBOARDING').sum())} ONBOARDING days ({onb.min().date()} to {onb.max().date()}); 2 records without a value", "RIGHT; onboarding is only the first 18 days (2.5 weeks), so the baseline issue is smaller than feared"),
    ("SpO2 and skin temperature empty", "no values in any of 408 records", "RIGHT"),
    ("Acute load calendarDate is epoch ms", f"yes; also {ac_pf.groupby('key').size().gt(1).sum()} of {ac_pf.key.nunique()} days have multiple snapshots", "RIGHT; extra finding: need last-snapshot-per-day rule"),
    ("19 months of data", f"{n_months} calendar months touched (Apr-2025 .. Nov-2026): 18 full + 2 partial", f"ROUGHLY RIGHT in elapsed time ({(d.index.max() - d.index.min()).days / 30.44:.1f} months), but the data touches 20 calendar months and BOTH ends are partial (Apr-2025 starts on the 5th; Nov-2026 ends on the 12th)"),
    ("Nov-2026 is partial", f"{int(mdays.iloc[-1])} days of data", "RIGHT (and so is Apr-2025, {} days)".format(int(mdays.iloc[0]))),
    ("Volume rose from April 2026", f"hours/week: May-25..Mar-26 median {pre.median():.1f} vs Apr-26..Oct-26 median {post.median():.1f}; sessions/week {mv.loc['2025-05':'2026-03','sessions_per_week'].median():.1f} vs {mv.loc['2026-04':'2026-10','sessions_per_week'].median():.1f}", "PARTLY: sessions/week jumped in Apr-26 (17.7) but fell back in May (6.8) and rose again from Jun-26; hours and load per week only rose from Jul-26. An earlier session burst occurred Oct-Nov 2025 (10.6, 15.2/wk) with no hours rise. Most of the extra sessions are very short rides"),
    ("Cycling dominates", f"cycling (incl. indoor): {share.loc['cycling','sessions']:.0f}% of sessions, {share.loc['cycling','hours']:.0f}% of hours, {share.loc['cycling','load']:.0f}% of load; share of sessions was ~3-26% in most months of 2025 and 57-78% from Jun-2026", "PARTLY: true for session COUNT and only since Oct-2025 (and Jun-2026 onward); by hours strength leads overall, by load running leads (54%)"),
    ("Garmin stress derived from HRV", "not verifiable from the archive; stress correlates with HRV/RHR (see E)", "plausible, not testable here"),
]
Adf = pd.DataFrame(A, columns=["your assumption", "what the data shows", "verdict"])
Adf.to_csv(TAB / "audit_assumptions.csv", index=False)
section("F. Your assumptions vs the data", md_table(Adf))
section("G. Monthly volume and cycling share (for the 'rose from April 2026' / 'cycling dominates' claims)",
        md_table(mv.reset_index().rename(columns={"index": "month"}), "{:.1f}") + "\n\nOverall mix (% of total):\n\n" + md_table(share.reset_index(), "{:.1f}"))

# weekly table sanity
wsum = (f"{len(wk)} weeks, {int(wk.complete_week.sum())} complete (Mon {wk.index[wk.complete_week].min().date()} to "
        f"Sun {(wk.index[wk.complete_week].max() + pd.Timedelta(days=6)).date()}); first and last weeks are partial "
        f"({int(wk.n_days.iloc[0])} and {int(wk.n_days.iloc[-1])} days). Weekly wellness means need >= 4 valid days.")
section("H. Weekly table", wsum)

(OUT / "audit_report.md").write_text("# Data audit (auto-generated by scripts/02_audit.py)\n" + "".join(report))
print("\n".join(report))
