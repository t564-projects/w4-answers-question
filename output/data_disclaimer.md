# Data reliability notes

This dashboard describes one person's Garmin data from 5 April 2025 to 12 November 2026. It is descriptive: it cannot show that training caused a change in wellness, or the reverse. It is not medical advice.

- **Partial months and weeks.** April 2025 (26 days of data) and November 2026 (12 days) are incomplete. The weekly view plots only complete Monday–Sunday weeks (83 weeks, 7 April 2025 to 8 November 2026), so the first 2 days and last 4 days are not shown.
- **HRV starts late.** Overnight HRV exists from 18 September 2025. The first 18 days are flagged by Garmin as onboarding and are excluded, so the HRV panel starts in October 2025 and rests on 57 weeks. HRV results were sensitive to that choice.
- **Sleep hours exclude 31 fragmentary nights.** Those nights have a sleep score but no stage breakdown (median window about 3.5 hours), so they are left out of "Sleep hours" but kept in sleep score and sleep stress. A further 17 empty sleep records were dropped.
- **Session counts are inflated by very short rides.** 57% of cycling sessions last under 10 minutes. Training hours and training load are steadier measures; "Sessions ≥10 min" is provided as a cleaner count.
- **Device scores are estimates.** Stress, Body Battery, sleep score and VO2max are computed by Garmin's own algorithms. Stress is a physiological estimate, not a measure of how stressed you feel. VO2max is a whole-number estimate that changes in steps.
- **The wellness measures overlap.** Body Battery, daily stress and sleep score move closely together (for example Body Battery high against daily stress: correlation −0.87), so agreement between them is not independent evidence.
- **Not shown.** Blood oxygen and skin temperature are empty in the export. Perceived exertion and "feel" exist for only about two thirds of sessions and are not used.
- **"Better" and "worse" are a convention.** Arrows and labels such as "higher is better" are a summarising convention, not a clinical judgement.
- **Stretches are exploratory.** Shaded stretches mark 6 or more weeks in which at least 75% of the wellness measures moved the same way. About a quarter of all windows qualify by construction, and some stretches overlap at turning points.
