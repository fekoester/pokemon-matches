#!/usr/bin/env python3
"""Is the metagame a ranking or rock-paper-scissors?  Species-vs-species matchups, Hodge split, disc games.

1. Fit the species model of species.py (rating gap + one strength theta per species).
2. Pairwise interaction gamma_ab for the K most used species: one Newton (score) step on top of that model,
       gamma_ab = sum (y - p) / sum p(1 - p)     over battles with a on one side and b on the other,
   counted from a's side, so gamma is antisymmetric. Its Fisher weight is W_ab = sum p(1 - p), noise var ~ 1/W_ab.
3. Matchup matrix A_ab = theta_a - theta_b + gamma_ab (log-odds that a team with a beats a team with b,
   beyond ratings and the rest of the teams, to first order).
4. Weighted Hodge decomposition on the complete graph: A = grad f + C, with f minimising sum W (A - (f_a - f_b))^2.
   Transitive share = sum W (f_a - f_b)^2 / sum W A^2. Under pure noise sum W C^2 ~ (pairs - K + 1),
   which is subtracted to get the cyclic part beyond noise.
5. Disc games (Balduzzi et al. 2019): real Schur form of the shrunk cyclic part C_ab * W/(W + W0).
   The top 2x2 block gives each species a point in the plane with C_ab ~ cross(pos_a, pos_b):
   a beats b when b lies counter-clockwise from a (within 180 degrees), by the area of the triangle.

Writes results/matchups_{format}.json/.csv and figures/matchups_{format}.png, figures/discgame_{format}.png.
Usage: .venv/bin/python analysis/matchups.py [--formats gen9ou,gen9vgc2025regi] [--k 30]
"""
import argparse
import os
import sys

import numpy as np
import pandas as pd
from scipy.linalg import schur
from scipy.special import expit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DIV, NEUTRAL, RES, SERIES, TEXT, TEXT2, connect, save_result, savefig, style  # noqa: E402
from species import LABEL, species_table  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402

W0 = 100.0  # shrinkage: prior sd of a true pairwise interaction ~ 0.1 log-odds


def run(c, fmt, k, months):
    tab, d = species_table(c, fmt, months)
    if tab is None:
        return
    top = tab.nlargest(k, "usage").species.tolist()
    theta = tab.set_index("species").theta
    c.register("pdf", pd.DataFrame({"i": np.arange(d["n"]), "r": d["y"] - d["p"], "w": d["p"] * (1 - d["p"])}))
    c.register("topdf", pd.DataFrame({"sp": top}))
    pr = c.sql("""
        with t1 as (select s.i, a.sp as a, s.team2 from s, unnest(s.team1) as a(sp) where a.sp in (select sp from topdf)),
             pr as (select t1.i, t1.a, b.sp as b from t1, unnest(t1.team2) as b(sp) where b.sp in (select sp from topdf))
        select a, b, sum(pdf.r) as num, sum(pdf.w) as den, count(*) as n
        from pr join pdf using (i) where a <> b group by a, b""").df()
    idx = {s: j for j, s in enumerate(top)}
    NUM, DEN, N = (np.zeros((k, k)) for _ in range(3))
    for r in pr.itertuples():
        a, b = idx[r.a], idx[r.b]
        NUM[a, b] += r.num; NUM[b, a] -= r.num  # p1 has a, p2 has b: residual counts for a against b
        DEN[a, b] += r.den; DEN[b, a] += r.den
        N[a, b] += r.n; N[b, a] += r.n
    W = DEN
    G = np.divide(NUM, W, out=np.zeros_like(NUM), where=W > 0)
    th = theta[top].values
    A = th[:, None] - th[None, :] + G
    np.fill_diagonal(A, 0)

    # weighted Hodge decomposition: Laplacian L f = div A
    L = np.diag(W.sum(1)) - W
    f = np.linalg.lstsq(L, (W * A).sum(1), rcond=None)[0]
    f -= f.mean()
    grad = f[:, None] - f[None, :]
    C = A - grad
    iu = np.triu_indices(k, 1)
    has = W[iu] > 0
    tot = float((W * A ** 2)[iu][has].sum())
    tr = float((W * grad ** 2)[iu][has].sum())
    cy = float((W * C ** 2)[iu][has].sum())
    noise = float(has.sum() - (k - 1))
    res = dict(format=fmt, n_battles=d["n"], k=k, pairs=int(has.sum()), median_pair_battles=float(np.median(N[iu])),
               transitive_share=tr / tot, cyclic_share=cy / tot, cyclic_noise_expected=noise / tot,
               cyclic_beyond_noise_share=max(0.0, cy - noise) / tot)

    # disc games from the shrunk cyclic part
    Cs = C * W / (W + W0)
    T, Z = schur(Cs, output="real")
    blocks = [(abs(T[j, j + 1]), j) for j in range(k - 1) if abs(T[j + 1, j]) > 1e-12 and abs(T[j, j + 1]) > 1e-12]
    blocks = sorted({j: (lam, j) for lam, j in blocks}.values(), reverse=True)
    lam1, j1 = blocks[0]
    sgn = np.sign(T[j1, j1 + 1])
    u, v = Z[:, j1], Z[:, j1 + 1] * sgn
    pos = np.sqrt(lam1) * np.column_stack([u, v])
    res.update(disc1_lambda=lam1, disc1_share_of_cyclic=float(2 * lam1 ** 2 / max((Cs ** 2).sum(), 1e-12)),
               disc_lambdas=[float(l) for l, _ in blocks[:5]])
    save_result(f"matchups_{fmt}", res)
    order = np.argsort(-f)
    pd.DataFrame(100 * (expit(A[np.ix_(order, order)]) - 0.5), index=[top[o] for o in order],
                 columns=[top[o] for o in order]).round(2).to_csv(os.path.join(RES, f"matchups_{fmt}.csv"))
    print(f"{fmt}: K={k}, {d['n']:,} battles, median {res['median_pair_battles']:.0f} battles per pair; "
          f"transitive {100 * res['transitive_share']:.0f}%, cyclic {100 * res['cyclic_share']:.0f}% "
          f"(noise would give {100 * res['cyclic_noise_expected']:.0f}%); top disc lambda={lam1:.3f} "
          f"= {100 * res['disc1_share_of_cyclic']:.0f}% of the shrunk cyclic part")

    # --- figure 1: matchup matrix ordered by transitive strength f
    style()
    M = 100 * (expit(A[np.ix_(order, order)]) - 0.5)
    lim = np.ceil(np.percentile(np.abs(M), 98))
    fig, ax = plt.subplots(figsize=(9.5, 8.5))
    im = ax.imshow(M, cmap=DIV.reversed(), vmin=-lim, vmax=lim)
    names = [top[o] for o in order]
    ax.set_xticks(range(k), names, rotation=90, fontsize=8)
    ax.set_yticks(range(k), names, fontsize=8)
    ax.grid(False)
    ax.set_xlabel("opponent has …")
    ax.set_ylabel("team has …")
    cb = fig.colorbar(im, ax=ax, shrink=0.7)
    cb.set_label("win-rate edge of the row species (percentage points)", color=TEXT2)
    ax.set_title(f"{LABEL.get(fmt, fmt)}: who beats whom ({100 * res['transitive_share']:.0f}% ranking, "
                 f"{100 * res['cyclic_share']:.0f}% cycles)")
    ax.text(0, -0.28, f"{k} most used species, sorted by transitive strength; rating-corrected; {d['n']:,} battles",
            transform=ax.transAxes, fontsize=8.5, color=TEXT2)
    savefig(fig, f"matchups_{fmt}")

    # --- figure 2: top disc game
    from adjustText import adjust_text
    fig, ax = plt.subplots(figsize=(7.5, 7.5))
    rmax = 1.1 * np.abs(pos).max()
    for rr in (rmax / 3, 2 * rmax / 3):
        ax.add_patch(plt.Circle((0, 0), rr, fill=False, color="#e6e6e6", lw=0.8))
    ax.scatter(pos[:, 0], pos[:, 1], s=40, color=SERIES[0], edgecolor="white", lw=1.5, zorder=3)
    texts = [ax.text(x, y, n, fontsize=8.5, color=TEXT) for (x, y), n in zip(pos, top)]
    ax.annotate("", xy=(0.5 * rmax, 0.87 * rmax), xytext=(0.87 * rmax, 0.5 * rmax),
                arrowprops=dict(arrowstyle="->", color=TEXT2, connectionstyle="arc3,rad=0.25"))
    ax.text(0.8 * rmax, 0.8 * rmax, "beats", color=TEXT2, fontsize=9)
    ax.axhline(0, color="#e6e6e6", lw=0.8); ax.axvline(0, color="#e6e6e6", lw=0.8)
    ax.set_xlim(-rmax, rmax); ax.set_ylim(-rmax, rmax); ax.set_aspect("equal")
    ax.grid(False); ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title(f"{LABEL.get(fmt, fmt)}: the strongest rock-paper-scissors cycle")
    ax.text(0, -0.04, "Each species beats those counter-clockwise from it (within 180°); edge = area of the triangle "
            "with the centre.\nRanking removed; shows the cyclic part only. "
            f"This disc carries {100 * res['disc1_share_of_cyclic']:.0f}% of it.",
            transform=ax.transAxes, fontsize=8.5, color=TEXT2, va="top")
    adjust_text(texts, ax=ax, arrowprops=dict(arrowstyle="-", color=NEUTRAL, lw=0.6))
    savefig(fig, f"discgame_{fmt}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--formats", default="gen9ou,gen9vgc2025regi,gen9championsvgc2026regmb")
    ap.add_argument("--k", type=int, default=30)
    ap.add_argument("--months", type=int, default=12)
    a = ap.parse_args()
    c = connect()
    for f in a.formats.split(","):
        run(c, f, a.k, a.months)


if __name__ == "__main__":
    main()
