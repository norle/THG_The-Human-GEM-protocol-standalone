#!/usr/bin/env bash
# Unattended v5 pipeline on rigs-server (v5 plan Tasks 6-7).
#
# Waits for the reference build (PID in ~/v5/reference.pid) and the Task 3
# count, checks the release gates and, only if they pass, runs the downstream
# results one at a time. Every step logs to ~/v5/<step>.log, writes its exit
# code to ~/v5/<step>.rc and a line to ~/v5/pipeline.log. A failed downstream
# step is recorded and the next one still runs; failed gates stop the
# pipeline. ~/v5/pipeline.done marks the end.
#
# Usage, from the repo root on rigs-server:
#   nohup bash publication/ws1/v5_pipeline.sh > ~/v5/pipeline.out 2>&1 &
set -u
cd "$(dirname -- "$0")/../.." || exit 1
export GRB_LICENSE_FILE=$HOME/gurobi.lic PYTHONPATH=src
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2
PY=$HOME/thg_standalone_run/env/bin/python
V5=$HOME/v5
LOG=$V5/pipeline.log
RUN=runs/draft-v5-reference
MEMOTE=/data/rmui0001/thg-memote-20261125.lAPK5D
mkdir -p "$V5"
rm -f "$V5/pipeline.done"

note() { echo "$(date -Iseconds) $*" >> "$LOG"; }
step() {
  local name=$1
  shift
  note "START $name"
  "$@" > "$V5/$name.log" 2>&1
  local rc=$?
  echo "$rc" > "$V5/$name.rc"
  note "END $name rc=$rc"
  return "$rc"
}
finish() { note "$1"; echo "$1" > "$V5/pipeline.done"; exit "${2:-0}"; }
latest() { ls -d "$RUN/artifacts/$1"/attempt-* 2>/dev/null | sort | tail -1; }

note "pipeline started at $(git rev-parse --short HEAD)"
while kill -0 "$(cat "$V5/reference.pid")" 2>/dev/null; do sleep 300; done
grep -q "workflow completed" runs/draft-v5-reference.log ||
  finish "reference build did not complete; see runs/draft-v5-reference.log" 1
note "reference build completed"
while pgrep -f "[r]hea-first/measure.py" > /dev/null; do sleep 120; done

step gates "$PY" publication/ws1/v5_gates.py "$RUN" "$V5/rhea-first.json" "$V5/gates.json" ||
  finish "gates failed; downstream not run (see $V5/gates.json)" 1

REF_DIR=$(latest export-reference)
REF=$REF_DIR/thg-reference.json
note "reference $REF $(sha256sum "$REF" | cut -c1-12)"

step tasks-gurobi "$PY" publication/scripts/run_tasks.py "$REF" draft-v5 "$V5/tasks" VerifyModel
step tasks-glpk env THG_SOLVER=glpk "$PY" publication/scripts/run_tasks.py "$REF" draft-v5-glpk "$V5/tasks"
step quality "$PY" publication/manuscript/draft-v4-results/quality/compare_versions.py "$V5/compare" "v5=$REF"
step transport-arms "$PY" publication/manuscript/draft-v5-results/transport-arms/measure.py \
  runs/draft-v4-reference "$RUN" "$V5/transport-arms.json"

if [ ! -e runs/draft-v5-lung-preserved ]; then
  step lung "$PY" publication/ws1/run_pinned.py cell-specific \
    publication/manuscript/draft-v5-results/lung-config.json &&
    step lung-archive "$PY" publication/scripts/archive_cell_specific_run.py \
      runs/draft-v5-lung-preserved "$V5/lung-preserved" &&
    step lung-activity "$PY" publication/scripts/summarize_lung_activity.py \
      "$(ls -d runs/draft-v5-lung-preserved/artifacts/export-cell-specific/attempt-* | sort | tail -1)/gimme-activity-matrix.csv" \
      "$REF" --results "$V5/lung-preserved"
fi
if [ ! -e runs/draft-v5-endothelial ]; then
  step endothelial "$PY" publication/ws1/run_pinned.py cell-specific \
    publication/manuscript/draft-v5-results/endothelial-config.json &&
    step endothelial-archive "$PY" publication/scripts/archive_cell_specific_run.py \
      runs/draft-v5-endothelial "$V5/endothelial"
fi

cp "$REF_DIR/thg-reference.xml" "$MEMOTE/draft-v5.xml" &&
  mkdir -p "$MEMOTE/memote-draft-v5" &&
  step memote bash "$MEMOTE/run-model.sh" draft-v5

finish "pipeline finished"
