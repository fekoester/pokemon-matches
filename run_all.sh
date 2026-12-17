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
$PY analysis/translate.py | tail -1
echo "=== all done in $(( $(date +%s) - T0 )) s; figures in figures/, numbers in results/"
