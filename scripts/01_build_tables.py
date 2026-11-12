"""Step 1a - build tidy daily + weekly tables, a de-identified activity table and a data dictionary.

Outputs (output/tables/): daily.csv, weekly.csv, activities_clean.csv, data_dictionary.csv
Only whitelisted, non-location, non-identifying fields are read.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from common import (ACTIVITY_GROUP, MIN_VALID_DAYS_PER_WEEK, TAB, epoch_ms_to_date,  # noqa: E402
                    read_activities, read_json_list)

# ----------------------------------------------------------------- activities
act = pd.DataFrame(read_activities())
act = act[["activityType", "startTimeLocal", "duration", "activityTrainingLoad", "avgHr",
           "workoutRpe", "workoutFeel", "aerobicTrainingEffect", "anaerobicTrainingEffect"]].copy()
act["date"] = epoch_ms_to_date(act["startTimeLocal"])           # local calendar date
act["hours"] = act["duration"] / 3.6e6                           # duration is in ms
act["load"] = act["activityTrainingLoad"]                        # Garmin EPOC-based load
act["rpe"] = act["workoutRpe"] / 10                              # stored x10 (10..100) -> 1..10
act["feel"] = act["workoutFeel"]                                 # 0..100 in steps of 25
act["activity_group"] = act["activityType"].map(ACTIVITY_GROUP).fillna("other")
act = act.rename(columns={"activityType": "activity_type", "avgHr": "avg_hr"})
act_clean = (act[["date", "activity_type", "activity_group", "hours", "load", "avg_hr", "rpe", "feel"]]
             .sort_values("date").reset_index(drop=True))
act_clean.to_csv(TAB / "activities_clean.csv", index=False)

# ----------------------------------------------------------------- daily summary (UDS)
uds = pd.DataFrame(read_json_list("aggregator", "UDSFile_*.json"))
uds["date"] = pd.to_datetime(uds["calendarDate"])
uds = uds.sort_values("date").drop_duplicates("date", keep="last")


def stress_total(x):
    for a in (x or {}).get("aggregatorList") or []:
        if a.get("type") == "TOTAL":
            return a.get("averageStressLevel")
    return np.nan


def bb_stat(x, name):
    for s in (x or {}).get("bodyBatteryStatList") or []:
        if s.get("bodyBatteryStatType") == name:
            return s.get("statsValue")
    return np.nan


d = pd.DataFrame(index=pd.DatetimeIndex(uds["date"], name="date"))
u = uds.set_index("date")
d["stress_avg"] = u["allDayStress"].map(stress_total)
d["rhr"] = u["restingHeartRate"]
d["steps"] = u["totalSteps"]
d["intensity_mod_min"] = u["moderateIntensityMinutes"]
d["intensity_vig_min"] = u["vigorousIntensityMinutes"]
d["bb_high"] = u["bodyBattery"].map(lambda x: bb_stat(x, "HIGHEST"))
d["bb_low"] = u["bodyBattery"].map(lambda x: bb_stat(x, "LOWEST"))
d["bb_wake"] = u["bodyBattery"].map(lambda x: bb_stat(x, "SLEEPEND"))
d["bb_charged"] = u["bodyBattery"].map(lambda x: (x or {}).get("chargedValue", np.nan))
d["bb_drained"] = u["bodyBattery"].map(lambda x: (x or {}).get("drainedValue", np.nan))

full_idx = pd.date_range(d.index.min(), d.index.max(), freq="D", name="date")
d = d.reindex(full_idx)

# ----------------------------------------------------------------- sleep (calendarDate = wake-up date)
sl = pd.DataFrame(read_json_list("wellness", "*_sleepData.json"))
n_sleep_raw = len(sl)
sl = sl[sl["calendarDate"].notna()].copy()           # empty stubs (retro-only / nap-only) have no date
sl["date"] = pd.to_datetime(sl["calendarDate"])
sl = sl.sort_values(["date", "sleepEndTimestampGMT"]).drop_duplicates("date", keep="last").set_index("date")
stage_cols = ["deepSleepSeconds", "lightSleepSeconds", "remSleepSeconds"]
sleep = pd.DataFrame(index=sl.index)
for c, n in zip(stage_cols, ["deep_h", "light_h", "rem_h"]):
    sleep[n] = sl[c] / 3600
sleep["sleep_hours"] = sleep[["deep_h", "light_h", "rem_h"]].sum(axis=1, min_count=3)  # asleep time, excl. awake
sleep["awake_h"] = sl["awakeSleepSeconds"] / 3600
sleep["sleep_hours_all"] = np.nan   # filled below once the window is known
sleep["sleep_score"] = sl["sleepScores"].map(lambda x: (x or {}).get("overallScore", np.nan))
sleep["sleep_stress"] = sl["avgSleepStress"]
sleep["sleep_resp"] = sl["averageRespiration"]
# window length is kept only for the unit / consistency check in the audit
sleep["sleep_window_h"] = (pd.to_datetime(sl["sleepEndTimestampGMT"]) -
                           pd.to_datetime(sl["sleepStartTimestampGMT"])).dt.total_seconds() / 3600
# Fallback for the ~31 fragmentary nights with no REM/stage split: window minus awake time.
sleep["sleep_hours_all"] = sleep["sleep_hours"].fillna(sleep["sleep_window_h"] - sleep["awake_h"])
d = d.join(sleep, how="left")

# ----------------------------------------------------------------- HRV (health status)
hs = read_json_list("wellness", "*_healthStatusData.json")
rows = []
for r in hs:
    row = {"date": pd.to_datetime(r["calendarDate"]), "upd": r.get("updateTimestampUTC", "")}
    for m in r.get("metrics", []):
        if m["type"] == "HRV":
            row["hrv"], row["hrv_status"] = m.get("value"), m.get("status")
        elif m["type"] == "HR":
            row["hs_overnight_hr"] = m.get("value")
    rows.append(row)
h = (pd.DataFrame(rows).sort_values(["date", "upd"]).drop_duplicates("date", keep="last")
     .set_index("date").drop(columns="upd"))
h["hrv_baseline_reliable"] = ~h["hrv_status"].isin(["ONBOARDING", "UNKNOWN"]) & h["hrv"].notna()
d = d.join(h, how="left")
d["hrv_baseline_reliable"] = d["hrv_baseline_reliable"].eq(True)   # False also when HRV is absent

# ----------------------------------------------------------------- training: daily from activities
g = act_clean.groupby("date")
tr = pd.DataFrame({
    "sessions": g.size(),
    "sessions_ge10min": g["hours"].apply(lambda s: int((s >= 10 / 60).sum())),   # excludes very short rides/blips
    "train_hours": g["hours"].sum(),
    "train_load": g["load"].sum(min_count=1),
    "avg_rpe": g["rpe"].mean(),
    "avg_feel": g["feel"].mean(),
})
d = d.join(tr, how="left")
for c in ["sessions", "sessions_ge10min", "train_hours", "train_load"]:
    d[c] = d[c].fillna(0)                      # no activity recorded that day == 0 sessions

# ----------------------------------------------------------------- Garmin acute/chronic load (many snapshots/day)
ac = pd.DataFrame(read_json_list("metrics", "MetricsAcuteTrainingLoad_*.json"))
ac["date"] = epoch_ms_to_date(ac["calendarDate"])      # epoch ms at 00:00 of the calendar date
ac = ac.sort_values(["date", "timestamp"])
ac_day = ac.groupby("date").last()                      # last snapshot of the day = end-of-day value
d["acute_load"] = ac_day["dailyTrainingLoadAcute"].reindex(d.index)
d["chronic_load"] = ac_day["dailyTrainingLoadChronic"].reindex(d.index)
d["acwr_status"] = ac_day["acwrStatus"].reindex(d.index)

# ----------------------------------------------------------------- VO2max
mm = pd.DataFrame(read_json_list("metrics", "MetricsMaxMetData_*.json"))
mm["date"] = pd.to_datetime(mm["calendarDate"])
mm = mm.sort_values(["date", "updateTimestamp"]).drop_duplicates("date", keep="last").set_index("date")
d["vo2max_reading"] = mm["vo2MaxValue"].reindex(d.index)      # only on days Garmin wrote a value
d["vo2max"] = d["vo2max_reading"].ffill()                      # carried forward = current estimate

d["intensity_total_min"] = d["intensity_mod_min"] + 2 * d["intensity_vig_min"]   # Garmin counts vigorous x2
d.index.name = "date"
daily_cols = ["sessions", "sessions_ge10min", "train_hours", "train_load", "avg_rpe", "avg_feel", "acute_load", "chronic_load",
              "acwr_status", "vo2max", "vo2max_reading",
              "sleep_hours", "sleep_score", "sleep_stress", "sleep_resp", "deep_h", "light_h", "rem_h", "awake_h",
              "sleep_window_h", "sleep_hours_all", "stress_avg", "rhr", "hrv", "hrv_status", "hrv_baseline_reliable", "hs_overnight_hr",
              "bb_high", "bb_low", "bb_wake", "bb_charged", "bb_drained",
              "steps", "intensity_mod_min", "intensity_vig_min", "intensity_total_min"]
d = d[daily_cols]
d.to_csv(TAB / "daily.csv")

# ----------------------------------------------------------------- weekly (Monday-start)
w = d.copy()
w["week_start"] = w.index - pd.to_timedelta(w.index.dayofweek, unit="D")


def mean_min_days(s):
    return s.mean() if s.notna().sum() >= MIN_VALID_DAYS_PER_WEEK else np.nan


# hrv only from reliable (non-ONBOARDING) days in a separate column
w["hrv_reliable"] = w["hrv"].where(w["hrv_baseline_reliable"])
agg = {
    "sessions": "sum", "sessions_ge10min": "sum", "train_hours": "sum", "train_load": "sum", "avg_rpe": "mean",
    "intensity_total_min": "sum", "steps": mean_min_days,
    "acute_load": "last", "chronic_load": "last", "vo2max": "last",
    "sleep_hours": mean_min_days, "sleep_hours_all": mean_min_days, "sleep_score": mean_min_days, "sleep_stress": mean_min_days,
    "stress_avg": mean_min_days, "rhr": mean_min_days, "hrv": mean_min_days, "hrv_reliable": mean_min_days,
    "bb_high": mean_min_days, "bb_low": mean_min_days, "bb_wake": mean_min_days,
}
wk = w.groupby("week_start").agg(agg)
wk["n_days"] = w.groupby("week_start").size()
wk["n_sleep_nights"] = w.groupby("week_start")["sleep_score"].count()
wk["n_hrv_days"] = w.groupby("week_start")["hrv"].count()
wk["complete_week"] = wk["n_days"] == 7
wk.index.name = "week_start"
wk.to_csv(TAB / "weekly.csv")

# ----------------------------------------------------------------- data dictionary
DD = [
 ("sessions", "daily/weekly", "count", "Activities started that local day (all activity types; 0 if none)", "Fitness summarizedActivities: startTimeLocal (epoch ms, local wall clock)", "daily count; weekly sum"),
 ("sessions_ge10min", "daily/weekly", "count", "Sessions lasting >= 10 min (57% of cycling sessions are shorter, which inflates raw counts)", "derived from duration", "sum"),
 ("sleep_hours_all", "daily/weekly", "hours", "sleep_hours, but for ~31 fragmentary nights without stage split uses sleep window minus awake time (robustness variant)", "derived", "mean"),
 ("train_hours", "daily/weekly", "hours", "Total duration of activities", "summarizedActivities.duration (ms) / 3.6e6", "sum"),
 ("train_load", "daily/weekly", "Garmin load units", "Sum of per-activity EPOC-based training load (1 session has none -> 0)", "summarizedActivities.activityTrainingLoad", "sum"),
 ("avg_rpe", "daily/weekly", "1-10", "Mean perceived exertion of sessions that have it (~2/3 of sessions); NaN otherwise", "workoutRpe / 10 (stored 10..100)", "mean over sessions"),
 ("avg_feel", "daily", "0-100 (steps of 25)", "Mean post-workout 'feel' (50 = neutral)", "workoutFeel", "mean over sessions"),
 ("acute_load", "daily/weekly", "Garmin load units", "Garmin 7-day acute load, last snapshot of the day", "MetricsAcuteTrainingLoad.dailyTrainingLoadAcute", "last value; weekly = last day"),
 ("chronic_load", "daily/weekly", "Garmin load units", "Garmin 28-day chronic load, last snapshot of the day", "MetricsAcuteTrainingLoad.dailyTrainingLoadChronic", "last value"),
 ("acwr_status", "daily", "category", "Garmin acute:chronic status (LOW/OPTIMAL/HIGH/VERY_HIGH/NONE)", "MetricsAcuteTrainingLoad.acwrStatus", "last snapshot"),
 ("vo2max", "daily/weekly", "ml/kg/min", "Current Garmin VO2max estimate (integer, carried forward between updates)", "MetricsMaxMetData.vo2MaxValue", "forward-filled; weekly = last"),
 ("vo2max_reading", "daily", "ml/kg/min", "VO2max only on days Garmin wrote a reading", "MetricsMaxMetData.vo2MaxValue", "-"),
 ("sleep_hours", "daily/weekly", "hours", "Asleep time = deep+light+REM (excludes awake). NaN if stage data missing", "sleepData deep/light/remSleepSeconds / 3600", "mean; keyed by WAKE-UP date"),
 ("sleep_score", "daily/weekly", "0-100", "Garmin overall sleep score", "sleepData.sleepScores.overallScore", "mean"),
 ("sleep_stress", "daily/weekly", "0-100", "Average stress during sleep", "sleepData.avgSleepStress", "mean"),
 ("sleep_resp", "daily", "breaths/min", "Average sleep respiration", "sleepData.averageRespiration", "-"),
 ("deep_h / light_h / rem_h / awake_h", "daily", "hours", "Sleep stage durations", "sleepData *SleepSeconds / 3600", "-"),
 ("sleep_window_h", "daily", "hours", "Sleep end minus start timestamp (consistency check only)", "sleepData sleepEnd/StartTimestampGMT", "-"),
 ("stress_avg", "daily/weekly", "0-100", "Average all-day stress level (Garmin; HRV-derived physiological proxy, not psychological stress)", "UDSFile.allDayStress.aggregatorList[type=TOTAL].averageStressLevel", "mean"),
 ("rhr", "daily/weekly", "bpm", "Resting heart rate", "UDSFile.restingHeartRate", "mean"),
 ("hrv", "daily/weekly", "ms", "Overnight HRV (all statuses incl. ONBOARDING)", "healthStatusData.metrics[type=HRV].value", "mean; keyed by wake-up date"),
 ("hrv_status", "daily", "category", "ONBOARDING / UNKNOWN / BELOW / IN_RANGE / ABOVE", "healthStatusData.metrics[type=HRV].status", "-"),
 ("hrv_baseline_reliable", "daily", "bool", "False for ONBOARDING/UNKNOWN/missing HRV", "derived", "-"),
 ("hrv_reliable (weekly only)", "weekly", "ms", "Weekly mean of HRV excluding ONBOARDING/UNKNOWN days", "derived", "mean"),
 ("hs_overnight_hr", "daily", "bpm", "Overnight HR from health-status file (cross-check of rhr only)", "healthStatusData.metrics[type=HR].value", "-"),
 ("bb_high / bb_low", "daily/weekly", "0-100", "Highest / lowest Body Battery of the day", "UDSFile.bodyBattery.bodyBatteryStatList HIGHEST/LOWEST", "mean"),
 ("bb_wake", "daily/weekly", "0-100", "Body Battery at wake-up (SLEEPEND)", "bodyBatteryStatList SLEEPEND", "mean"),
 ("bb_charged / bb_drained", "daily", "points", "Body Battery charged / drained", "UDSFile.bodyBattery.chargedValue/drainedValue", "-"),
 ("steps", "daily/weekly", "steps", "Total steps (weekly = mean per day)", "UDSFile.totalSteps", "mean"),
 ("intensity_mod_min / vig_min / total_min", "daily/weekly", "minutes", "Moderate, vigorous; total = moderate + 2 x vigorous (Garmin convention)", "UDSFile.moderate/vigorousIntensityMinutes", "sum"),
 ("week_start", "weekly", "date", "Monday of the ISO week", "derived", "-"),
 ("n_days / complete_week", "weekly", "count/bool", "Days of data in the week; complete = 7 (first and last weeks are partial)", "derived", "-"),
 ("n_sleep_nights / n_hrv_days", "weekly", "count", "Valid sleep-score / HRV days in the week; weekly means need >= 4", "derived", "-"),
 ("activity_group", "activities_clean", "category", "cycling(+indoor) / strength / running(+treadmill) / swimming / hiit / yoga_pilates / other", "derived from activityType", "-"),
]
pd.DataFrame(DD, columns=["column", "table", "unit", "description", "source_field", "aggregation"]).to_csv(
    TAB / "data_dictionary.csv", index=False)

print(f"daily: {d.shape}  {d.index.min().date()} -> {d.index.max().date()}")
print(f"weekly: {wk.shape}  complete weeks: {int(wk['complete_week'].sum())}")
print(f"activities: {len(act_clean)};  empty sleep stubs dropped: {n_sleep_raw - len(sl)}")
