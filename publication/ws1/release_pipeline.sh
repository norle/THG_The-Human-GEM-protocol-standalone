#!/usr/bin/env bash
# Unattended release build on rigs-server: v7 with fixed annotations.
#
# The release config (publication/ws1/release-reference-rigs.json) is the v7
# config with `gapfill.rhea_catalogue` -> configs/rhea-transports-v4.json (v3
# plus gene symbols). Code changes since v7: bare Rhea numbers on placed
# transports, annotated new genes and created metabolites (`SBO:0000247`), names
# for the `a` and `v` compartments, and Option B β2 deduplication (`b1d3b2b`) so
# `no-reopened-closures` passes on the full `curate-directions` baseline (which
# suppresses the ~65 reversible β2 copies that reopened one-way Human-GEM
# reactions in v7; inspect structural and annotation diffs with
# `publication/scripts/compare_builds.py` after copy-back).
#
# Steps as in v7_pipeline.sh: build, release gates (release_gates.py, with the
# closure check), then downstream results one at a time, then the draft-v5
# analyses of v7_analyses.sh against the release run. Every step logs to
# ~/release/<step>.log, writes its exit code to ~/release/<step>.rc and a line
# to ~/release/pipeline.log. A failed downstream step is recorded and the next
# one still runs; a failed build or failed gates stop the pipeline.
# ~/release/pipeline.done marks the end.
#
# Usage, from the repo root on rigs-server:
#   mkdir -p ~/release && nohup bash publication/ws1/release_pipeline.sh \
#     > ~/release/pipeline.out 2>&1 < /dev/null &
set -u
cd "$(dirname -- "$0")/../.." || exit 1
export GRB_LICENSE_FILE=$HOME/gurobi.lic PYTHONPATH=src
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2
PY=$HOME/thg_standalone_run/env/bin/python
STATE=$HOME/release
LOG=$STATE/pipeline.log
RUN=runs/release-reference
LUNG_RUN=runs/release-lung-preserved
ENDO_RUN=runs/release-endothelial
CONFIGS=publication/manuscript/release-results
MEMOTE=/data/rmui0001/thg-memote-20261125.lAPK5D
mkdir -p "$STATE"
rm -f "$STATE/pipeline.done"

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
finish() { note "$1"; echo "$1" > "$STATE/pipeline.done"; exit "${2:-0}"; }
latest() { ls -d "$1/artifacts/$2"/attempt-* 2>/dev/null | sort | tail -1; }

note "pipeline started at $(git rev-parse --short HEAD 2>/dev/null || echo archive)"
[ -e "$RUN" ] && finish "$RUN exists; move it away first" 1

step reference "$PY" publication/ws1/run_build.py publication/ws1/release-reference-rigs.json ||
  finish "reference build failed; see $STATE/reference.log" 1

step gates "$PY" publication/ws1/release_gates.py "$RUN" "$STATE/gates.json" ||
  finish "gates failed; downstream not run (see $STATE/gates.json)" 1

REF_DIR=$(latest "$RUN" export-reference)
REF=$REF_DIR/thg-reference.json
note "reference $REF $(sha256sum "$REF" | cut -c1-12)"

step tasks-gurobi "$PY" publication/scripts/run_tasks.py "$REF" release "$STATE/tasks" VerifyModel
step tasks-glpk env THG_SOLVER=glpk "$PY" publication/scripts/run_tasks.py "$REF" release-glpk "$STATE/tasks"
step quality "$PY" publication/manuscript/draft-v4-results/quality/compare_versions.py "$STATE/compare" "release=$REF"

if [ ! -e "$LUNG_RUN" ]; then
  step lung "$PY" publication/ws1/run_pinned.py cell-specific "$CONFIGS/lung-config.json" &&
    step lung-archive "$PY" publication/scripts/archive_cell_specific_run.py \
      "$LUNG_RUN" "$STATE/lung-preserved" &&
    step lung-activity "$PY" publication/scripts/summarize_lung_activity.py \
      "$(latest "$LUNG_RUN" export-cell-specific)/gimme-activity-matrix.csv" \
      "$REF" --results "$STATE/lung-preserved"
fi
if [ ! -e "$ENDO_RUN" ]; then
  step endothelial "$PY" publication/ws1/run_pinned.py cell-specific "$CONFIGS/endothelial-config.json" &&
    step endothelial-archive "$PY" publication/scripts/archive_cell_specific_run.py \
      "$ENDO_RUN" "$STATE/endothelial"
fi

LUNG=$(latest "$LUNG_RUN" export-cell-specific)/cell-specific-model.json
ENDO=$(latest "$ENDO_RUN" export-cell-specific)/cell-specific-model.json
step energy-all "$PY" publication/manuscript/draft-v5-results/energy-all-compartments/assay.py \
  "$STATE/energy-all" "release=$REF" "lung=$LUNG" "endothelial=$ENDO"
step quality-cell "$PY" publication/manuscript/draft-v4-results/quality/compare_versions.py \
  "$STATE/compare-cell" "lung=$LUNG" "endothelial=$ENDO"

cp "$REF_DIR/thg-reference.xml" "$MEMOTE/release.xml" &&
  mkdir -p "$MEMOTE/memote-release" &&
  step memote bash "$MEMOTE/run-model.sh" release

step analyses env V7_ANALYSES="$STATE/analyses" ANALYSES_RUN="$RUN" \
  ANALYSES_LUNG_RUN="$LUNG_RUN" bash publication/ws1/v7_analyses.sh

finish "pipeline finished"
