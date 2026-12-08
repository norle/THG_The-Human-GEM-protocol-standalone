#!/usr/bin/env bash
# Unattended v6 pipeline on rigs-server: v5 without UniProt directions.
#
# v6 is the v5 reference config without `direction_curation.evidence_file`, so
# pre-expansion direction curation applies only the oxygenation and
# phosphate-hydrolysis rules. This script builds the reference, checks the v5
# release gates and, only if they pass, runs the downstream results one at a
# time, as `v5_pipeline.sh` does. The v4/v5 transport-arm comparison is left
# out, and the all-compartment energy assay of the reference and both
# downstream models is added. Every step logs to ~/v6/<step>.log, writes its
# exit code to ~/v6/<step>.rc and a line to ~/v6/pipeline.log. A failed
# downstream step is recorded and the next one still runs; a failed build or
# failed gates stop the pipeline. ~/v6/pipeline.done marks the end.
#
# Usage, from the repo root on rigs-server:
#   mkdir -p ~/v6 && nohup bash publication/ws1/v6_pipeline.sh > ~/v6/pipeline.out 2>&1 &
set -u
cd "$(dirname -- "$0")/../.." || exit 1
export GRB_LICENSE_FILE=$HOME/gurobi.lic PYTHONPATH=src
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2
PY=$HOME/thg_standalone_run/env/bin/python
V6=$HOME/v6
LOG=$V6/pipeline.log
RUN=runs/draft-v6-reference
RESULTS=publication/manuscript/draft-v6-results
MEMOTE=/data/rmui0001/thg-memote-20261125.lAPK5D
mkdir -p "$V6"
rm -f "$V6/pipeline.done"

note() { echo "$(date -Iseconds) $*" >> "$LOG"; }
step() {
  local name=$1
  shift
  note "START $name"
  "$@" > "$V6/$name.log" 2>&1
  local rc=$?
  echo "$rc" > "$V6/$name.rc"
  note "END $name rc=$rc"
  return "$rc"
}
finish() { note "$1"; echo "$1" > "$V6/pipeline.done"; exit "${2:-0}"; }
latest() { ls -d "$RUN/artifacts/$1"/attempt-* 2>/dev/null | sort | tail -1; }

note "pipeline started at $(git rev-parse --short HEAD)"
[ -e "$RUN" ] && finish "$RUN exists; move it away first" 1

step reference "$PY" publication/ws1/run_build.py publication/ws1/draft-v6-reference-rigs.json ||
  finish "reference build failed; see $V6/reference.log" 1

step gates "$PY" publication/ws1/v5_gates.py "$RUN" /nonexistent "$V6/gates.json" ||
  finish "gates failed; downstream not run (see $V6/gates.json)" 1

REF_DIR=$(latest export-reference)
REF=$REF_DIR/thg-reference.json
note "reference $REF $(sha256sum "$REF" | cut -c1-12)"

step tasks-gurobi "$PY" publication/scripts/run_tasks.py "$REF" draft-v6 "$V6/tasks" VerifyModel
step tasks-glpk env THG_SOLVER=glpk "$PY" publication/scripts/run_tasks.py "$REF" draft-v6-glpk "$V6/tasks"
step quality "$PY" publication/manuscript/draft-v4-results/quality/compare_versions.py "$V6/compare" "v6=$REF"

if [ ! -e runs/draft-v6-lung-preserved ]; then
  step lung "$PY" publication/ws1/run_pinned.py cell-specific "$RESULTS/lung-config.json" &&
    step lung-archive "$PY" publication/scripts/archive_cell_specific_run.py \
      runs/draft-v6-lung-preserved "$V6/lung-preserved" &&
    step lung-activity "$PY" publication/scripts/summarize_lung_activity.py \
      "$(ls -d runs/draft-v6-lung-preserved/artifacts/export-cell-specific/attempt-* | sort | tail -1)/gimme-activity-matrix.csv" \
      "$REF" --results "$V6/lung-preserved"
fi
if [ ! -e runs/draft-v6-endothelial ]; then
  step endothelial "$PY" publication/ws1/run_pinned.py cell-specific "$RESULTS/endothelial-config.json" &&
    step endothelial-archive "$PY" publication/scripts/archive_cell_specific_run.py \
      runs/draft-v6-endothelial "$V6/endothelial"
fi

LUNG=$(ls -d runs/draft-v6-lung-preserved/artifacts/export-cell-specific/attempt-* | sort | tail -1)/cell-specific-model.json
ENDO=$(ls -d runs/draft-v6-endothelial/artifacts/export-cell-specific/attempt-* | sort | tail -1)/cell-specific-model.json
step energy-all "$PY" publication/manuscript/draft-v5-results/energy-all-compartments/assay.py \
  "$V6/energy-all" "v6=$REF" "lung=$LUNG" "endothelial=$ENDO"

cp "$REF_DIR/thg-reference.xml" "$MEMOTE/draft-v6.xml" &&
  mkdir -p "$MEMOTE/memote-draft-v6" &&
  step memote bash "$MEMOTE/run-model.sh" draft-v6

finish "pipeline finished"
