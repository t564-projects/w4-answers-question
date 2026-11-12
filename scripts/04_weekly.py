"""Step 2 c, d, e, g - weekly correlations (raw / detrended), same-week vs next-week, wellness stretches, robustness.

Outputs (tables/): weekly_correlations.csv, weekly_lag.csv, weekly_wellness_intercorr.csv, wellness_stretches.csv,
                   stretch_null_rates.csv, stretches_robustness.csv, robustness_summary.csv
         (figures/): weekly_corr_heatmaps.png, weekly_lag_heatmaps.png, weekly_timeline.png
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.nonparametric.smoothers_lowess import lowess
from statsmodels.stats.multitest import multipletests
from common import FIG, TAB, WELL

B, BLOCK, SEED = 2000, 4, 42
TRAIN_MAIN = {"sessions_ge10min": "Sessions >=10 min", "train_hours": "Training hours", "train_load": "Training load", "vo2max": "VO2max"}
WNAME = {k: v[0] for k, v in WELL.items()}
WELL_ORI = {k: v[1] for k, v in WELL.items()}

wk_all = pd.read_csv(TAB / "weekly.csv", parse_dates=["week_start"], index_col="week_start")
wk_all = wk_all[wk_all.complete_week].copy()
wk_all["t"] = np.arange(len(wk_all))

VARIANTS = {
    "main": {},
    "excl_partial_months": {"drop_months": ["2025-04", "2026-11"]},
    "hrv_era_only": {"start": "2025-10-06"},
    "hrv_incl_onboarding": {"swap_w": {"hrv_reliable": "hrv"}},
    "sleep_hours_all": {"swap_w": {"sleep_hours": "sleep_hours_all"}},
    "sessions_raw": {"swap_t": {"sessions_ge10min": "sessions"}},
}


def variant_frame(name):
    v = VARIANTS[name]
    w = wk_all.copy()
    if "drop_months" in v:
        w = w[~w.index.to_period("M").astype(str).isin(v["drop_months"])]
    if "start" in v:
        w = w[w.index >= v["start"]]
    out = pd.DataFrame(index=w.index)
    out["t"] = w["t"]
    for k in TRAIN_MAIN:
        out[k] = w[v.get("swap_t", {}).get(k, k)]
    for k in WELL:
        out[k] = w[v.get("swap_w", {}).get(k, k)]
    return out


def detrend(s, how):
    if how == "raw":
        return s
    m = s.notna()
    r = pd.Series(np.nan, index=s.index)
    x = np.arange(len(s))[m.values].astype(float)
    y = s[m].values.astype(float)
    if how == "linear":
        b, a = np.polyfit(x, y, 1)
        r[m] = y - (a + b * x)
    elif how == "loess":
        r[m] = y - lowess(y, x, frac=0.5, return_sorted=False)
    return r


rng_master = np.random.default_rng(SEED)
_idx_cache = {}


def block_idx(n):
    if n not in _idx_cache:
        rng = np.random.default_rng(SEED + n)
        nblk = int(np.ceil(n / BLOCK))
        starts = rng.integers(0, n - BLOCK + 1, size=(B, nblk))
        _idx_cache[n] = (starts[:, :, None] + np.arange(BLOCK)).reshape(B, -1)[:, :n]
    return _idx_cache[n]


def _rho(RX, RY):
    X = RX - RX.mean(axis=-1, keepdims=True); Y = RY - RY.mean(axis=-1, keepdims=True)
    return (X * Y).sum(-1) / np.sqrt((X ** 2).sum(-1) * (Y ** 2).sum(-1))


def corr_ci(x, y, z=None, minn=20):
    """Spearman rho (or partial Spearman given z) with moving-block-bootstrap 95% CI."""
    arrs = [np.asarray(a, float) for a in ([x, y] if z is None else [x, y, z])]
    ok = np.all([~np.isnan(a) for a in arrs], axis=0)
    arrs = [a[ok] for a in arrs]
    n = len(arrs[0])
    if n < minn:
        return dict(n=n, rho=np.nan, ci_lo=np.nan, ci_hi=np.nan, p_naive=np.nan)

    def stat(A):  # A: list of arrays shape (..., n) already resampled
        R = [stats.rankdata(a, axis=-1) for a in A]
        if len(R) == 2:
            return _rho(R[0], R[1])
        rxy, rxz, ryz = _rho(R[0], R[1]), _rho(R[0], R[2]), _rho(R[1], R[2])
        return (rxy - rxz * ryz) / np.sqrt((1 - rxz ** 2) * (1 - ryz ** 2))
    obs = float(stat(arrs))
    idx = block_idx(n)
    bs = stat([a[idx] for a in arrs])
    lo, hi = np.nanpercentile(bs, [2.5, 97.5])
    if z is None:
        p = stats.spearmanr(arrs[0], arrs[1])[1]
    else:
        t = obs * np.sqrt((n - 3) / (1 - obs ** 2)); p = 2 * stats.t.sf(abs(t), n - 3)
    return dict(n=n, rho=obs, ci_lo=lo, ci_hi=hi, p_naive=p)


# ============================================================ c) correlations, all variants x detrend
rows = []
for vn in VARIANTS:
    f = variant_frame(vn)
    for how in ["raw", "linear", "loess"]:
        D = {c: detrend(f[c], how) for c in list(TRAIN_MAIN) + list(WELL)}
        for tc in TRAIN_MAIN:
            for wc in WELL:
                r = corr_ci(D[tc].values, D[wc].values)
                rows.append(dict(variant=vn, detrend=how, training=tc, wellness=wc, **r))
cr = pd.DataFrame(rows)
cr["q_bh"] = np.nan
for _, g in cr.groupby(["variant", "detrend"]):
    ok = g.p_naive.notna()
    cr.loc[g.index[ok], "q_bh"] = multipletests(g.p_naive[ok], method="fdr_bh")[1]
cr["ci_excludes_0"] = (cr.ci_lo > 0) | (cr.ci_hi < 0)
cr["supported"] = cr.ci_excludes_0 & (cr.q_bh < 0.05)
cr.to_csv(TAB / "weekly_correlations.csv", index=False)

# wellness inter-correlations (detrended, point estimates only; shows how redundant the wellness measures are)
f = variant_frame("main")
Dl = pd.DataFrame({c: detrend(f[c], "linear") for c in WELL})
Dl.corr(method="spearman").round(3).rename(index=WNAME, columns=WNAME).to_csv(TAB / "weekly_wellness_intercorr.csv")

# ============================================================ d) same week vs next week
lrows = []
for vn in ["main", "excl_partial_months", "hrv_era_only"]:
    f = variant_frame(vn)
    for how in ["raw", "linear"]:
        D = {c: detrend(f[c], how) for c in list(TRAIN_MAIN) + list(WELL)}
        for tc in TRAIN_MAIN:
            for wc in WELL:
                y0 = D[wc].values
                y1 = D[wc].shift(-1).values          # wellness in week t+1 (weeks are contiguous)
                r0 = corr_ci(D[tc].values, y0)
                r1 = corr_ci(D[tc].values, y1)
                rp = corr_ci(D[tc].values, y1, z=y0)
                lrows.append(dict(variant=vn, detrend=how, training=tc, wellness=wc,
                                  n_lag0=r0["n"], rho_lag0=r0["rho"], lo_lag0=r0["ci_lo"], hi_lo0=None, **{}) if False else
                             dict(variant=vn, detrend=how, training=tc, wellness=wc,
                                  n_lag0=r0["n"], rho_lag0=r0["rho"], ci_lo_lag0=r0["ci_lo"], ci_hi_lag0=r0["ci_hi"], p_lag0=r0["p_naive"],
                                  n_lag1=r1["n"], rho_lag1=r1["rho"], ci_lo_lag1=r1["ci_lo"], ci_hi_lag1=r1["ci_hi"], p_lag1=r1["p_naive"],
                                  rho_lag1_partial=rp["rho"], ci_lo_lag1_partial=rp["ci_lo"], ci_hi_lag1_partial=rp["ci_hi"], p_lag1_partial=rp["p_naive"]))
lg = pd.DataFrame(lrows)
for col in ["p_lag0", "p_lag1", "p_lag1_partial"]:
    lg["q_" + col[2:]] = np.nan
    for _, g in lg.groupby(["variant", "detrend"]):
        ok = g[col].notna()
        lg.loc[g.index[ok], "q_" + col[2:]] = multipletests(g[col][ok], method="fdr_bh")[1]
for s in ["lag0", "lag1", "lag1_partial"]:
    lg[f"ci_excludes_0_{s}"] = (lg[f"ci_lo_{s}"] > 0) | (lg[f"ci_hi_{s}"] < 0)
lg.to_csv(TAB / "weekly_lag.csv", index=False)

# ============================================================ e) stretches of coordinated wellness change
def zoriented(f, cols):
    Z = pd.DataFrame({c: WELL_ORI[c] * (f[c] - f[c].mean()) / f[c].std() for c in cols})
    return Z


def window_stats(Z, L):
    n = len(Z); res = []
    xs = np.arange(L)
    for i in range(n - L + 1):
        W = Z.iloc[i:i + L]
        sl = []
        for c in Z:
            y = W[c].values
            if np.isnan(y).sum() > 1:
                continue
            m = ~np.isnan(y)
            sl.append(np.polyfit(xs[m], y[m], 1)[0])
        sl = np.array(sl)
        if len(sl) < 6:
            res.append((i, np.nan, np.nan, len(sl))); continue
        dom = np.sign(sl.sum()) or 1
        res.append((i, (np.sign(sl) == dom).mean(), sl.mean(), len(sl)))
    return pd.DataFrame(res, columns=["i", "agreement", "mean_slope", "n_measures"])


def find_stretches(f, cols, L, thr=None):
    Z = zoriented(f, cols)
    ws = window_stats(Z, L)
    if thr is None:
        thr = ws.mean_slope.abs().quantile(0.75)
    ws["flag"] = (ws.agreement >= 0.75) & (ws.mean_slope.abs() >= thr)
    st = []
    cur = None
    for _, r in ws.iterrows():
        if r.flag:
            dr = np.sign(r.mean_slope)
            if cur and r.i <= cur["end_i"] + 1 - 0 and dr == cur["dir"]:
                cur["end_i"] = int(r.i + L - 1)
            else:
                if cur: st.append(cur)
                cur = dict(start_i=int(r.i), end_i=int(r.i + L - 1), dir=dr)
        else:
            if cur and r.i > cur["end_i"] - L + 1:
                pass
    if cur: st.append(cur)
    return Z, ws, thr, st


def null_rate(f, cols, L, thr, nrep=500):
    rng = np.random.default_rng(SEED)
    Z = zoriented(f, cols); n = len(Z); out = []
    for _ in range(nrep):
        Zs = pd.DataFrame({c: np.roll(Z[c].values, rng.integers(0, n)) for c in Z}, index=Z.index)
        ws = window_stats(Zs, L)
        out.append(((ws.agreement >= 0.75) & (ws.mean_slope.abs() >= thr)).mean())
    return np.array(out)


WCOLS = list(WELL)
fm = variant_frame("main")
srows, nrows = [], []
Zmain = zoriented(fm, WCOLS)
mean_tr = fm[["sessions_ge10min", "train_hours", "train_load"]].mean()
sd_tr = fm[["sessions_ge10min", "train_hours", "train_load"]].std()
STRETCH = {}
for L in (4, 6, 8):
    Z, ws, thr, st = find_stretches(fm, WCOLS, L)
    STRETCH[L] = (st, thr)
    nr = null_rate(fm, WCOLS, L, thr)
    obs_rate = ws.flag.mean()
    nrows.append(dict(window_weeks=L, n_windows=len(ws.dropna()), slope_threshold=thr, observed_share_flagged=obs_rate,
                      null_mean=nr.mean(), null_p95=np.percentile(nr, 95), share_null_reps_ge_observed=(nr >= obs_rate).mean()))
    for k, s in enumerate(st, 1):
        idx = fm.index[s["start_i"]:s["end_i"] + 1]
        before = fm.index[max(0, s["start_i"] - 4):s["start_i"]]
        seg = fm.loc[idx]
        row = dict(window_weeks=L, stretch=k, start_week=idx[0].date(), end_week=idx[-1].date(), n_weeks=len(idx),
                   direction="wellness improving" if s["dir"] > 0 else "wellness worsening")
        w = window_stats(Zmain.iloc[s["start_i"]:s["end_i"] + 1], len(idx)) if len(idx) >= 4 else None
        row["agreement"] = w.agreement.iloc[0] if w is not None else np.nan
        row["n_measures"] = w.n_measures.iloc[0] if w is not None else np.nan
        for c in WCOLS:      # raw-unit change: mean of last 2 weeks minus mean of first 2 weeks
            row[f"chg_{c}"] = seg[c].iloc[-2:].mean() - seg[c].iloc[:2].mean()
        for c in ["sessions_ge10min", "train_hours", "train_load"]:
            row[f"{c}_during"] = seg[c].mean()
            row[f"{c}_before4w"] = fm.loc[before, c].mean() if len(before) else np.nan
            row[f"{c}_study_mean"] = mean_tr[c]
            row[f"{c}_during_z"] = (seg[c].mean() - mean_tr[c]) / sd_tr[c]
            row[f"{c}_before4w_z"] = (fm.loc[before, c].mean() - mean_tr[c]) / sd_tr[c] if len(before) else np.nan
        srows.append(row)
pd.DataFrame(nrows).to_csv(TAB / "stretch_null_rates.csv", index=False)
stretch_df = pd.DataFrame(srows)
stretch_df["exceeds_8_weeks"] = stretch_df.n_weeks > 8   # merged run of overlapping windows; adjacent stretches may share turning-point weeks
stretch_df.to_csv(TAB / "wellness_stretches.csv", index=False)

# stretch robustness (6-week windows): does a same-direction stretch overlapping >=50% still appear?
def stretches_for(variant_name, cols, f=None):
    f = variant_frame(variant_name) if f is None else f
    thr6 = STRETCH[6][1]
    _, _, _, st = find_stretches(f, cols, 6, thr=thr6)
    return f, st


main6 = stretch_df[stretch_df.window_weeks == 6].reset_index(drop=True)
rob_rows = []
variants_st = {
    "excl_partial_months": ("excl_partial_months", WCOLS),
    "hrv_era_only": ("hrv_era_only", WCOLS),
    "sleep_score_dropped_hours_all_used": ("sleep_hours_all", [c for c in WCOLS if c != "sleep_score"]),
    "hrv_dropped": ("main", [c for c in WCOLS if c != "hrv_reliable"]),
}
vst = {k: stretches_for(v[0], v[1]) for k, v in variants_st.items()}
for _, r in main6.iterrows():
    s0, e0 = pd.Timestamp(r.start_week), pd.Timestamp(r.end_week)
    row = dict(stretch=int(r.stretch), start_week=r.start_week, end_week=r.end_week, direction=r.direction)
    for vk, (f, st) in vst.items():
        weeks = pd.date_range(s0, e0, freq="7D")
        if np.mean([w in f.index for w in weeks]) < 0.5:
            row[vk] = "not testable (weeks outside variant sample)"
            continue
        found = False
        for s in st:
            s1, e1 = f.index[s["start_i"]], f.index[s["end_i"]]
            ov = (min(e0, e1) - max(s0, s1)).days + 7
            dir_same = (s["dir"] > 0) == (r.direction == "wellness improving")
            if ov >= 0.5 * (e0 - s0).days and dir_same:
                found = True
        row[vk] = found
    rob_rows.append(row)
pd.DataFrame(rob_rows).to_csv(TAB / "stretches_robustness.csv", index=False)

# ============================================================ g) robustness summary of correlations
lin = cr[cr.detrend == "linear"]
rob = []
for (tc, wc), g in lin.groupby(["training", "wellness"]):
    m = g[g.variant == "main"].iloc[0]
    raw = cr[(cr.detrend == "raw") & (cr.training == tc) & (cr.wellness == wc) & (cr.variant == "main")].iloc[0]
    lo = cr[(cr.detrend == "loess") & (cr.training == tc) & (cr.wellness == wc) & (cr.variant == "main")].iloc[0]
    row = dict(training=tc, wellness=wc, rho_raw=raw.rho, supported_raw=bool(raw.supported), rho_linear_detrended=m.rho,
               ci_lo=m.ci_lo, ci_hi=m.ci_hi, q_bh=m.q_bh, supported_detrended=bool(m.supported), rho_loess_detrended=lo.rho,
               supported_loess=bool(lo.supported))
    same = []
    for vn in list(VARIANTS)[1:]:
        gv = g[g.variant == vn].iloc[0]
        row[f"rho_{vn}"] = gv.rho
        row[f"ci_ex0_same_sign_{vn}"] = bool(gv.ci_excludes_0 and np.sign(gv.rho) == np.sign(m.rho))
        same.append(row[f"ci_ex0_same_sign_{vn}"])
    row["survives_all_variants"] = bool(m.supported and all(same))
    rob.append(row)
rob = pd.DataFrame(rob)
rob.to_csv(TAB / "robustness_summary.csv", index=False)

# ============================================================ figures
INK, MUTED = "#1f2937", "#6b7280"


def heat(ax, M, S, title, rows, cols, rl, cl):
    im = ax.imshow(M, cmap="RdBu_r", vmin=-0.6, vmax=0.6, aspect="auto")
    ax.set_xticks(range(len(cols))); ax.set_xticklabels(cl, rotation=40, ha="right", fontsize=8)
    ax.set_yticks(range(len(rows))); ax.set_yticklabels(rl if ax.get_subplotspec().colspan.start == 0 else [], fontsize=8.5)
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            if not np.isnan(M[i, j]):
                ax.text(j, i, f"{M[i, j]:.2f}" + ("*" if S[i, j] else ""), ha="center", va="center", fontsize=7.5,
                        color="white" if abs(M[i, j]) > 0.38 else INK)
    ax.set_title(title, fontsize=9.5, loc="left", color=INK)
    return im


def mats(df, vn, how, rcol="rho", scol="supported"):
    g = df[(df.variant == vn) & (df.detrend == how)]
    M = g.pivot(index="training", columns="wellness", values=rcol).reindex(index=list(TRAIN_MAIN), columns=WCOLS).values
    S = g.pivot(index="training", columns="wellness", values=scol).reindex(index=list(TRAIN_MAIN), columns=WCOLS).fillna(False).values.astype(bool)
    return M, S


fig, axs = plt.subplots(1, 3, figsize=(17, 3.9))
for ax, how, ttl in zip(axs, ["raw", "linear", "loess"], ["Raw weekly values", "Linear trend removed", "LOESS trend removed (frac 0.5)"]):
    M, S = mats(cr, "main", how)
    im = heat(ax, M, S, ttl, list(TRAIN_MAIN), WCOLS, list(TRAIN_MAIN.values()), [WNAME[c] for c in WCOLS])
cb = fig.colorbar(im, ax=axs, fraction=0.012, pad=0.01); cb.set_label("Spearman rho")
fig.suptitle("Same-week Spearman correlations, training vs wellness (* = CI excludes 0 and BH q < 0.05; 28 tests per panel)", x=0.01, ha="left", fontsize=10.5)
fig.savefig(FIG / "weekly_corr_heatmaps.png", dpi=150, bbox_inches="tight"); plt.close(fig)

fig, axs = plt.subplots(1, 3, figsize=(17, 3.9))
for ax, (rc, sc, ttl) in zip(axs, [("rho_lag0", "ci_excludes_0_lag0", "Same week (t, t)"), ("rho_lag1", "ci_excludes_0_lag1", "Next week (t, t+1)"),
                                   ("rho_lag1_partial", "ci_excludes_0_lag1_partial", "Next week, holding wellness(t) fixed")]):
    g = lg[(lg.variant == "main") & (lg.detrend == "linear")]
    M = g.pivot(index="training", columns="wellness", values=rc).reindex(index=list(TRAIN_MAIN), columns=WCOLS).values
    S = g.pivot(index="training", columns="wellness", values=sc).reindex(index=list(TRAIN_MAIN), columns=WCOLS).values.astype(bool)
    im = heat(ax, M, S, ttl, list(TRAIN_MAIN), WCOLS, list(TRAIN_MAIN.values()), [WNAME[c] for c in WCOLS])
fig.colorbar(im, ax=axs, fraction=0.012, pad=0.01).set_label("Spearman rho")
fig.suptitle("Linear-detrended weekly correlations, same week vs next week (* = bootstrap CI excludes 0, uncorrected for multiple tests)", x=0.01, ha="left", fontsize=10.5)
fig.savefig(FIG / "weekly_lag_heatmaps.png", dpi=150, bbox_inches="tight"); plt.close(fig)

fig, axs = plt.subplots(2, 1, figsize=(12, 6.5), sharex=True)
tz = (fm[["train_hours", "train_load"]] - fm[["train_hours", "train_load"]].mean()) / fm[["train_hours", "train_load"]].std()
axs[0].plot(fm.index, tz.rolling(4, min_periods=2).mean()["train_hours"], color="#2a6f97", lw=2, label="Training hours")
axs[0].plot(fm.index, tz.rolling(4, min_periods=2).mean()["train_load"], color="#7a8b99", lw=2, ls="--", label="Training load")
comp = Zmain.mean(axis=1, skipna=True).rolling(4, min_periods=2).mean()
axs[1].plot(fm.index, comp, color="#1b7f79", lw=2, label="Wellness composite (higher = better)")
for ax in axs:
    ax.axhline(0, color="#9ca3af", lw=0.8); ax.grid(axis="y", color="#e5e7eb", lw=0.6); ax.spines[["top", "right"]].set_visible(False)
    for _, r in main6.iterrows():
        ax.axvspan(pd.Timestamp(r.start_week), pd.Timestamp(r.end_week) + pd.Timedelta(days=6),
                   color="#2a9d8f" if r.direction == "wellness improving" else "#e9a23b", alpha=0.16, lw=0)
axs[0].set_ylabel("z-score (4-wk mean)", fontsize=9); axs[1].set_ylabel("z-score (4-wk mean)", fontsize=9)
axs[0].legend(frameon=False, fontsize=8, loc="upper left"); axs[1].legend(frameon=False, fontsize=8, loc="upper left")
fig.text(0.01, 0.005, "Shading = 6-week stretches where >=75% of wellness measures moved the same way (teal = improving, amber = worsening)", fontsize=8, color=MUTED)
fig.tight_layout(rect=(0, 0.02, 1, 1)); fig.savefig(FIG / "weekly_timeline.png", dpi=150); plt.close(fig)

pd.set_option("display.width", 250)
print(pd.DataFrame(nrows).round(3).to_string())
print(main6.iloc[:, :8].to_string())
print(pd.DataFrame(rob_rows).to_string())
print(rob[["training", "wellness", "rho_raw", "rho_linear_detrended", "ci_lo", "ci_hi", "q_bh", "supported_raw", "supported_detrended", "survives_all_variants"]].round(2).to_string())
