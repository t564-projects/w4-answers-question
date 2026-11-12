# Analysis log

Re-run order: `python scripts/00_copy_raw.py` -> `01_build_tables.py` -> `02_audit.py` (venv: `.venv`, packages: pandas numpy scipy statsmodels matplotlib).

## Step 1 - data audit (decisions, filters, assumptions)

**Raw data handling**
- Original archive is only read by `00_copy_raw.py`; analysis works on `work/raw/`.
- Copied only: UDSFile, sleepData, healthStatusData, MaxMet, AcuteTrainingLoad, TrainingReadinessDTO, TrainingHistory, summarizedActivities. Not copied: user/device/social/profile folders, hydration, zip backups, gear, workouts, personal records.
- File names containing an e-mail address were renamed on copy. Location/GPS, IDs and profile fields are never read; `activityId` is dropped from `activities_clean.csv`.

**Window and calendar**
- Data runs 2025-04-05 to 2026-11-12 (587 days, no calendar gaps). That is 20 calendar months, not 19; Apr-2025 (26 days) and Nov-2026 (12 days) are both partial.
- Weeks start Monday. 85 weeks, 83 complete (Mon 2025-04-07 .. Sun 2026-11-08). First (2 days) and last (4 days) weeks are partial.
- Activity date = date of `startTimeLocal` (epoch ms read as local wall clock). Sleep and HRV are keyed by wake-up date (`calendarDate`), so "sleep on date D" is the night ending that morning.

**Cleaning rules**
- Sleep: 17 stub records with no `calendarDate` (12 retro-only, 5 nap-only) dropped; naps ignored. No duplicate dates and no overlapping files exist; the de-dup step (keep latest) is retained as a no-op safeguard.
- `sleep_hours` = deep + light + REM (excludes awake). 31 nights have a score but no stage split (median window 3.5 h, median score 35). They are left NaN in `sleep_hours`; `sleep_hours_all` falls back to window minus awake time. Use both in robustness.
- Acute/chronic load: Garmin writes several snapshots per day (up to 9); the last one per day is kept. Check: Garmin acute load tracks own 7-day sum of per-activity load (Spearman 0.94, median ratio 1.00).
- MaxMet: last update per day; VO2max is integer-valued (41-45) and forward-filled between ~90 updates, so it is a coarse, step-like series.
- RPE stored x10 -> divided by 10 (1-10). Feel is 0/25/50/75. 67% of sessions have RPE and its coverage varies by month (33-84%): treat as missing-not-at-random.
- Days with no activity = 0 sessions / hours / load. One indoor ride has no load (counted as 0).
- `sessions_ge10min` added because 57% of cycling sessions are < 10 min (median 9 min since Apr-2026), inflating raw session counts.
- HRV: 406 values from 2025-09-18; 18 ONBOARDING days (to 2025-10-05) and 2 UNKNOWN flagged via `hrv_baseline_reliable`; 15 further missing days. SpO2 and skin temperature have no values.
- Weekly wellness means require >= 4 valid days; weekly training values are sums.
- Outliers are flagged (modified z > 3.5) in `audit_outliers_daily.csv` and NOT removed.
- Not used: TrainingReadiness and TrainingHistory (no numeric score; outside the question).

**Where the stated assumptions were wrong or incomplete** (details: `tables/audit_assumptions.csv`)
1. Sleep files do not overlap; the real issue is 17 empty stub records.
2. 20 calendar months, with both ends partial.
3. HRV onboarding covers only 18 days.
4. "Volume rose from April 2026" holds for session counts in April, but they fell back in May; hours and load rose only from July 2026. An earlier session burst in Oct-Nov 2025 had no hours rise.
5. "Cycling dominates" holds for session count only (50% overall; ~3-26% in most 2025 months, 57-78% from Jun-2026). By hours strength leads (31%); by load running leads (54%).
