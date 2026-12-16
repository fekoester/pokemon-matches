#!/usr/bin/env python3
"""Popular vs strong: rating-corrected species strength against usage.

Model, one row per rated decisive battle (both ratings known), L2-regularised maximum likelihood:
    logit P(p1 wins) = alpha + beta * (r1 - r2)/100 + sum_s theta_s * (x1_s - x2_s)
x_k_s = 1 if species s is on side k's team preview. Teams have a fixed size, so theta is defined only up to a
common shift: the zero is the usage-weighted average team slot. Near 50%, theta = 0.04 is about +1 point of
win rate. Standard errors from the Fisher information.

Only formats with team preview: without preview the 'team' is what came onto the field, and the loser
reveals more of their team than the winner, which biases every species towards losing.

Writes results/species_{format}.csv and figures/species_{format}.png.
Usage: .venv/bin/python analysis/species.py [--formats gen9ou,gen9vgc2025regi] [--months 12] [--min-games 3000]
"""
import argparse
import os
import sys

import numpy as np
import pandas as pd
import scipy.sparse as sp
from scipy.optimize import minimize
from scipy.special import expit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import NEUTRAL, RES, SERIES, TEXT, TEXT2, connect, savefig, style  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402

LABEL = {"gen9ou": "Gen 9 OU", "gen9vgc2025regi": "VGC 2025 Reg I", "gen9randombattle": "Gen 9 Random Battle",
         "gen9championsvgc2026regma": "Champions VGC Reg M-A", "gen9championsvgc2026regmb": "Champions VGC Reg M-B",
         "gen9doublesou": "Gen 9 Doubles OU", "gen9nationaldex": "Gen 9 National Dex"}
GRIDC = "#d9d9d9"


def fit(X, y, lam):
    """L2-regularised logistic regression (penalty on species only); returns coefficients, Fisher SEs, fitted p."""
    d = X.shape[1]
    pen = np.full(d, lam)
    pen[:2] = 0.0  # no penalty on intercept and rating slope

    def f(w):
        z = X @ w
        return (np.sum(np.logaddexp(0, z) - y * z) + 0.5 * np.sum(pen * w * w),
                X.T @ (expit(z) - y) + pen * w)

    res = minimize(f, np.zeros(d), jac=True, method="L-BFGS-B", options={"maxiter": 3000})
    p = expit(X @ res.x)
    H = (X.T @ sp.diags(p * (1 - p)) @ X).toarray() + np.diag(pen)
    return res.x, np.sqrt(np.diag(np.linalg.inv(H))), p


def design(c, fmt, months, min_games):
    """Temp table s (one row per battle, column i = row index) and the sparse design matrix."""
    last = c.sql(f"select max(t_start) from rated where formatid = '{fmt}'").fetchone()[0]
    if last is None:
        return None
    t0 = last - months * 30 * 86400
    c.sql(f"""create or replace temp table s as
              select (row_number() over (order by id) - 1)::bigint as i, p1_won, dr,
                     list_distinct(team1) as team1, list_distinct(team2) as team2
              from rated where formatid = '{fmt}' and t_start >= {t0} and len(team1) > 0 and len(team2) > 0""")
    n = c.sql("select count(*) from s").fetchone()[0]
    long = c.sql("""with l as (select i, unnest(team1) as sp, 1 as sgn from s
                               union all select i, unnest(team2), -1 from s)
                    select i, sp, sum(sgn) as sgn from l group by i, sp""").df()
    cnt = long.groupby("sp").size()
    keep = sorted(cnt[cnt >= min_games].index)
    sp_idx = {s: k for k, s in enumerate(keep)}
    l2 = long[long.sp.isin(sp_idx) & (long.sgn != 0)]
    base = c.sql("select i, p1_won, dr from s order by i").df()
    rows = np.concatenate([base.i.values, base.i.values, l2.i.values])
    cols = np.concatenate([np.zeros(n, int), np.ones(n, int), 2 + l2.sp.map(sp_idx).values])
    vals = np.concatenate([np.ones(n), base.dr.values / 100.0, l2.sgn.values.astype(float)])
    X = sp.csr_matrix((vals, (rows, cols)), shape=(n, 2 + len(sp_idx)))
    return dict(n=n, X=X, y=base.p1_won.values.astype(float), names=keep)


def species_table(c, fmt, months=12, min_games=3000, lam=1.0):
    """Fit the model; returns (table, info) with info['w'] (alpha, beta, raw thetas) and info['p'] per battle."""
    d = design(c, fmt, months, min_games)
    if d is None:
        return None, None
    w, se, p = fit(d["X"], d["y"], lam)
    side = c.sql("""
        with t as (select unnest(team1) as sp, p1_won as won, 1 / (1 + pow(10, -dr / 400)) as E from s
                   union all select unnest(team2), 1 - p1_won, 1 / (1 + pow(10, dr / 400)) from s)
        select sp, count(*) as games, avg(won) as raw_wr, 0.5 + avg(won - E) as adj_wr from t group by sp""").df()
    df = pd.DataFrame({"species": d["names"], "theta": w[2:], "se": se[2:]}).merge(side, left_on="species", right_on="sp")
    df = df.drop(columns="sp")
    df["theta"] -= np.average(df.theta, weights=df.games)
    df["usage"] = df.games / (2 * d["n"])
    df["delta_wr_pp"] = 100 * (expit(df.theta) - 0.5)
    d.update(w=w, p=p)
    return df.sort_values("theta", ascending=False), d


def plot(df, fmt, n, months):
    from adjustText import adjust_text
    style()
    d = df[df.usage >= 0.01]
    fig, ax = plt.subplots(figsize=(9, 6.5))
    ax.axhline(0, color=TEXT2, lw=1)
    ax.errorbar(100 * d.usage, d.delta_wr_pp, yerr=100 * 1.96 * d.se / 4, fmt="none", ecolor=GRIDC, elinewidth=1,
                zorder=1)
    sig = d.theta.abs() > 1.96 * d.se
    ax.scatter(100 * d.usage[~sig], d.delta_wr_pp[~sig], s=26, color=NEUTRAL, edgecolor="white", lw=1, zorder=2,
               label="not distinguishable from average (95%)")
    ax.scatter(100 * d.usage[sig], d.delta_wr_pp[sig], s=34, color=SERIES[0], edgecolor="white", lw=1, zorder=3,
               label="different from average (95%)")
    lab = pd.concat([d.nlargest(12, "usage"), d.nlargest(6, "delta_wr_pp"),
                     d.nsmallest(6, "delta_wr_pp")]).drop_duplicates("species")
    texts = [ax.text(100 * r.usage, r.delta_wr_pp, r.species, fontsize=8.5, color=TEXT) for r in lab.itertuples()]
    ax.set_xscale("log")
    ax.set_xticks([1, 2, 5, 10, 20, 50], ["1%", "2%", "5%", "10%", "20%", "50%"])
    ax.set_xlabel("usage: share of teams with this species (log scale)")
    ax.set_ylabel("win-rate effect at equal ratings (percentage points)")
    ax.set_title(f"{LABEL.get(fmt, fmt)}: popular is not the same as strong")
    ax.legend(loc="lower left", fontsize=8.5)
    ax.text(0, -0.1, f"{n:,} rated battles, last {months} months; species on at least 1% of teams; bars: 95% CI",
            transform=ax.transAxes, fontsize=8.5, color=TEXT2, va="top")
    adjust_text(texts, ax=ax, arrowprops=dict(arrowstyle="-", color=NEUTRAL, lw=0.6))
    savefig(fig, f"species_{fmt}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--formats", default="gen9ou,gen9vgc2025regi,gen9championsvgc2026regmb")
    ap.add_argument("--months", type=int, default=12)
    ap.add_argument("--min-games", type=int, default=3000)
    ap.add_argument("--lam", type=float, default=1.0, help="L2 penalty on species coefficients")
    a = ap.parse_args()
    c = connect()
    for f in a.formats.split(","):
        df, d = species_table(c, f, a.months, a.min_games, a.lam)
        if df is None:
            print(f"{f}: no rated battles")
            continue
        os.makedirs(RES, exist_ok=True)
        df.to_csv(os.path.join(RES, f"species_{f}.csv"), index=False)
        print(f"{f}: {d['n']:,} battles, {len(df)} species; alpha={d['w'][0]:+.3f}, beta/100pts={d['w'][1]:.3f}")
        plot(df, f, d["n"], a.months)


if __name__ == "__main__":
    main()
