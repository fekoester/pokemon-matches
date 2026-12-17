"""Shared setup for the analyses: paths, DuckDB connection, plot style, results.

The battle table (data/tables/battles/*.parquet, written by build.py) has one row per battle, seen from p1:
    winner = 1 (p1 won) | 2 (p2 won) | 0 (tie) | null,  r1, r2 = ladder ratings before the battle.

Showdown ladders use Elo (1000 floor) for matchmaking and for the rating shown in the battle log,
so the natural baseline for 'expected win' is E = 1 / (1 + 10^(-(r1 - r2)/400)).
"""
import json
import os

import duckdb
import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
FIG = os.path.join(ROOT, "figures")
RES = os.path.join(ROOT, "results")
BATTLES = os.path.join(DATA, "tables", "battles", "*.parquet")
DB = os.path.join(DATA, "pokemon.duckdb")
ACCOUNTS = os.path.join(DATA, "tables", "accounts.parquet")  # written by analysis/accounts.py

# categorical slots in fixed order (validated reference palette); text stays in the text inks
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
TEXT, TEXT2, GRID, SURFACE = "#191919", "#666666", "#e6e6e6", "#ffffff"
ELO_LN = np.log(10) / 400  # Elo slope in natural-log units per rating point

# sequential (one hue, light -> dark) and diverging (blue <-> red through a gray midpoint) ramps
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
SEQ = LinearSegmentedColormap.from_list("seq_blue", ["#f4f8fd", "#cce3fd", "#9dc8f7", "#6aabf1", "#338ced",
                                                     "#2370cd", "#1757ac", "#0e3d7e"])
DIV = LinearSegmentedColormap.from_list("div_blue_red", ["#0e3d7e", "#338ced", "#9dc8f7", "#efefef",
                                                         "#f5a3a3", "#ec4647", "#9e1b1c"])
NEUTRAL = "#b3b3b3"  # de-emphasised marks


def species_sql(fmt):
    """WHERE clause for a format or a family of formats ('vgc' = all Gen 9 VGC regulations incl. best-of-3)."""
    if fmt == "vgc":
        return "formatid like 'gen9vgc20%'"
    if fmt == "championsvgc":
        return "formatid like 'gen9championsvgc%'"
    return f"formatid = '{fmt}'"


def mem_limit_gb(cap=10, floor=4):
    """Half of the memory that is free right now (the machine is shared with training jobs), between floor and cap."""
    try:
        avail = next(int(l.split()[1]) for l in open("/proc/meminfo") if l.startswith("MemAvailable")) / 2 ** 20
    except (OSError, StopIteration):
        return floor
    return int(max(floor, min(cap, avail / 2)))


def connect(threads=6, drop_bots=None):
    """DuckDB with views 'battles' and 'rated'. Battles with a bot-like account (analysis/accounts.py) are left out
    unless drop_bots=False or the environment variable POKEMON_KEEP_BOTS=1 is set."""
    if drop_bots is None:
        drop_bots = os.environ.get("POKEMON_KEEP_BOTS") != "1"
    c = duckdb.connect()
    c.sql(f"SET threads TO {threads}")
    c.sql("SET TimeZone = 'UTC'")
    c.sql(f"SET memory_limit = '{mem_limit_gb()}GB'")
    if drop_bots and os.path.exists(ACCOUNTS):
        c.sql(f"create table heavy as select pid from read_parquet('{ACCOUNTS}') where heavy")
        c.sql(f"""create view battles as select * from read_parquet('{BATTLES}')
                  where (p1_id is null or p1_id not in (select pid from heavy))
                    and (p2_id is null or p2_id not in (select pid from heavy))""")
    else:
        if drop_bots:
            print("note: data/tables/accounts.parquet missing, run analysis/accounts.py to drop bot battles")
        c.sql(f"create view battles as select * from read_parquet('{BATTLES}')")
    # decisive rated battles with both ratings: the default sample for rating-based analyses
    c.sql("""create view rated as select *, (winner = 1)::int as p1_won, r1 - r2 as dr
             from battles where rated and winner in (1, 2) and r1 is not null and r2 is not null
                               and p1_id is not null and p2_id is not null and p1_id <> p2_id""")
    return c


def save_result(name, obj):
    os.makedirs(RES, exist_ok=True)
    json.dump(obj, open(os.path.join(RES, f"{name}.json"), "w"), indent=1,
              default=lambda o: o.item() if hasattr(o, "item") else str(o))


def style():
    plt.rcParams.update({
        "figure.dpi": 110, "savefig.dpi": 160, "savefig.bbox": "tight", "font.size": 10,
        "axes.edgecolor": GRID, "axes.labelcolor": TEXT2, "axes.titlecolor": TEXT, "axes.titlesize": 12,
        "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.spines.top": False,
        "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
        "xtick.color": TEXT2, "ytick.color": TEXT2, "lines.linewidth": 2, "legend.frameon": False,
        "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
    })


def place_labels(texts, ax, **kw):
    """adjust_text, remembering each label's anchor and the connector lines it draws, so that translate.py can
    put the labels back and place them again once their text (and width) has changed."""
    from adjustText import adjust_text
    before = set(ax.get_children())
    for t in texts:
        t._anchor = t.get_position()
    adjust_text(texts, ax=ax, arrowprops=dict(arrowstyle="-", color=NEUTRAL, lw=0.6), **kw)
    ax._placed_labels = list(texts)
    ax._label_artists = [a for a in ax.get_children() if a not in before and a not in texts]


def savefig(fig, name):
    os.makedirs(FIG, exist_ok=True)
    path = os.path.join(FIG, f"{name}.png")
    fig.savefig(path)
    # keep the figure object too, so analysis/translate.py can redraw it in another language without the data
    import pickle
    cache = os.path.join(DATA, "figcache")
    os.makedirs(cache, exist_ok=True)
    with open(os.path.join(cache, f"{name}.pkl"), "wb") as f:
        pickle.dump(fig, f)
    plt.close(fig)
    print("wrote", path)
