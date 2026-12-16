#!/usr/bin/env python3
"""Skill or dice?  How much of a battle's outcome do ratings explain, and how much the visible random events?

Per format, rated decisive battles with both ratings, fitted by maximum likelihood:
    logit P(p1 wins) = alpha + beta*dr/100 + c_crit*(crits landed p1 - p2) + c_miss*(misses p2 - p1)
                       + c_para*(full-paralysis turns p2 - p1)
'Dice' = critical hits, misses and full paralysis as logged. Caveats: misses and paralysis also reflect choices
(inaccurate moves, paralysing the opponent), and the counts grow with game length; crits are closest to pure luck.

Reported per format: McFadden pseudo-R^2 of the rating-only model and of rating + dice, and the shares of the
linear predictor's variance from rating and from dice.
Figures: luck_crits.png (win rate vs net crits), luck_vs_skill.png (pseudo-R^2 by format).
Usage: .venv/bin/python analysis/luck.py
"""
import os
import sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import SERIES, TEXT, TEXT2, connect, save_result, savefig, style  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402

FORMATS = [("gen9ou", "Gen 9 OU"), ("gen9randombattle", "Gen 9 Random Battle"), ("gen9vgc2025regi", "VGC 2025 Reg I"),
           ("gen9championsvgc2026regmb", "Champions VGC M-B"), ("gen9doublesou", "Gen 9 Doubles OU"),
           ("gen9nationaldex", "Gen 9 National Dex"), ("gen1ou", "Gen 1 OU"), ("gen3ou", "Gen 3 OU"),
           ("gen7randombattle", "Gen 7 Random Battle")]
CRIT_LINES = FORMATS[:3]


def logit_fit(X, y, w):
    def f(b):
        z = X @ b
        return np.sum(w * (np.logaddexp(0, z) - y * z)), X.T @ (w * (expit(z) - y))
    r = minimize(f, np.zeros(X.shape[1]), jac=True, method="L-BFGS-B")
    return r.x, r.fun


def main():
    c = connect()
    fl = ",".join(f"'{f}'" for f, _ in FORMATS)
    agg = c.sql(f"""
        select formatid, p1_won, greatest(-800, least(800, dr))::int as dr,
               least(8, greatest(-8, crit1 - crit2)) as dc, least(8, greatest(-8, miss2 - miss1)) as dm,
               least(8, greatest(-8, para2 - para1)) as dp, count(*) as n
        from rated where formatid in ({fl}) group by all""").df()
    out, crit_curves = {}, {}
    for f, label in FORMATS:
        g = agg[agg.formatid == f]
        if g.empty:
            continue
        y, w = g.p1_won.values.astype(float), g.n.values.astype(float)
        one = np.ones(len(g))
        X0 = np.column_stack([one])
        X1 = np.column_stack([one, g.dr / 100])
        X2 = np.column_stack([one, g.dr / 100, g.dc, g.dm, g.dp])
        _, ll0 = logit_fit(X0, y, w)
        b1, ll1 = logit_fit(X1, y, w)
        b2, ll2 = logit_fit(X2, y, w)
        eta_r = b2[1] * g.dr / 100
        eta_d = X2[:, 2:] @ b2[2:]
        def wvar(x):
            m = np.average(x, weights=w)
            return np.average((x - m) ** 2, weights=w)
        vr, vd = wvar(eta_r), wvar(eta_d)
        out[f] = dict(label=label, n=int(w.sum()), r2_rating=1 - ll1 / ll0, r2_rating_dice=1 - ll2 / ll0,
                      coef_crit=b2[2], coef_miss=b2[3], coef_para=b2[4], beta_100=b2[1],
                      var_share_rating=vr / (vr + vd), var_share_dice=vd / (vr + vd))
        print(f"{label:22s} n={int(w.sum()):>9,}  R2 rating {out[f]['r2_rating']:.3f}  +dice {out[f]['r2_rating_dice']:.3f}"
              f"  one net crit = {100 * (expit(b2[2]) - 0.5):+.1f}pp, miss {100 * (expit(b2[3]) - 0.5):+.1f}pp,"
              f" para {100 * (expit(b2[4]) - 0.5):+.1f}pp")
        # win rate by net crits, symmetrised
        both = pd.concat([pd.DataFrame({"dc": g.dc, "won": g.p1_won, "n": g.n}),
                          pd.DataFrame({"dc": -g.dc, "won": 1 - g.p1_won, "n": g.n})])
        s = both.groupby("dc").apply(lambda d: pd.Series({"p": np.average(d.won, weights=d.n), "n": d.n.sum()}),
                                     include_groups=False)
        crit_curves[f] = s[s.n >= 3000]
    save_result("luck", out)

    style()
    fig, ax = plt.subplots(figsize=(7.5, 5))
    for (f, label), col in zip(CRIT_LINES, SERIES):
        s = crit_curves.get(f)
        if s is None:
            continue
        s = s[(s.index >= -3) & (s.index <= 3)]
        ax.plot(s.index, 100 * s.p, color=col, marker="o", ms=5, label=label)
    ax.axhline(50, color=TEXT2, lw=1)
    ax.set_xlabel("critical hits landed minus received in the battle")
    ax.set_ylabel("win rate (%)")
    ax.set_title("One extra critical hit is worth a lot")
    ax.legend(loc="upper left", fontsize=9)
    savefig(fig, "luck_crits")

    t = pd.DataFrame(out).T.sort_values("r2_rating_dice")
    fig, ax = plt.subplots(figsize=(8, 0.5 * len(t) + 1.5))
    yv = np.arange(len(t))
    r1 = t.r2_rating.astype(float).values
    r2 = t.r2_rating_dice.astype(float).values
    ax.barh(yv, r1, height=0.6, color=SERIES[0], label="rating difference")
    ax.barh(yv, r2 - r1, left=r1, height=0.6, color=SERIES[1], label="+ crits, misses, full paralysis",
            edgecolor="white", linewidth=2)
    for y0, a, b in zip(yv, r1, r2):
        ax.text(b + 0.003, y0, f"{a:.3f} → {b:.3f}", va="center", fontsize=8.5, color=TEXT)
    ax.set_yticks(yv, t.label)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("share of outcome information explained (McFadden pseudo-R²)")
    ax.set_title("The dice explain more than the ratings")
    ax.legend(loc="lower right", fontsize=9)
    ax.set_xlim(0, 1.18 * r2.max())
    savefig(fig, "luck_vs_skill")


if __name__ == "__main__":
    main()
