# What the Garmin data shows, April 2025 – November 2026

Every number below comes from a file in `output/tables/` (named in brackets). Figures are in `output/figures/`. This is one person over about 19 months (spanning 20 calendar months, the first and last partial), so everything is **descriptive**. Nothing here shows that training caused a change in wellness, or the reverse.

**How to read the statistics.** ρ (Spearman correlation) runs from −1 to +1; by convention about 0.1 is small, 0.3 moderate, 0.5 large. The 95% interval (CI) is the range of values the data can't rule out; if it includes 0, the data can't rule out "no relationship". "Detrended" means each series' slow long-term drift was removed, so two things that merely both drifted don't look related. *q* is a p-value adjusted for testing 32 pairs at once; q below 0.05 is the bar I used for "supported". Weekly values are autocorrelated, so intervals come from a block bootstrap and are wider than naive ones.

**Partial months.** April 2025 (26 days, starts on the 5th) and November 2026 (12 days) are incomplete. Training numbers for months are per-week rates so they stay comparable; both months are flagged in `monthly_summary.csv`.

---

## 1. The question

Between April 2025 and 12 November 2026, how did your training (sessions, hours, training load, VO2max) and wellness (sleep, stress, resting heart rate, HRV, Body Battery) change month by month, and when did they move together or in opposite directions?

## 2. Headline findings

1. **Training rose in summer 2026, as a bump rather than a steady climb.** Hours per week were 3.3 in May 2026 and 7.1, 7.7 and 6.8 in Jul–Sep 2026; load per week went from 249.7 to 459.8, 465.6 and 384.8 [`monthly_summary.csv`]. Over the whole period, hours show no clear trend (ρ vs time 0.31, CI −0.04 to 0.53; first 8 weeks 6.3 h vs last 8 weeks 6.2 h) and load is flat (ρ −0.05, CI −0.38 to 0.21) [`weekly_trends.csv`]. Session *counts* rose much more (6.6 → 15.8 per week, first vs last 8 weeks; ρ 0.59, CI 0.31 to 0.73), but many added sessions are very short rides. VO2max rose from 41.9 to 44.4 (ρ vs time 0.64, CI 0.23 to 0.83) [`weekly_trends.csv`].
2. **The clearest long-term change in wellness is shorter sleep.** Average sleep fell from 7.2 h (first 8 weeks) to 6.0 h (last 8 weeks); ρ vs time −0.46, CI −0.62 to −0.16 [`weekly_trends.csv`]. Sleep score drifted down less clearly (72.9 → 67.7; ρ −0.25, CI −0.45 to 0.01), as did Body Battery high (75.4 → 63.8; ρ −0.27, CI −0.49 to 0.01). Resting HR (ρ −0.09), HRV (ρ −0.02) and daily stress (ρ 0.13) show no clear drift; all three CIs include 0.
3. **Your wellness measures swing together in multi-week waves.** The detection method found nine stretches of 6 or more weeks in which at least 75% of the wellness measures moved the same way [`wellness_stretches.csv`]. 25.6% of 6-week windows qualified, against 1.6% on average when each measure was shifted independently in time [`stretch_null_rates.csv`]. Caution: the measures overlap heavily (Body Battery high vs daily stress ρ = −0.87; Body Battery at wake vs sleep score ρ = 0.80) [`weekly_wellness_intercorr.csv`], so this is closer to "one or two signals" than eight independent confirmations.
4. **Week to week, training and wellness line up only weakly. No pair passes the multiple-testing correction.** Of 32 training × wellness pairs, 0 are "supported" [`weekly_correlations.csv`]. The strongest is training hours vs daily stress: ρ = −0.34 (CI −0.55 to −0.08, q = 0.055), i.e. busier weeks tended to have somewhat lower daily stress. Every other pair has |ρ| ≤ 0.26.
5. **A faint, uncertain next-week pattern.** Before correction, 8 of 32 next-week intervals exclude 0, versus 2 of 32 for same-week; none has q below 0.05 (smallest q = 0.13) [`weekly_lag.csv`]. The direction is consistent: more training in a week goes with higher HRV (ρ 0.31 for hours, n = 57 weeks, lower bound essentially 0), higher Body Battery (ρ 0.20–0.25 for hours and load) and lower daily stress (ρ −0.22 for hours, −0.31 for load) the following week; session counts show the same direction but weaker.
6. **Month by month there is no stable relationship.** Of 19 month-to-month changes, 8 were "together", 4 "opposite" and 7 unclear [`monthly_direction_summary.csv`] (definitions in section 5).

## 3. How training changed over time

*What the data shows* [`monthly_summary.csv`, `mix_monthly.csv`, `figures/monthly_training.png`, `figures/mix_monthly.png`]:

- **Apr–Sep 2025:** 3.2–8.0 h/week. May 2025 was the high point (8.0 h/week, 35 h in total), June fell to 3.2 h/week. Load stayed 391–473 per week in Jun–Sep 2025.
- **Oct–Nov 2025:** session counts jumped (10.6 and 15.2 per week) while hours stayed 4.3 and 5.8 and load *fell* (325.7, 306.1). Sessions of at least 10 minutes were 7.9 and 10.0 per week, so many of the extra sessions were short.
- **Winter–spring 2026:** a long dip. Hours per week were 3.9 in Jan 2026 and 2.5 in Mar 2026 (the lowest month); load was 211.4 in Jan and 145.6 in Mar (the lowest month).
- **Apr 2026:** 17.7 sessions per week but only 6.3 of at least 10 minutes, and 3.7 hours. May 2026: 3.3 hours.
- **Jul–Oct 2026:** the high-volume period: 7.1, 7.7, 6.8 and 5.7 h/week; load 459.8, 465.6, 384.8 and 383.8. November 2026 (12 days only): 6.4 h/week and 474.1 load.
- **VO2max** (a coarse, whole-number estimate): monthly mean lowest in Jul 2025 (41.3), highest in Oct 2026 (44.6).
- **Mix:** comparing May 2025–Mar 2026 with Apr–Oct 2026 [`mix_eras.csv`], cycling's share of sessions went from 33.6% to 63.6%, of hours from 17.2% to 37.8%, of load from 10.5% to 40.9%. Running's share of load fell from 63.1% to 42.7%. Swimming went from 8.8% of hours to 0 (no swims recorded in Apr–Oct 2026). Strength's share of hours rose from 28.2% to 36.4%. The mix differs substantially between the two periods (Cramér's V 0.36 on session counts). Over the whole archive, cycling is 49.9% of sessions but 25.8% of hours and 23.2% of load [`audit_activity_mix_overall.csv`].

*Possible interpretation (not measured):* the session-count spikes (Oct–Nov 2025, Apr 2026) combined with low hours suggest bursts of very short activities, for example short rides, rather than more training. The data can't say what those rides were for.

## 4. How wellness changed over time

*What the data shows* [`monthly_summary.csv`, `figures/monthly_wellness.png`]:

- **Sleep hours:** about 7.0–7.2 in Jul–Aug 2025; 6.5 in Oct 2025; 6.0 in Sep 2026 and 5.7 in Oct 2026 (the lowest full month).
- **Sleep score:** peak 80.1 in Aug 2025; lows of 66.1 (Oct 2025) and 66.4 (Dec 2025); 67.5 and 67.7 in Sep and Oct 2026.
- **Daily stress:** lowest 28.6 (Aug 2026); highest 38.5 (Dec 2025); 36.8 in May 2026.
- **Resting HR:** lowest 53.7 (Sep 2025); highest 60.1 (Jun 2026); back down to 54.5 in Aug 2026.
- **HRV** (monthly mean, from Oct 2025 once the onboarding days are excluded): 55.8 in Oct 2025; 61.6 in Feb 2026; 50.9 in Jun 2026; 63.5 in Aug 2026; 55.1 in Oct 2026.
- **Body Battery high:** peaks of 86.3 (Aug 2025), 84.9 (Feb 2026) and 85.4 (Aug 2026); troughs of 59.8 (Oct 2025), 59.4 (Dec 2025) and 62.8 (Oct 2026).
- **Pattern:** good stretches peak around Aug 2025, Feb 2026 and Aug 2026, with poorer periods in between (Oct–Dec 2025, May–Jun 2026, Sep–Nov 2026). The stretch table dates these: wellness worsening Sep 8–Oct 27 2025, improving Oct 13–Nov 24 2025, worsening Nov 10–Dec 22 2025, improving Jan 5–Feb 23 2026, worsening Feb 23–May 18 2026 (13 weeks, a merged run), improving Jun 29–Aug 3 2026, worsening Aug 3–Sep 21 2026 [`wellness_stretches.csv`, `figures/weekly_timeline.png`]. Two earlier stretches fall in Apr–Jun 2025.

*Possible interpretation (not measured):* the repeated pattern of peaks about six months apart is intriguing but 19 months can show at most about three cycles, so I wouldn't call it seasonal.

## 5. How training and wellness relate

**Month to month** [`monthly_direction_summary.csv`, `monthly_direction_long.csv`]. "Together" = training (hours and load both) up with most wellness measures better, or both down with most worse. "Opposite" = training up with wellness worse, or down with wellness better. These labels, and the "flat" threshold behind them (changes under 0.25 SD), are my own conventions; I did not test other thresholds.
- *Together (8 months):* May 2025, Oct 2025, Feb 2026 (training up, all 8 wellness measures better), Mar 2026, May 2026, Jun 2026, Jul 2026, Sep 2026 (training down, all 8 measures worse).
- *Opposite (4 months):* Aug 2025 (training down, all 7 measures better), Jan 2026, Apr 2026 (training up, none better, 4 worse) and Nov 2026 (partial; training up, 5 worse).
- *Unclear (7 months).* Excluding the two comparisons that involve a partial month (May 2025, Nov 2026) gives 7 together, 3 opposite, 7 unclear.

**Week to week** [`weekly_correlations.csv`, `figures/weekly_corr_heatmaps.png`]. Using weeks with a full 7 days (83 weeks; 57 with usable HRV). After removing each series' linear trend, correlations are small: the median |ρ| across the 32 pairs is 0.12 and the largest is 0.34. The one that stands out, training hours vs daily stress (−0.34, CI −0.55 to −0.08), narrowly misses the corrected threshold (q = 0.055). Sleep hours and sleep score show essentially no link with training (|ρ| ≤ 0.13 for every training measure).

**Next week** [`weekly_lag.csv`, `figures/weekly_lag_heatmaps.png`]. Training hours in week t vs wellness in week t+1: HRV ρ 0.31 (n = 57), Body Battery at wake 0.21, daily stress −0.22. Holding that week's own wellness fixed, training hours also relate to lower resting HR the next week (ρ −0.27, CI −0.47 to −0.06). All intervals are wide and none survives correction.

**Stretches and what training looked like** [`wellness_stretches.csv`; z-scores are relative to the whole study, so 0 = average]:
- Jun 29–Aug 3 2026, wellness *improving*: training hours well above average (+0.98), after four below-average weeks (−0.28).
- Aug 3–Sep 21 2026, wellness *worsening*: training stayed high (+0.87 during, +1.11 in the 4 weeks before).
- May 26–Jun 30 2025, wellness *worsening*: training hours above average (+0.57).
- Feb 23–May 18 2026, wellness *worsening*: training hours below average (−0.70).
- Jan 5–Feb 23 2026, wellness *improving*: training load below average (−0.84).

So wellness improved in both low-load and high-training stretches, and worsened in both high- and low-training stretches. The data shows no consistent training pattern around these waves.

*Possible interpretations (none tested here):* (a) the high-training bump of summer 2026 coincided first with a wellness rise, then a fall, which could reflect accumulated fatigue, but the spring 2026 fall happened when training was low, so fatigue can't be the whole story; (b) something unmeasured (workload, travel, illness, season, life events) could drive both the waves and, separately, training; (c) because Garmin's wellness measures are built partly from the same signals, their agreement with each other is partly by construction.

## 6. What did NOT hold up in the robustness checks

Variants run [`weekly_correlations.csv`, `robustness_summary.csv`, `stretches_robustness.csv`]: dropping the partial months; HRV-era weeks only; including the HRV onboarding days; replacing sleep hours with a version covering the 31 fragmentary nights; raw sessions instead of sessions ≥10 min; dropping the sleep score or HRV from the stretch detection.

- **No weekly relationship survives all checks.** 0 of 32 training × wellness pairs are supported in the main analysis, so 0 survive across variants.
- **Training hours vs daily stress is stable in sign but not in certainty.** Across 18 combinations of variant and detrending the correlation stays between −0.36 and −0.26, but the interval includes 0 in 3 of them (excluding partial months with no detrending; HRV-era weeks with linear or LOESS detrending, e.g. −0.26, CI −0.57 to 0.10) and q is never below 0.05.
- **Sessions vs daily stress does not hold with raw sessions.** The ≥10-minute version has ρ = −0.26 (CI −0.45 to −0.02); with raw session counts it is no longer one of the intervals that exclude 0.
- **Raw correlations involving VO2max were a shared-drift artefact.** Raw ρ with sleep hours −0.30 and with Body Battery high −0.27 become −0.01 and −0.07 once the linear trend is removed.
- **HRV results are fragile.** Including the 18 onboarding days moves the training-load vs HRV correlation from −0.20 (CI −0.46 to 0.13) to 0.00 (CI −0.34 to 0.26), and the HRV pairs rest on only 57 weeks.
- **Sleep score vs sleep hours.** Swapping them changes nothing material: training hours vs sleep score is 0.12, vs sleep hours 0.01, vs the gap-filled sleep hours 0.07. The "no link with sleep" conclusion survives; the weak daily-stress link does not depend on which sleep measure is used.
- **"Training rose" depends on the measure.** It holds for session counts and VO2max over the whole period, not for hours (CI includes 0) or load (flat). It holds for hours and load only as the summer-2026 bump.
- **Stretches mostly survive.** The main 6-week stretches were found again in the sleep-score-dropped and HRV-dropped versions in every case. In the HRV-era-only version the Sep 8–Oct 27 2025 stretch was not found (the version keeps only about half of its weeks), and the two earliest stretches (Apr–Jun 2025) can't be tested in some variants because the weeks fall outside the sample. Caveat: about a quarter of windows are flagged by construction, so only the comparison with the shifted-series reference (point 3 above) says anything about chance.
- **Not checked:** other thresholds for the monthly "flat" cutoff or for the stretch criterion.

## 7. Questions the data can't answer

- **Why did sleep get shorter?** The watch records only the sleep it detects; schedule, life events or a change in how the device is worn can't be separated from real sleep change. Thirty-one nights have only fragmentary sleep data and a median window of about 3.5 hours [`audit_unit_checks.csv`].
- **Is "stress" psychological?** It is a physiological estimate. Whether it reflects how you felt can't be told from this archive. Whether workout time is treated differently in the daily stress average (which might relate to the training–stress link) was not examined.
- **What were the many short rides?** 57% of cycling sessions last under 10 minutes [`audit_unit_checks.csv`]. The archive doesn't say if they were commutes, errands or exercise.
- **Is the stress–training link, or the possible HRV link next week, real?** Both are below the correction threshold; more data or an independent period would be needed.
- **What drove the waves?** Illness, travel, work and academic load, mood, diet, alcohol and the menstrual cycle are not in this archive; any could explain the waves in section 4.
- **Does the pattern repeat?** With about 19 months, three peaks can't establish a cycle.
- **Does RPE tell a different story?** RPE exists for only two thirds of sessions, and coverage varied from 33% to 84% by month [`audit_coverage_monthly_wide.csv`], so it wasn't used.

---

## Number check and discrepancies found

Every figure quoted above was re-computed from the CSV tables by `scripts/06_verify_summary.py`; the result is in `tables/summary_number_check.csv` (242 of 242 checks match). Three kinds of number are *not* from tables: the rule-of-thumb effect sizes (0.1 / 0.3 / 0.5), the 95% interval level, and the 75% agreement criterion in the stretch method (a design choice, recorded in `analysis_log.md`). The check compares numbers I transcribed from this text, so a number I failed to list could escape it; a scan of the text for unmatched numbers found only those three.

Discrepancies found along the way (all corrected):
1. **Ride length.** My audit script, the first log and my earlier chat message said the median cycling ride was about 9–15 minutes since April 2026. The monthly medians are **5–9 minutes** (`audit_monthly_volume_check.csv`, `audit_unit_checks.csv`).
2. **"19 months".** My audit labelled your 19-month figure wrong. It is roughly right in elapsed time (586 days ≈ 19.3 months); what's accurate is that the data touches 20 calendar months with both ends partial.
3. **Wording slips caught in this summary's first draft:** the Body Battery and stress ranges in headline 5 apply to hours and load only (session counts are weaker); and the −0.28 pre-stretch figure is for the four preceding weeks, not a month.
4. **Heatmap labels** overlapped in the first rendering of the correlation figures (layout only; values unaffected).
