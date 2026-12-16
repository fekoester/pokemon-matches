#!/usr/bin/env python3
"""Mirror the monthly Smogon usage statistics (https://www.smogon.com/stats/).

Each file is saved gzipped under
    data/raw/smogon/{YYYY-MM}/{subdir}/{name}.gz
so the download can be stopped and resumed at any time (existing files are skipped).

What is fetched per month (default):
    *.txt          top-level usage tables, one per format and rating cutoff
    chaos/*.json   full per-Pokemon data: abilities, items, spreads, moves, teammates,
                   checks and counters (the moveset/*.txt files are a text rendering of this)
    leads/*.txt    lead usage
    metagame/*.txt team archetypes (offense/balance/stall, weather, ...) and stalliness
Optional: --subdirs moveset,monotype

Usage:
    python3 download_smogon.py survey                  # list months and files -> data/raw/smogon/manifest.json
    python3 download_smogon.py fetch [--months 2026-11,2026-10] [--workers 2]

Stdlib only. Be polite: default 2 parallel requests, at most 4, retries with backoff.
"""
import argparse
import gzip
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE = "https://www.smogon.com/stats/"
UA = "pokemon-match-dataset/0.1 (research; usage-stats mirror)"
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "raw", "smogon")
DEFAULT_SUBDIRS = ["", "chaos", "leads", "metagame"]
MAX_WORKERS = 4
ENTRY = re.compile(r'<a href="([^"]+)">[^<]*</a>\s+\S+ \S+\s+(\d+|-)')

_lock = threading.Lock()
_stats = {"done": 0, "skipped": 0, "bytes": 0, "errors": 0}


def get(url, tries=6):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "identity"})
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise
            wait = min(300, 5 * 2 ** k)
        except Exception:
            wait = min(300, 5 * 2 ** k)
        print(f"  retry {k + 1} in {wait}s: {url}", file=sys.stderr, flush=True)
        time.sleep(wait)
    raise RuntimeError(f"failed after {tries} tries: {url}")


def listing(url):
    """Return [(name, size_or_None)] for an nginx/apache autoindex page; dirs end with '/'."""
    html = get(url).decode("utf-8", "replace")
    return [(n, None if s == "-" else int(s)) for n, s in ENTRY.findall(html) if n != "../"]


def months():
    return sorted(n.rstrip("/") for n, s in listing(BASE) if re.fullmatch(r"\d{4}-\d{2}(-DLC\d+)?/", n))


def survey(args):
    os.makedirs(ROOT, exist_ok=True)
    man = {}
    for m in months():
        files = []
        for sub in args.subdirs:
            try:
                for n, s in listing(BASE + m + "/" + (sub + "/" if sub else "")):
                    if not n.endswith("/"):
                        files.append([sub, n, s])
            except urllib.error.HTTPError:
                pass
        man[m] = files
        print(m, len(files), "files", f"{sum(f[2] or 0 for f in files) / 1e6:.1f} MB", flush=True)
    with open(os.path.join(ROOT, "manifest.json"), "w") as f:
        json.dump(man, f)
    tot = sum(f[2] or 0 for v in man.values() for f in v)
    print(f"total {sum(len(v) for v in man.values())} files, {tot / 1e9:.2f} GB uncompressed")


def fetch_one(m, sub, name):
    out = os.path.join(ROOT, m, sub, name + ".gz")
    if os.path.exists(out):
        with _lock:
            _stats["skipped"] += 1
        return
    data = get(BASE + m + "/" + (sub + "/" if sub else "") + name)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    tmp = out + ".part"
    with gzip.open(tmp, "wb", compresslevel=6) as f:
        f.write(data)
    os.replace(tmp, out)
    with _lock:
        _stats["done"] += 1
        _stats["bytes"] += len(data)


def fetch(args):
    mp = os.path.join(ROOT, "manifest.json")
    if not os.path.exists(mp):
        sys.exit("run `survey` first")
    man = json.load(open(mp))
    ms = args.months or sorted(man, reverse=True)  # newest first
    jobs = [(m, sub, n) for m in ms for sub, n, _ in man.get(m, []) if sub in args.subdirs]
    print(f"{len(jobs)} files in {len(ms)} months", flush=True)
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=min(args.workers, MAX_WORKERS)) as ex:
        futs = [ex.submit(fetch_one, *j) for j in jobs]
        for i, fu in enumerate(as_completed(futs), 1):
            try:
                fu.result()
            except Exception as e:
                with _lock:
                    _stats["errors"] += 1
                print("  error:", e, file=sys.stderr, flush=True)
            if i % 500 == 0 or i == len(jobs):
                el = time.time() - t0
                print(f"{i}/{len(jobs)}  new={_stats['done']} skipped={_stats['skipped']} "
                      f"err={_stats['errors']}  {_stats['bytes'] / 1e9:.2f} GB  {el / 60:.0f} min", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("cmd", choices=["survey", "fetch"])
    p.add_argument("--months", type=lambda s: s.split(","), default=None)
    p.add_argument("--subdirs", type=lambda s: ["" if x == "top" else x for x in s.split(",")],
                   default=DEFAULT_SUBDIRS, help="comma list; 'top' = the month's top-level .txt files")
    p.add_argument("--workers", type=int, default=2)
    args = p.parse_args()
    {"survey": survey, "fetch": fetch}[args.cmd](args)


if __name__ == "__main__":
    main()
