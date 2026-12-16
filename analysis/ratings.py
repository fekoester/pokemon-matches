#!/usr/bin/env python3
"""How well does the ladder rating predict the winner, and how does Showdown's Elo update?

For every format with enough rated battles (both pre-battle ratings known, decisive result):
  * fit  P(p1 wins) = sigmoid(alpha + beta * (r1 - r2))  by maximum likelihood,
    beta / (ln10/400) < 1 means the ratings are over-confident (true skill gaps are smaller than rating gaps);
    alpha != 0 means p1 and p2 are not exchangeable (selection in which replays get saved, or seat effects).
  * estimate the Elo K-factor per rating band from the rating changes:  gain = K * (S - E),
    K = sum(gain*(S-E)) / sum((S-E)^2)  (least squares through the origin), both players pooled.

Writes results/ratings.json, results/formats.csv, figures/rating_calibration.png, figures/elo_k.png.
Usage: .venv/bin/python analysis/ratings.py [--min-n 20000]
"""
import argparse
import os
import sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ELO_LN, RES, SERIES, TEXT2, connect, save_result, savefig, style  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402

PLOT_FORMATS = [("gen9ou", "Gen 9 OU"), ("gen9randombattle", "Gen 9 Random Battle"), ("gen9vgc2025regi", "VGC 2025 Reg I")]


def fit_logistic(dr, won, w):
    """Weighted logistic fit of won ~ alpha + beta*dr on aggregated rows; returns alpha, beta and standard errors."""
    x = dr / 100.0

    def nll(p):
        z = p[0] + p[1] * x
        return -np.sum(w * (won * z - np.logaddexp(0, z)))

    def grad(p):
        r = w * (won - expit(p[0] + p[1] * x))
        return -np.array([r.sum(), (r * x).sum()])

    res = minimize(nll, np.zeros(2), jac=grad, method="BFGS")
    p = expit(res.x[0] + res.x[1] * x)
    W = w * p * (1 - p)
    H = np.array([[W.sum(), (W * x).sum()], [(W * x).sum(), (W * x * x).sum()]])
    se = np.sqrt(np.diag(np.linalg.inv(H)))
    return res.x[0], res.x[1] / 100.0, se[0], se[1] / 100.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-n", type=int, default=20000)
    a = ap.parse_args()
    c = connect()

    fmts = c.sql("""
        select formatid, any_value(format) as format, count(*) as n_all, sum(rated::int) as n_rated,
               min(to_timestamp(t_start))::date as first_day, max(to_timestamp(t_start))::date as last_day,
               avg(("end" = 'forfeit')::int) as forfeit_share, median(turns) as median_turns,
               avg(forced_public::int) as forced_public_share
        from battles group by formatid order by n_all desc""").df()
    os.makedirs(RES, exist_ok=True)
    fmts.to_csv(os.path.join(RES, "formats.csv"), index=False)
    print(f"{len(fmts)} formats, {fmts.n_all.sum():,} battles; top 10:")
    print(fmts.head(10).to_string(index=False))

    # aggregated (formatid, dr, p1_won) counts: small enough to fit everything in numpy
    agg = c.sql("""select formatid, greatest(-800, least(800, dr))::int as dr, p1_won, count(*) as n
                   from rated group by all""").df()
    out = {}
    for f, g in agg.groupby("formatid"):
        n = int(g.n.sum())
        if n < a.min_n:
            continue
        al, be, se_al, se_be = fit_logistic(g.dr.values.astype(float), g.p1_won.values.astype(float), g.n.values.astype(float))
        out[f] = dict(n=n, p1_winrate=float((g.p1_won * g.n).sum() / n), alpha=al, alpha_se=se_al,
                      beta_per_point=be, beta_se=se_be, beta_over_elo=be / ELO_LN,
                      win_at_100=float(expit(100 * be)), elo_win_at_100=float(expit(100 * ELO_LN)),
                      rating_points_for_60pct=float(np.log(0.6 / 0.4) / be))
    print(f"\nrating -> win fits for {len(out)} formats with >= {a.min_n} rated battles")
    tab = pd.DataFrame(out).T.sort_values("n", ascending=False)
    print(tab[["n", "p1_winrate", "alpha", "beta_over_elo", "win_at_100", "rating_points_for_60pct"]].head(25).to_string())

    # Elo K-factor per 50-point rating band, both players pooled, away from the 1000 floor
    k = c.sql("""
        with s as (
            select formatid, r1 as r, r1_after - r1 as gain, p1_won as S, 1 / (1 + pow(10, -(r1 - r2) / 400)) as E
            from rated where r1_after is not null
            union all
            select formatid, r2, r2_after - r2, 1 - p1_won, 1 / (1 + pow(10, -(r2 - r1) / 400))
            from rated where r2_after is not null)
        select formatid, (floor(r / 50) * 50)::int as band, count(*) as n,
               sum(gain * (S - E)) / sum((S - E) * (S - E)) as K, median(abs(gain)) as median_abs_gain
        from s where r >= 1050 group by all having count(*) >= 500 order by 1, 2""").df()
    for f in out:
        kk = k[k.formatid == f]
        out[f]["K_by_band"] = {int(b): round(float(v), 2) for b, v in zip(kk.band, kk.K)}
    save_result("ratings", out)

    # ---- figures: calibration (symmetrised: each battle from both sides) and K by rating
    style()
    fig, ax = plt.subplots(figsize=(7.5, 5))
    xs = np.linspace(-400, 400, 200)
    ax.plot(xs, 100 * expit(ELO_LN * xs), color=TEXT2, lw=1.5, ls="--")
    ax.annotate("Elo expectation", (250, 100 * expit(ELO_LN * 250)), xytext=(8, -14), textcoords="offset points",
                color=TEXT2, fontsize=9)
    for (f, label), col in zip(PLOT_FORMATS, SERIES):
        g = agg[agg.formatid == f]
        if g.empty:
            continue
        both = pd.concat([pd.DataFrame({"dr": g.dr, "won": g.p1_won, "n": g.n}),
                          pd.DataFrame({"dr": -g.dr, "won": 1 - g.p1_won, "n": g.n})])
        both["bin"] = (np.round(both.dr / 25) * 25).astype(int)
        b = both.groupby("bin").apply(lambda d: pd.Series({"p": (d.won * d.n).sum() / d.n.sum(), "n": d.n.sum()}))
        b = b[(b.n >= 300) & (b.index.to_series().abs() <= 400)]
        ax.plot(b.index, 100 * b.p, color=col, marker="o", ms=4)
        be = out.get(f, {}).get("beta_per_point")
        ax.plot([], [], color=col, marker="o", ms=4, label=f"{label}: 100 pts = {100 * expit(100 * be):.0f}%" if be else label)
    ax.legend(loc="upper left", fontsize=9)
    ax.set_xlabel("rating difference (own − opponent), Elo points")
    ax.set_ylabel("win rate (%)")
    ax.set_title("Showdown ratings are less predictive than Elo assumes")
    ax.set_xlim(-420, 420)
    savefig(fig, "rating_calibration")

    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    for (f, label), col in zip(PLOT_FORMATS, SERIES):
        kk = k[k.formatid == f]
        if kk.empty:
            continue
        ax.plot(kk.band + 25, kk.K, color=col, marker="o", ms=4)
        ax.annotate(label, (kk.band.iloc[-1] + 25, kk.K.iloc[-1]), xytext=(6, 0), textcoords="offset points",
                    va="center", fontsize=9, color="#191919")
    ax.set_xlabel("rating before the battle")
    ax.set_ylabel("fitted K (gain = K·(S − E))")
    ax.set_title("Elo K-factor implied by the rating changes")
    ax.set_ylim(bottom=0)
    savefig(fig, "elo_k")


if __name__ == "__main__":
    main()
