#!/bin/bash
# Rebuild the battle tables from the downloaded replays and redo every analysis and figure.
# Usage: ./run_all.sh   (needs .venv: python3 -m venv .venv && .venv/bin/pip install -r requirements.txt)
set -euo pipefail
cd "$(dirname "$0")"
PY=.venv/bin/python
T0=$(date +%s)
$PY build.py --workers 8
for step in accounts ratings species matchups luck metagame; do
  echo "=== $step"
  $PY analysis/$step.py 2>&1 | grep -v -i -e warning -e "include_groups" || { echo "FAILED: $step"; exit 1; }
done
echo "=== Japanese figures"
mkdir -p data/ref/pokeapi
for f in pokemon_species_names pokemon_form_names pokemon_forms pokemon pokemon_species; do
  [ -f data/ref/pokeapi/$f.csv ] || curl -sSfL -o data/ref/pokeapi/$f.csv \
    https://raw.githubusercontent.com/PokeAPI/pokeapi/master/data/v2/csv/$f.csv
done
$PY analysis/translate.py | tail -1
echo "=== all done in $(( $(date +%s) - T0 )) s; figures in figures/, numbers in results/"
