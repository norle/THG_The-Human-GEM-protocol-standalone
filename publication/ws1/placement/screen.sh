#!/usr/bin/env bash
# Build and evaluate the four layouts in parallel (at most about 32 cores).
# Usage, from the repo root on the server:
#   nohup bash publication/ws1/placement/screen.sh > runs/screen/screen.out 2>&1 < /dev/null &
# Logs, exit codes and results go to runs/screen/; screen.done marks the end.
set -u
cd "$(dirname -- "$0")/../../.." || exit 1
export GRB_LICENSE_FILE=$HOME/gurobi.lic PYTHONPATH=src
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2
PY=$HOME/thg_standalone_run/env/bin/python
HERE=publication/ws1/placement
OUT=runs/screen
mkdir -p "$OUT"
rm -f "$OUT/screen.done"
note() { echo "$(date -Iseconds) $*" >> "$OUT/screen.log"; }
evaluate() {
  "$PY" "$HERE/evaluate_screen.py" "$1" "runs/$1" "$OUT/$1.links-$2.json" \
    --links "$2" --processes 4 > "$OUT/$1.links-$2.log" 2>&1
  note "evaluated $1 links=$2 rc=$?"
}
layout() {
  note "building $1"
  "$PY" "$HERE/run_screen.py" "$HERE/$1/config.json" > "$OUT/$1.build.log" 2>&1
  local rc=$?
  note "built $1 rc=$rc"
  [ "$rc" = 0 ] || return
  evaluate "$1" no &
  evaluate "$1" yes &
  wait
}
for name in run0-baseline run1-vesicle-droplet run2-cell-membrane run3-all-candidates; do
  layout "$name" &
done
wait
note "all finished"
touch "$OUT/screen.done"
