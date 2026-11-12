# w4-answers-question

This project is part of the EDU T564A class, Week 4: build something that answers a question with data analysis.

## The question

Using my own Garmin "Export Your Data" archive (5 April 2025 to 12 November 2026): **how have my training (sessions, hours, training load, VO2max) and wellness (sleep, stress, resting heart rate, HRV, Body Battery) changed month by month, and when did they move together or in opposite directions?**

The analysis is descriptive only. It cannot show that training caused a change in wellness, or the reverse.

## What we did

1. **Audit** – checked the export against what I expected (units, gaps, partial months, HRV starting late, very short rides inflating session counts) and built clean daily and weekly tables. See `output/audit_report.md`.
2. **Analysis** – monthly trends and direction of change; weekly Spearman correlations (raw and detrended, bootstrap ranges, correction for multiple comparisons); same-week vs next-week; stretches where wellness measures moved together; training mix; robustness checks. See `output/analysis_log.md` for every decision.
3. **Summary** – `output/summary.md`, a plain-language write-up. 242 of 242 numbers were checked against the tables.
4. **Dashboards** (single local HTML files, no external requests, pre-aggregated data only):
   - `output/dashboard_v2.html` – the simple view: three headlines and four weekly charts.
   - `output/dashboard.html` – the detailed view: timeline, monthly heatmap and relationship statistics.

## Main findings

- Sleep fell from about 7.2 to 6.0 hours a night over the period.
- Training hours were about the same at the start and end, with a busier stretch in July–August 2026.
- Weekly training and wellness show no reliable link: 0 of 32 pairs held up after correction. The strongest hint (more training hours with lower daily stress) is weak.

## Data notes

Read `output/data_disclaimer.md`. In short: April 2025 and November 2026 are partial months, HRV only exists from late 2025, device scores are estimates, and several wellness measures overlap.

## Privacy

The raw archive is never modified and is not in this repo. `work/` (a working copy) is gitignored. Outputs exclude name, email, device IDs, profile data, hydration logs and GPS or location fields.

## Reproduce

```
python3 -m venv .venv && .venv/bin/pip install pandas numpy scipy statsmodels matplotlib playwright
.venv/bin/python scripts/00_copy_raw.py     # copy a whitelist of raw files into work/
.venv/bin/python scripts/01_build_tables.py
.venv/bin/python scripts/02_audit.py
.venv/bin/python scripts/03_monthly.py
.venv/bin/python scripts/04_weekly.py
.venv/bin/python scripts/05_trends.py
.venv/bin/python scripts/06_verify_summary.py
.venv/bin/python scripts/07_build_dashboard.py
.venv/bin/python scripts/11_build_dashboard_v2.py
```

Browser checks: `08_test_dashboard.py`, `09_check_dashboard.py`, `10_check_dashboard_tabs.py`, `12_test_dashboard_v2.py`.
