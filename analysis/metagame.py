#!/usr/bin/env python3
"""How the metagame moves: usage over time, and whether it follows replicator dynamics.

1. Heatmap of monthly usage (share of teams with the species) for the most used species, sorted by the month of
   their peak; for Gen 9 OU and for VGC across all Gen 9 regulations (regulation changes marked).
2. Replicator test, per format: does a species that over-performs this month get used more next month?
       log(u_{s,t+1} / u_{s,t}) = eta * (w_{s,t} - 0.5) + month effect + noise
   with w = rating-adjusted win rate (0.5 + mean(won - E_elo)). In continuous time the replicator equation is
   d log u_s / dt = f_s - f_bar; eta is the response per month and per unit of win-rate edge.
   Species-months with usage >= 1% in both months; month fixed effects by within-month demeaning (weighted).

Writes figures/meta_{family}.png, figures/replicator.png, results/replicator.json.
Usage: .venv/bin/python analysis/metagame.py
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import SEQ, SERIES, TEXT, TEXT2, connect, save_result, savefig, species_sql, style  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402

HEAT = [("gen9ou", "Gen 9 OU"), ("vgc", "VGC, all Gen 9 regulations")]
REPL = [("gen9ou", "Gen 9 OU"), ("gen9nationaldex", "Gen 9 National Dex"), ("gen9doublesou", "Gen 9 Doubles OU")]


def monthly(c, where, rated_only):
    src = "rated" if rated_only else "battles"
    extra = ", avg(won - E) + 0.5 as adj" if rated_only else ""
    cols = (", p1_won as won, 1 / (1 + pow(10, -dr / 400)) as E", ", 1 - p1_won, 1 / (1 + pow(10, dr / 400))") \
        if rated_only else ("", "")
    return c.sql(f"""
        with b as (select date_trunc('month', to_timestamp(t_start)) as m, formatid, list_distinct(team1) t1,
                          list_distinct(team2) t2 {', p1_won, dr' if rated_only else ''}
                   from {src} where {where} and t_start is not null and len(team1) > 0),
             n as (select m, count(*) * 2 as slots, mode(formatid) as fmt from b group by m),
             t as (select m, unnest(t1) as sp {cols[0]} from b union all select m, unnest(t2) {cols[1]} from b)
        select t.m, sp, count(*) as games {extra}, any_value(n.slots) as slots, any_value(n.fmt) as fmt
        from t join n using (m) group by t.m, sp""").df()


def heatmap(c, fam, label):
    d = monthly(c, species_sql(fam), False)
    d["u"] = d.games / d.slots
    tot = d.groupby("sp").games.sum().nlargest(35).index
    P = d[d.sp.isin(tot)].pivot(index="sp", columns="m", values="u").fillna(0)
    months = sorted(d.m.unique())
    P = P.reindex(columns=months, fill_value=0)
    nb = d.groupby("m").slots.first().reindex(months) / 2
    P = P.loc[:, nb >= 500]  # months with too few replays are noise
    com = (P.values * np.arange(P.shape[1])).sum(1) / P.values.sum(1)  # usage-weighted mean month = order of arrival
    P = P.iloc[np.argsort(com)]
    style()
    fig, ax = plt.subplots(figsize=(12, 9))
    im = ax.imshow(100 * P.values, aspect="auto", cmap=SEQ, vmin=0, vmax=np.percentile(100 * P.values, 99))
    mm = pd.to_datetime(P.columns)
    ticks = [j for j, t in enumerate(mm) if t.month in (1, 7)]
    ax.set_xticks(ticks, [mm[j].strftime("%Y-%m") for j in ticks], fontsize=8.5)
    ax.set_yticks(range(len(P)), P.index, fontsize=8.5)
    ax.grid(False)
    if fam == "vgc":  # mark where the dominant regulation changes
        fm = d.groupby("m").fmt.first().reindex(P.columns)
        prev = None
        for j, f in enumerate(fm):
            reg = f.replace("gen9vgc", "").replace("bo3", "")
            if reg != prev:
                ax.axvline(j - 0.5, color="white", lw=2)
                ax.text(j - 0.3, -0.8, f"{reg[-1].upper()} '{reg[2:4]}", fontsize=8, color=TEXT2, ha="left",
                        va="bottom")
                prev = reg
    cb = fig.colorbar(im, ax=ax, shrink=0.6)
    cb.set_label("share of teams (%)", color=TEXT2)
    ax.set_title(f"{label}: the metagame month by month", pad=28 if fam == "vgc" else 8)
    ax.text(0, -0.07, "35 most used species, in order of arrival (usage-weighted mean month); months with at least 500 replays" + ("; letters: most played regulation" if fam == "vgc" else ""),
            transform=ax.transAxes, fontsize=8.5, color=TEXT2)
    savefig(fig, f"meta_{fam}")


def replicator(c):
    out, curves = {}, {}
    for f, label in REPL:
        d = monthly(c, f"formatid = '{f}'", True)
        d["u"] = d.games / d.slots
        d = d.sort_values(["sp", "m"])
        d["m_next"] = d.m + pd.offsets.MonthBegin(1)
        nx = d[["sp", "m", "u"]].rename(columns={"m": "m_next", "u": "u_next"})
        z = d.merge(nx, on=["sp", "m_next"])
        z = z[(z.u >= 0.01) & (z.u_next >= 0.01) & (z.slots >= 2000)].copy()
        z["y"] = np.log(z.u_next / z.u)
        z["x"] = z.adj - 0.5
        z["w"] = z.games
        for col in ("x", "y"):  # month fixed effects
            z[col + "d"] = z[col] - z.groupby("m")[col].transform(lambda s: np.average(s, weights=z.loc[s.index, "w"]))
        eta = np.sum(z.w * z.xd * z.yd) / np.sum(z.w * z.xd ** 2)
        resid = z.yd - eta * z.xd
        se = np.sqrt(np.sum(z.w ** 2 * z.xd ** 2 * resid ** 2)) / np.sum(z.w * z.xd ** 2)  # heteroskedasticity-robust
        out[f] = dict(label=label, eta=eta, se=se, n_species_months=len(z), months=int(z.m.nunique()))
        print(f"{label:20s} eta = {eta:.2f} ± {se:.2f} per month per unit win-rate edge "
              f"({len(z)} species-months, {z.m.nunique()} months)")
        z["bin"] = pd.qcut(z.xd, 12, labels=False, duplicates="drop")
        curves[f] = z.groupby("bin").apply(lambda g: pd.Series({"x": np.average(g.xd, weights=g.w),
                                                               "y": np.average(g.yd, weights=g.w)}),
                                           include_groups=False)
    save_result("replicator", out)
    style()
    fig, ax = plt.subplots(figsize=(7.5, 5))
    for (f, label), col in zip(REPL, SERIES):
        if f not in curves:
            continue
        k = curves[f]
        ax.plot(100 * k.x, 100 * k.y, "o", color=col, ms=6, mec="white", mew=1.5,
                label=f"{label}: η = {out[f]['eta']:.1f} ± {out[f]['se']:.1f}")
        xs = np.linspace(k.x.min(), k.x.max(), 2)
        ax.plot(100 * xs, 100 * out[f]["eta"] * xs, color=col, lw=2)
    ax.axhline(0, color=TEXT2, lw=1); ax.axvline(0, color=TEXT2, lw=1)
    ax.set_xlabel("rating-adjusted win-rate edge this month (points, relative to the month's average)")
    ax.set_ylabel("usage growth next month (% change, log)")
    ax.set_title("Usage does not chase last month\u2019s win rate")
    ax.legend(loc="upper left", fontsize=9)
    ax.text(0, -0.14, "Each point: one twelfth of species-months; usage ≥ 1% in both months; month effects removed.",
            transform=ax.transAxes, fontsize=8.5, color=TEXT2)
    savefig(fig, "replicator")


def main():
    c = connect()
    for fam, label in HEAT:
        heatmap(c, fam, label)
    replicator(c)


if __name__ == "__main__":
    main()
