#!/usr/bin/env bash
# Rerun of the v8 endothelial steps after the pathway name fix (afaf498).
#
# The weekend v8 pipeline (v8_pipeline.sh) failed at `endothelial`: the
# pathway loader resolved L-glycine to Acetyl-Glycine / an N-acyl glycine.
# Everything else in ~/v8 stands, including energy-all v8/lung and
# quality-cell lung. This script moves the failed endothelial run aside and
# runs, in order: endothelial, endothelial-archive, energy-all for the
# endothelial model only (~/v8/energy-all-endothelial) and quality-cell for it
# (~/v8/compare-cell-endothelial). Steps log to ~/v8/<step>.log and .rc as in
# v8_pipeline.sh; ~/v8/endothelial-rerun.done marks the end.
#
# Usage, from the repo root on rigs-server:
#   THG_CODE_COMMIT=<sha> nohup bash publication/ws1/v8_endothelial_rerun.sh \
#     > ~/v8/endothelial-rerun.out 2>&1 < /dev/null &
set -u
cd "$(dirname -- "$0")/../.." || exit 1
export GRB_LICENSE_FILE=$HOME/gurobi.lic PYTHONPATH=src
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2
PY=$HOME/thg_standalone_run/env/bin/python
STATE=$HOME/v8
LOG=$STATE/pipeline.log
ENDO_RUN=runs/v8-endothelial
CONFIGS=publication/manuscript/v8-results
rm -f "$STATE/endothelial-rerun.done"

note() { echo "$(date -Iseconds) $*" >> "$LOG"; }
step() {
  local name=$1
  shift
  note "START $name"
  "$@" > "$STATE/$name.log" 2>&1
  local rc=$?
  echo "$rc" > "$STATE/$name.rc"
  note "END $name rc=$rc"
  return "$rc"
}
finish() { note "$1"; echo "$1" > "$STATE/endothelial-rerun.done"; exit "${2:-0}"; }
latest() { ls -d "$1/artifacts/$2"/attempt-* 2>/dev/null | sort | tail -1; }

export THG_CODE_COMMIT=${THG_CODE_COMMIT:-unknown}
note "endothelial rerun started at $THG_CODE_COMMIT"
for name in endothelial energy-all quality-cell; do
  [ -e "$STATE/$name.log" ] && mv "$STATE/$name.log" "$STATE/$name.weekend.log"
  [ -e "$STATE/$name.rc" ] && mv "$STATE/$name.rc" "$STATE/$name.weekend.rc"
done
[ -e "$ENDO_RUN" ] && mv "$ENDO_RUN" "$ENDO_RUN.failed-20261211"

step endothelial "$PY" publication/ws1/run_pinned.py cell-specific "$CONFIGS/endothelial-config.json" ||
  finish "endothelial failed; see $STATE/endothelial.log" 1
step endothelial-archive "$PY" publication/scripts/archive_cell_specific_run.py \
  "$ENDO_RUN" "$STATE/endothelial"

ENDO=$(latest "$ENDO_RUN" export-cell-specific)/cell-specific-model.json
step energy-all "$PY" publication/manuscript/draft-v5-results/energy-all-compartments/assay.py \
  "$STATE/energy-all-endothelial" "endothelial=$ENDO"
step quality-cell "$PY" publication/manuscript/draft-v4-results/quality/compare_versions.py \
  "$STATE/compare-cell-endothelial" "endothelial=$ENDO"

finish "endothelial rerun finished"
