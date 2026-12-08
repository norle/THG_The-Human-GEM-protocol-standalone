#!/usr/bin/env bash
# Unattended v7 pipeline on rigs-server: v6 with the schema 3 Rhea catalogue.
#
# v7 is the v6 reference config with `gapfill.rhea_catalogue` pointing at
# configs/rhea-transports-v3.json and the curated ChEBI cross-references in
# configs/rhea-chebi-additions-v1.json; v6 and v7 differ only in Rhea
# transports (and the pools created for them). Same steps as
# `v6_pipeline.sh`: build, release gates, then downstream results one at a
# time. Every step logs to ~/v7/<step>.log, writes its exit code to
# ~/v7/<step>.rc and a line to ~/v7/pipeline.log. A failed downstream step is
# recorded and the next one still runs; a failed build or failed gates stop
# the pipeline. ~/v7/pipeline.done marks the end.
#
# Usage, from the repo root on rigs-server:
#   mkdir -p ~/v7 && nohup bash publication/ws1/v7_pipeline.sh > ~/v7/pipeline.out 2>&1 &
set -u
cd "$(dirname -- "$0")/../.." || exit 1
export GRB_LICENSE_FILE=$HOME/gurobi.lic PYTHONPATH=src
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2
PY=$HOME/thg_standalone_run/env/bin/python
V7=$HOME/v7
LOG=$V7/pipeline.log
RUN=runs/draft-v7-reference
RESULTS=publication/manuscript/draft-v7-results
MEMOTE=/data/rmui0001/thg-memote-20261125.lAPK5D
mkdir -p "$V7"
rm -f "$V7/pipeline.done"

note() { echo "$(date -Iseconds) $*" >> "$LOG"; }
step() {
  local name=$1
  shift
  note "START $name"
  "$@" > "$V7/$name.log" 2>&1
  local rc=$?
  echo "$rc" > "$V7/$name.rc"
  note "END $name rc=$rc"
  return "$rc"
}
finish() { note "$1"; echo "$1" > "$V7/pipeline.done"; exit "${2:-0}"; }
latest() { ls -d "$RUN/artifacts/$1"/attempt-* 2>/dev/null | sort | tail -1; }

note "pipeline started at $(git rev-parse --short HEAD)"
[ -e "$RUN" ] && finish "$RUN exists; move it away first" 1

step reference "$PY" publication/ws1/run_build.py publication/ws1/draft-v7-reference-rigs.json ||
  finish "reference build failed; see $V7/reference.log" 1

step gates "$PY" publication/ws1/v5_gates.py "$RUN" /nonexistent "$V7/gates.json" ||
  finish "gates failed; downstream not run (see $V7/gates.json)" 1

REF_DIR=$(latest export-reference)
REF=$REF_DIR/thg-reference.json
note "reference $REF $(sha256sum "$REF" | cut -c1-12)"

step tasks-gurobi "$PY" publication/scripts/run_tasks.py "$REF" draft-v7 "$V7/tasks" VerifyModel
step tasks-glpk env THG_SOLVER=glpk "$PY" publication/scripts/run_tasks.py "$REF" draft-v7-glpk "$V7/tasks"
step quality "$PY" publication/manuscript/draft-v4-results/quality/compare_versions.py "$V7/compare" "v7=$REF"

if [ ! -e runs/draft-v7-lung-preserved ]; then
  step lung "$PY" publication/ws1/run_pinned.py cell-specific "$RESULTS/lung-config.json" &&
    step lung-archive "$PY" publication/scripts/archive_cell_specific_run.py \
      runs/draft-v7-lung-preserved "$V7/lung-preserved" &&
    step lung-activity "$PY" publication/scripts/summarize_lung_activity.py \
      "$(ls -d runs/draft-v7-lung-preserved/artifacts/export-cell-specific/attempt-* | sort | tail -1)/gimme-activity-matrix.csv" \
      "$REF" --results "$V7/lung-preserved"
fi
if [ ! -e runs/draft-v7-endothelial ]; then
  step endothelial "$PY" publication/ws1/run_pinned.py cell-specific "$RESULTS/endothelial-config.json" &&
    step endothelial-archive "$PY" publication/scripts/archive_cell_specific_run.py \
      runs/draft-v7-endothelial "$V7/endothelial"
fi

LUNG=$(ls -d runs/draft-v7-lung-preserved/artifacts/export-cell-specific/attempt-* | sort | tail -1)/cell-specific-model.json
ENDO=$(ls -d runs/draft-v7-endothelial/artifacts/export-cell-specific/attempt-* | sort | tail -1)/cell-specific-model.json
step energy-all "$PY" publication/manuscript/draft-v5-results/energy-all-compartments/assay.py \
  "$V7/energy-all" "v7=$REF" "lung=$LUNG" "endothelial=$ENDO"

cp "$REF_DIR/thg-reference.xml" "$MEMOTE/draft-v7.xml" &&
  mkdir -p "$MEMOTE/memote-draft-v7" &&
  step memote bash "$MEMOTE/run-model.sh" draft-v7

finish "pipeline finished"
