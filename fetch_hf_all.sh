#!/usr/bin/env bash
# Download all Hugging Face Pokemon datasets into data/hf/<name>, one after another.
# hf download skips files that are already complete, so this can be re-run to resume.
set -u
cd "$(dirname "$0")"
DL() {  # DL <repo> <local name> [extra hf args...]
  local repo="$1" name="$2"; shift 2
  echo "=== $(date '+%F %T') start $repo -> data/hf/$name"
  hf download "$repo" --repo-type dataset --local-dir "data/hf/$name" --max-workers 4 "$@" \
    && echo "=== $(date '+%F %T') done  $repo ($(du -sh "data/hf/$name" | cut -f1))" \
    || echo "=== $(date '+%F %T') FAILED $repo (re-run this script to resume)"
}

# 1. All public Showdown replays, all formats (core subset is already there; this adds the rest)
DL HolidayOugi/pokemon-showdown-replays holidayougi
# 2. VGC best-of-3 logs with open team sheets (Champions, then Scarlet/Violet)
DL cameronangliss/vgc-battle-logs    vgc-battle-logs
DL cameronangliss/vgc-battle-logs-sv vgc-battle-logs-sv
# 3. PokeChamp battles
DL milkkarten/pokechamp pokechamp
# 4. Metamon: usage stats, teams, raw replays (pseudonymised), parsed RL trajectories
DL jakegrigsby/metamon-usage-stats metamon-usage-stats
DL jakegrigsby/metamon-teams       metamon-teams
DL jakegrigsby/metamon-raw-replays metamon-raw-replays
DL jakegrigsby/metamon-parsed-replays metamon-parsed-replays
# 5. PokeChamp merged set (HolidayOugi + metamon + PokeChamp, dedup, 5-95 turns)
DL milkkarten/pokemon-showdown-replays-merged pokemon-showdown-replays-merged

echo "=== $(date '+%F %T') all done"; du -sh data/hf/*/
