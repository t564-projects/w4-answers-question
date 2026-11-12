"""Step 2 supplement - long-term trend of every measure over complete weeks (Spearman vs time, Theil-Sen slope per 26 weeks).

CIs for the slope are the Theil-Sen 95% interval, which ignores autocorrelation (so it is too narrow);
the Spearman-vs-time CI uses the 4-week moving-block bootstrap. Output: tables/weekly_trends.csv
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
import pandas as pd
from scipy import stats
from common import TAB, TRAIN, WELL

B, BLOCK, SEED = 2000, 4, 42
w = pd.read_csv(TAB / "weekly.csv", parse_dates=["week_start"], index_col="week_start")
w = w[w.complete_week]
w["t"] = np.arange(len(w))
cols = ["sessions", "sessions_ge10min", "train_hours", "train_load", "vo2max"] + list(WELL)
rows = []
for c in cols:
    s = w[c].dropna(); t = w.loc[s.index, "t"].values.astype(float); y = s.values
    n = len(y)
    rho = stats.spearmanr(t, y)[0]
    rng = np.random.default_rng(SEED + n)
    nb = int(np.ceil(n / BLOCK)); st = rng.integers(0, n - BLOCK + 1, size=(B, nb))
    idx = (st[:, :, None] + np.arange(BLOCK)).reshape(B, -1)[:, :n]
    ty, yy = stats.rankdata(t[idx], axis=1), stats.rankdata(y[idx], axis=1)
    a, b = ty - ty.mean(1, keepdims=True), yy - yy.mean(1, keepdims=True)
    br = (a * b).sum(1) / np.sqrt((a ** 2).sum(1) * (b ** 2).sum(1))
    lo, hi = np.nanpercentile(br, [2.5, 97.5])
    sl, ic, slo, shi = stats.theilslopes(y, t)
    rows.append(dict(measure=c, n_weeks=n, first_week=s.index.min().date(), last_week=s.index.max().date(), spearman_vs_time=rho,
                     ci_lo=lo, ci_hi=hi, ci_excludes_0=bool(lo > 0 or hi < 0), theil_sen_per_26_weeks=sl * 26,
                     ts_ci_lo_naive=slo * 26, ts_ci_hi_naive=shi * 26, first_8wk_mean=y[:8].mean(), last_8wk_mean=y[-8:].mean()))
tr = pd.DataFrame(rows)
tr.to_csv(TAB / "weekly_trends.csv", index=False)
print(tr.round(2).to_string())
