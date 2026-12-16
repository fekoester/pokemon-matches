#!/usr/bin/env python3
"""Flatten the downloaded Showdown replays into one Parquet table per input file.

    data/hf/holidayougi/[Gen 9] OU_part1.parquet  ->  data/tables/battles/gen9_ou_part1.parquet

One row per battle:
    id, formatid, format, gen, gametype, rated, forced_public, ots, uploadtime, views, rating,
    t_start, t_end, turns, end ('ko' | 'forfeit' | 'timer' | 'tie' | 'unknown'), winner (1, 2, 0 = tie, null),
    p1, p2 (display names), p1_id, p2_id (Showdown user ids: lowercase a-z0-9),
    r1, r2 (ladder rating before the battle, from |player|), r1_after, r2_after (from the rating-change lines),
    team1, team2 (species from team preview; for formats without preview: every species that appeared),
    seen1, seen2 (species that came onto the field = 'brought' in VGC), lead1, lead2,
    faint1, faint2 (own Pokemon fainted), crit1, crit2 (critical hits landed), miss1, miss2 (own moves missed),
    para1, para2 (turns lost to full paralysis)

Species names: the part of the details string before the first comma ('Great Tusk', 'Ogerpon-Cornerstone').
Team preview hides some forms ('Zamazenta-*', 'Urshifu-*'); those are resolved from the switch-in lines.

Usage: .venv/bin/python build.py [--files GLOB ...] [--workers 8] [--force]
       (GLOBs match file names in data/hf/holidayougi; write '[[]' for a literal '[')
"""
import argparse
import fnmatch
import glob
import os
import re
import sys
import time
from multiprocessing import Pool

import pyarrow as pa
import pyarrow.parquet as pq

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, "data", "hf", "holidayougi")
OUT = os.path.join(ROOT, "data", "tables", "battles")

RATING_RE = re.compile(r"^(.*)'s rating: (\d+) &rarr; <strong>(\d+)</strong>")
NON_ID = re.compile(r"[^a-z0-9]")

SCHEMA = pa.schema([
    ("id", pa.string()), ("formatid", pa.string()), ("format", pa.string()), ("gen", pa.int8()),
    ("gametype", pa.string()), ("rated", pa.bool_()), ("forced_public", pa.bool_()), ("ots", pa.bool_()),
    ("uploadtime", pa.int64()), ("views", pa.int64()), ("rating", pa.float32()),
    ("t_start", pa.int64()), ("t_end", pa.int64()), ("turns", pa.int32()), ("end", pa.string()),
    ("winner", pa.int8()),
    ("p1", pa.string()), ("p2", pa.string()), ("p1_id", pa.string()), ("p2_id", pa.string()),
    ("r1", pa.float32()), ("r2", pa.float32()), ("r1_after", pa.float32()), ("r2_after", pa.float32()),
    ("team1", pa.list_(pa.string())), ("team2", pa.list_(pa.string())),
    ("seen1", pa.list_(pa.string())), ("seen2", pa.list_(pa.string())),
    ("lead1", pa.list_(pa.string())), ("lead2", pa.list_(pa.string())),
    ("faint1", pa.int32()), ("faint2", pa.int32()), ("crit1", pa.int32()), ("crit2", pa.int32()),
    ("miss1", pa.int32()), ("miss2", pa.int32()), ("para1", pa.int32()), ("para2", pa.int32()),
])


def to_id(name):
    return NON_ID.sub("", name.lower()) if name else None


def side(s):
    """'p1a: Nick' -> 0, 'p2b: Nick' -> 1, anything else -> None"""
    if len(s) >= 2 and s[0] == "p" and s[1] in "12":
        return int(s[1]) - 1
    return None


def resolve(team, seen):
    """Replace hidden forms 'X-*' from preview by the form that was actually seen."""
    out = []
    for sp in team:
        if sp.endswith("-*"):
            base = sp[:-2]
            sp = next((s for s in seen if s == base or s.startswith(base + "-")), base)
        out.append(sp)
    return out


def parse(log):
    names = [None, None]
    rating = [None, None]
    after = [None, None]
    team = ([], [])
    seen = ([], [])
    lead = ([], [])
    faint = [0, 0]
    crit = [0, 0]
    miss = [0, 0]
    para = [0, 0]
    gen = gametype = None
    rated = forced = ots = False
    t_start = t_end = None
    turns = 0
    winner_name = None
    tie = False
    end = None
    rating_lines = []
    for line in log.split("\n"):
        if not line.startswith("|"):
            continue
        parts = line.split("|")
        if len(parts) < 4:  # truncated lines like '|faint|' would otherwise need a length check everywhere
            parts += [""] * (4 - len(parts))
        tag = parts[1]
        if tag in ("switch", "drag", "replace"):
            s = side(parts[2])
            if s is not None and len(parts) > 3:
                sp = parts[3].split(",", 1)[0]
                if sp not in seen[s]:
                    seen[s].append(sp)
                if turns == 0 and tag == "switch":
                    lead[s].append(sp)
        elif tag == "-crit":
            s = side(parts[2])
            if s is not None:
                crit[1 - s] += 1
        elif tag == "-miss":
            s = side(parts[2])
            if s is not None:
                miss[s] += 1
        elif tag == "cant":
            if len(parts) > 3 and parts[3] == "par":
                s = side(parts[2])
                if s is not None:
                    para[s] += 1
        elif tag == "faint":
            s = side(parts[2])
            if s is not None:
                faint[s] += 1
        elif tag == "turn":
            try:
                turns = int(parts[2])
            except ValueError:
                pass
        elif tag == "t:":
            try:
                t = int(parts[2])
                if t_start is None:
                    t_start = t
                t_end = t
            except ValueError:
                pass
        elif tag == "poke":
            s = side(parts[2])
            if s is not None and len(parts) > 3:
                team[s].append(parts[3].split(",", 1)[0])
        elif tag == "player":
            s = side(parts[2])
            if s is not None and len(parts) > 3 and parts[3] and names[s] is None:
                names[s] = parts[3]
                if len(parts) > 5 and parts[5]:
                    try:
                        rating[s] = float(parts[5])
                    except ValueError:
                        pass
        elif tag == "win":
            winner_name = parts[2] or None
        elif tag == "tie":
            tie = True
        elif tag == "raw":
            body = "|".join(parts[2:])
            m = RATING_RE.match(body)
            if m:
                rating_lines.append((m.group(1), float(m.group(2)), float(m.group(3))))
            elif "required to be public" in body:
                forced = True
        elif tag == "-message" and len(parts) > 2:
            msg = parts[2]
            if msg.endswith(" forfeited."):
                end = end or "forfeit"
            elif "lost due to inactivity" in msg:
                end = end or "timer"
        elif tag == "gen":
            try:
                gen = int(parts[2])
            except ValueError:
                pass
        elif tag == "gametype":
            gametype = parts[2]
        elif tag == "rated":
            rated = True
        elif tag == "showteam":
            ots = True
    ids = [to_id(n) for n in names]
    for n, before, aft in rating_lines:
        i = to_id(n)
        for s in (0, 1):
            if i and i == ids[s]:
                after[s] = aft
                if rating[s] is None:
                    rating[s] = before
    if tie:
        winner, end = 0, "tie"
    elif winner_name is not None:
        w = to_id(winner_name)
        winner = 1 if w == ids[0] else 2 if w == ids[1] else None
        end = end or "ko"
    else:
        winner, end = None, end or "unknown"
    teams = [resolve(team[s], seen[s]) if team[s] else list(seen[s]) for s in (0, 1)]
    return dict(gen=gen, gametype=gametype, rated=rated, forced_public=forced, ots=ots,
                t_start=t_start, t_end=t_end, turns=turns, end=end, winner=winner,
                p1=names[0], p2=names[1], p1_id=ids[0], p2_id=ids[1],
                r1=rating[0], r2=rating[1], r1_after=after[0], r2_after=after[1],
                team1=teams[0], team2=teams[1], seen1=seen[0], seen2=seen[1], lead1=lead[0], lead2=lead[1],
                faint1=faint[0], faint2=faint[1], crit1=crit[0], crit2=crit[1],
                miss1=miss[0], miss2=miss[1], para1=para[0], para2=para[1])


def out_name(path):
    stem = re.sub(r"\[gen (\d)\]", r"gen\1", os.path.basename(path)[:-len(".parquet")].lower())
    return re.sub(r"[^a-z0-9]+", "_", stem).strip("_") + ".parquet"


def build_one(path):
    out = os.path.join(OUT, out_name(path))
    t0 = time.time()
    f = pq.ParquetFile(path)
    tmp = out + ".tmp"
    w = pq.ParquetWriter(tmp, SCHEMA, compression="zstd")
    n = 0
    for g in range(f.metadata.num_row_groups):
        t = f.read_row_group(g, columns=["id", "format", "formatid", "uploadtime", "views", "rating", "log"])
        cols = {k: t.column(k).to_pylist() for k in ("id", "format", "formatid", "uploadtime", "views", "rating")}
        rows = {k: [] for k in SCHEMA.names}
        for i, log in enumerate(t.column("log").to_pylist()):
            try:
                r = parse(log or "")
            except Exception as e:  # one malformed log must not stop the file; keep the battle with empty fields
                print(f"  parse error in {cols['id'][i]}: {e!r}", file=sys.stderr, flush=True)
                r = parse("")
            for k in ("id", "format", "formatid", "uploadtime", "views", "rating"):
                r[k] = cols[k][i]
            for k in SCHEMA.names:
                rows[k].append(r[k])
            n += 1
        w.write_table(pa.table(rows, schema=SCHEMA))
    w.close()
    os.replace(tmp, out)
    return os.path.basename(path), n, time.time() - t0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--files", nargs="*", default=["*"], help="globs on the replay file names")
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--force", action="store_true", help="rebuild even if the output is newer than the input")
    a = p.parse_args()
    os.makedirs(OUT, exist_ok=True)
    todo = []
    for path in sorted(glob.glob(os.path.join(SRC, "*.parquet"))):  # only complete files (hf moves them in when done)
        name = os.path.basename(path)
        if not any(fnmatch.fnmatch(name, g) for g in a.files):
            continue
        out = os.path.join(OUT, out_name(path))
        if not a.force and os.path.exists(out) and os.path.getmtime(out) >= os.path.getmtime(path):
            continue
        todo.append(path)
    todo.sort(key=os.path.getsize, reverse=True)  # big files first for better load balance
    print(f"{len(todo)} files to build with {a.workers} workers", flush=True)
    t0, total = time.time(), 0
    with Pool(a.workers) as pool:
        for name, n, dt in pool.imap_unordered(build_one, todo):
            total += n
            print(f"  {name}: {n} battles in {dt:.0f} s   (total {total}, {time.time() - t0:.0f} s)", flush=True)
    print(f"done: {total} battles in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    sys.exit(main())
