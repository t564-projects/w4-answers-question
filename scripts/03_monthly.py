"""Step 2 a, b, f - monthly trends, direction of change, training mix.

Outputs: tables/monthly_summary.csv, monthly_direction_long.csv, monthly_direction_summary.csv,
         mix_monthly.csv, mix_eras.csv; figures/monthly_training.png, monthly_wellness.png, mix_monthly.png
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
from common import FIG, TAB, TRAIN, WELL

d = pd.read_csv(TAB / "daily.csv", parse_dates=["date"], index_col="date")
wk = pd.read_csv(TAB / "weekly.csv", parse_dates=["week_start"], index_col="week_start")
acts = pd.read_csv(TAB / "activities_clean.csv", parse_dates=["date"])
d["hrv_reliable"] = d["hrv"].where(d["hrv_baseline_reliable"])
d["month"] = d.index.to_period("M")
wk["month"] = wk.index.to_period("M")
cal_days = d.groupby("month").apply(lambda g: g.index[0].days_in_month)
n_days = d.groupby("month").size()
partial = (n_days < cal_days)

rows = []
for m in n_days.index:
    g = d[d.month == m]
    wcomp = wk[(wk.month == m) & wk.complete_week]
    for col, lab in TRAIN.items():
        if col == "vo2max":
            v = g[col]
            rows.append(dict(month=str(m), measure=col, domain="training", n_days=int(v.count()), mean=v.mean(), median=v.median(),
                             sd=v.std(), total=np.nan, spread_basis="daily", partial_month=bool(partial[m])))
        else:
            rows.append(dict(month=str(m), measure=col, domain="training", n_days=len(g), mean=g[col].mean() * 7,   # per-week rate
                             median=wcomp[col].median() if len(wcomp) else np.nan, sd=wcomp[col].std() if len(wcomp) > 1 else np.nan,
                             total=g[col].sum(), spread_basis=f"weekly (n={len(wcomp)} complete weeks)", partial_month=bool(partial[m])))
    for col, (lab, o) in WELL.items():
        v = g[col]
        rows.append(dict(month=str(m), measure=col, domain="wellness", n_days=int(v.count()), mean=v.mean(), median=v.median(),
                         sd=v.std(), total=np.nan, spread_basis="daily", partial_month=bool(partial[m])))
ms = pd.DataFrame(rows)
ms.to_csv(TAB / "monthly_summary.csv", index=False)

# ------------------------------------------------ b) direction of change
piv = ms.pivot(index="month", columns="measure", values="mean")
sdm = piv.loc[[str(m) for m in n_days.index if not partial[m]]].std()    # SD of monthly means, full months only
flat_thr = 0.25 * sdm
lrows = []
months = list(piv.index)
for i in range(1, len(months)):
    for col in list(TRAIN) + list(WELL):
        a, b = piv.loc[months[i - 1], col], piv.loc[months[i], col]
        if pd.isna(a) or pd.isna(b):
            continue
        dlt = b - a
        dirn = "flat" if abs(dlt) < flat_thr[col] else ("up" if dlt > 0 else "down")
        o = WELL[col][1] if col in WELL else 0
        good = "" if o == 0 else ("flat" if dirn == "flat" else ("better" if (dlt * o) > 0 else "worse"))
        lrows.append(dict(month=months[i], prev_month=months[i - 1], measure=col, domain="wellness" if col in WELL else "training",
                          prev_mean=a, mean=b, change=dlt, pct_change=100 * dlt / a if a else np.nan, direction=dirn,
                          wellness_better_worse=good, involves_partial_month=bool(partial[pd.Period(months[i])] or partial[pd.Period(months[i-1])])))
dl = pd.DataFrame(lrows)
dl.to_csv(TAB / "monthly_direction_long.csv", index=False)

srows = []
for m in months[1:]:
    t = dl[(dl.month == m) & dl.measure.isin(["train_hours", "train_load"])].set_index("measure").direction
    tl = "up" if (t == "up").all() else ("down" if (t == "down").all() else "mixed/flat")
    w = dl[(dl.month == m) & (dl.domain == "wellness")]
    nb, nw = int((w.wellness_better_worse == "better").sum()), int((w.wellness_better_worse == "worse").sum())
    wl = "better" if nb - nw >= 2 else ("worse" if nb - nw <= -2 else "mixed")
    if tl == "up" and wl == "better" or tl == "down" and wl == "worse":
        rel = "together (same sign)"
    elif tl == "up" and wl == "worse" or tl == "down" and wl == "better":
        rel = "opposite"
    else:
        rel = "unclear/mixed"
    srows.append(dict(month=m, training_hours_load=tl, n_wellness_better=nb, n_wellness_worse=nw, n_wellness_measured=len(w),
                      wellness_label=wl, relationship=rel, involves_partial_month=bool(w.involves_partial_month.any())))
dsum = pd.DataFrame(srows)
dsum.to_csv(TAB / "monthly_direction_summary.csv", index=False)

# ------------------------------------------------ f) training mix
a2 = acts.assign(month=acts.date.dt.to_period("M").astype(str))
GROUPS = ["cycling", "strength", "running", "swimming", "hiit", "yoga_pilates", "other"]
mx = a2.groupby(["month", "activity_group"]).agg(sessions=("hours", "size"), sessions_ge10min=("hours", lambda s: int((s >= 10/60).sum())),
                                                 hours=("hours", "sum"), load=("load", "sum")).reset_index()
full = pd.MultiIndex.from_product([sorted(a2.month.unique()), GROUPS], names=["month", "activity_group"])
mx = mx.set_index(["month", "activity_group"]).reindex(full, fill_value=0).reset_index()
nd = n_days.copy(); nd.index = nd.index.astype(str)
mx["days_in_data"] = mx.month.map(nd)
for c in ["sessions", "hours", "load"]:
    mx[f"{c}_per_week"] = mx[c] / mx.days_in_data * 7
    tot = mx.groupby("month")[c].transform("sum")
    mx[f"{c}_share_pct"] = np.where(tot > 0, 100 * mx[c] / tot, np.nan)
mx["partial_month"] = mx.month.map({str(k): bool(v) for k, v in partial.items()})
mx.to_csv(TAB / "mix_monthly.csv", index=False)

eraA = (a2.month >= "2025-05") & (a2.month <= "2026-03")
eraB = (a2.month >= "2026-04") & (a2.month <= "2026-10")
erows = []
for nm, msk in [("A: 2025-05..2026-03", eraA), ("B: 2026-04..2026-10", eraB)]:
    g = a2[msk].groupby("activity_group").agg(sessions=("hours", "size"), hours=("hours", "sum"), load=("load", "sum")).reindex(GROUPS).fillna(0)
    nweeks = (n_days[[pd.Period(x) for x in sorted(a2[msk].month.unique())]].sum()) / 7
    for grp in GROUPS:
        erows.append(dict(era=nm, activity_group=grp, sessions_per_week=g.loc[grp, "sessions"] / nweeks, hours_per_week=g.loc[grp, "hours"] / nweeks,
                          load_per_week=g.loc[grp, "load"] / nweeks, sessions_share_pct=100 * g.loc[grp, "sessions"] / g.sessions.sum(),
                          hours_share_pct=100 * g.loc[grp, "hours"] / g.hours.sum(), load_share_pct=100 * g.loc[grp, "load"] / g.load.sum()))
er = pd.DataFrame(erows)
ct = pd.crosstab(a2[eraA | eraB].activity_group, np.where(eraA[eraA | eraB], "A", "B"))
chi2, p, dof, _ = stats.chi2_contingency(ct)
cv = np.sqrt(chi2 / ct.values.sum() / (min(ct.shape) - 1))
er["chi2_sessions_A_vs_B"] = chi2; er["cramers_v_sessions"] = cv; er["p_naive"] = p
er.to_csv(TAB / "mix_eras.csv", index=False)

# ------------------------------------------------ figures
INK, MUTED, BLUE, TEAL = "#1f2937", "#6b7280", "#2a6f97", "#1b7f79"


def panel_grid(measures, labels, color, fname, ncols, title):
    n = len(measures); nrows = int(np.ceil(n / ncols))
    fig, axs = plt.subplots(nrows, ncols, figsize=(3.6 * ncols, 2.5 * nrows), sharex=True)
    axs = np.atleast_1d(axs).ravel()
    xs = np.arange(len(months))
    for ax, col, lab in zip(axs, measures, labels):
        s = ms[ms.measure == col].set_index("month").loc[months]
        ax.fill_between(xs, s["mean"] - s["sd"], s["mean"] + s["sd"], color=color, alpha=0.12, lw=0)
        ax.plot(xs, s["mean"], color=color, lw=2)
        pm = s.partial_month.values
        ax.plot(xs[~pm], s["mean"].values[~pm], "o", color=color, ms=4)
        ax.plot(xs[pm], s["mean"].values[pm], "o", mfc="white", mec=color, ms=5.5)   # hollow = partial month
        ax.set_title(lab, fontsize=9.5, loc="left", color=INK)
        ax.grid(axis="y", color="#e5e7eb", lw=0.6); ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(labelsize=7.5, colors=MUTED)
    for ax in axs[n:]:
        ax.axis("off")
    for ax in axs[:n]:
        ax.set_xticks(xs[::3]); ax.set_xticklabels([months[i] for i in range(0, len(months), 3)], rotation=45, ha="right")
    fig.suptitle(title, fontsize=11, x=0.01, ha="left", color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.95)); fig.savefig(FIG / fname, dpi=150); plt.close(fig)


panel_grid(list(TRAIN), ["Sessions / week", "Sessions >=10 min / week", "Training hours / week", "Training load / week", "VO2max (daily mean)"],
           BLUE, "monthly_training.png", 3,
           "Training by month (line = mean; band = +/-1 SD of weekly values (VO2max: daily); hollow marker = partial month)")
panel_grid(list(WELL), [v[0] for v in WELL.values()], TEAL, "monthly_wellness.png", 4,
           "Wellness by month (line = mean; band = +/-1 SD of daily values; hollow marker = partial month)")

OKABE = {"cycling": "#0072B2", "strength": "#E69F00", "running": "#D55E00", "swimming": "#56B4E9",
         "hiit": "#CC79A7", "yoga_pilates": "#009E73", "other": "#9ca3af"}
fig, axs = plt.subplots(2, 1, figsize=(11, 7), sharex=True)
for ax, c, lab in zip(axs, ["hours_per_week", "load_per_week"], ["Hours per week", "Training load per week"]):
    bot = np.zeros(len(months))
    for grp in GROUPS:
        v = mx[mx.activity_group == grp].set_index("month").loc[months, c].values
        ax.bar(range(len(months)), v, bottom=bot, color=OKABE[grp], label=grp, edgecolor="white", linewidth=1.2, width=0.8)
        bot += v
    ax.set_ylabel(lab, fontsize=9); ax.spines[["top", "right"]].set_visible(False); ax.grid(axis="y", color="#e5e7eb", lw=0.6); ax.set_axisbelow(True)
axs[0].legend(ncol=7, fontsize=8, frameon=False, loc="upper left", bbox_to_anchor=(0, 1.15))
axs[1].set_xticks(range(len(months))); axs[1].set_xticklabels([m + ("*" if partial[pd.Period(m)] else "") for m in months], rotation=60, ha="right", fontsize=8)
fig.text(0.01, 0.005, "* partial month in the archive (rates are per week of available data)", fontsize=8, color=MUTED)
fig.tight_layout(); fig.savefig(FIG / "mix_monthly.png", dpi=150); plt.close(fig)
print(dsum.to_string()); print(er.round(1).to_string()); print("flat thresholds", flat_thr.round(2).to_dict())
