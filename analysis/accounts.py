#!/usr/bin/env python3
"""Flag bot-like accounts: very many battles on every day they play.

An account is 'heavy' if it has at least MIN_GAMES battles in total and averages at least PER_DAY battles per
active day (days with at least one battle). 50 VGC battles a day is about 8 hours of play, every day, so these
accounts are mostly automated: research agents, ladder bots. Their ratings sit at the 1000 floor, where Elo cannot
show how weak they are, so rating-corrected results get biased towards whatever they play.

All analyses (common.connect) drop battles with a heavy account unless POKEMON_KEEP_BOTS=1 is set.

Writes data/tables/accounts.parquet (per account, not published), results/heavy_accounts_by_format.csv and
figures/bots_by_format.png. No usernames are written to results/.
Usage: .venv/bin/python analysis/accounts.py
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ACCOUNTS, RES, SERIES, TEXT, TEXT2, connect, savefig, style  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402

MIN_GAMES, PER_DAY = 500, 50


def main():
    c = connect(threads=8, drop_bots=False)
    c.sql("""create temp table sides as
             select formatid, p1_id as pid, t_start from battles where p1_id is not null
             union all select formatid, p2_id, t_start from battles where p2_id is not null""")
    c.sql(f"""create temp table acc as
              select pid, count(*) as games, count(distinct to_timestamp(t_start)::date) as active_days,
                     count(*) / greatest(1, count(distinct to_timestamp(t_start)::date)) as per_day
              from sides group by pid""")
    c.sql(f"""copy (select *, games >= {MIN_GAMES} and per_day >= {PER_DAY} as heavy from acc)
              to '{ACCOUNTS}' (format parquet)""")
    tot = c.sql(f"""select count(*) accounts, sum(heavy::int) heavy_accounts, sum(games) sides,
                           sum(case when heavy then games else 0 end) heavy_sides
                    from read_parquet('{ACCOUNTS}')""").fetchone()
    print(f"{tot[1]:,} of {tot[0]:,} accounts are heavy; they play {tot[3]:,.0f} of {tot[2]:,.0f} sides "
          f"({100 * tot[3] / tot[2]:.1f}%)")
    by = c.sql(f"""select formatid, count(*) as sides, avg(a.heavy::int) as heavy_share
                   from sides join read_parquet('{ACCOUNTS}') a using (pid)
                   group by formatid order by sides desc""").df()
    by.to_csv(os.path.join(RES, "heavy_accounts_by_format.csv"), index=False)
    big = by[by.sides >= 200000].sort_values("heavy_share", ascending=False).head(15).iloc[::-1]
    print(big.iloc[::-1].to_string(index=False))

    style()
    fig, ax = plt.subplots(figsize=(8, 6))
    y = np.arange(len(big))
    ax.barh(y, 100 * big.heavy_share, height=0.65, color=SERIES[0])
    for yy, v in zip(y, big.heavy_share):
        ax.text(100 * v + 0.4, yy, f"{100 * v:.0f}%", va="center", fontsize=8.5, color=TEXT)
    ax.set_yticks(y, big.formatid)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("share of battle sides played by bot-like accounts (%)")
    ax.set_title("Bots are concentrated in a few formats")
    ax.text(0, -0.12, f"Bot-like: at least {MIN_GAMES} battles and on average at least {PER_DAY} per active day. "
            "Formats with at least 200k sides.", transform=ax.transAxes, fontsize=8.5, color=TEXT2)
    savefig(fig, "bots_by_format")


if __name__ == "__main__":
    main()
