#!/usr/bin/env bash
# Unattended v8 build on rigs-server: the release build plus the Human Database.
#
# The v8 config (publication/ws1/v8-reference-rigs.json) is the release config
# with `gapfill.rhea_enzyme_catalogue` -> configs/rhea-enzymes-v1.json, so the
# `add-human-database` stage places the experimentally supported human Rhea
# enzyme reactions between `gate-beta2` and `add-rhea-transports`.
#
# Steps as in release_pipeline.sh: build, release gates (a failed build or
# failed gates stop the pipeline), tasks (Gurobi, GLPK), quality, lung (with
# archive and activity), endothelial (with archive), energy across all
# compartments, cell-model quality, MEMOTE and the draft analyses of
# v7_analyses.sh; then hd-flux (flux classes of the Human Database
# reactions), connectivity (v8 against the release), hpa (HPA agreement) and
# compare-release (compare_builds.py against the release reference; expected
# to exit 1, because reactions were added, and kept as information). Every
# step logs to ~/v8/<step>.log, writes ~/v8/<step>.rc and a line to
# ~/v8/pipeline.log; a failed downstream step is recorded and the next one
# still runs. ~/v8/pipeline.done marks the end.
#
# Usage, from the repo root on rigs-server:
#   mkdir -p ~/v8 && THG_CODE_COMMIT=<sha> nohup bash publication/ws1/v8_pipeline.sh \
#     > ~/v8/pipeline.out 2>&1 < /dev/null &
set -u
cd "$(dirname -- "$0")/../.." || exit 1
export GRB_LICENSE_FILE=$HOME/gurobi.lic PYTHONPATH=src
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2
PY=$HOME/thg_standalone_run/env/bin/python
STATE=$HOME/v8
LOG=$STATE/pipeline.log
RUN=runs/v8-reference
LUNG_RUN=runs/v8-lung-preserved
ENDO_RUN=runs/v8-endothelial
CONFIGS=publication/manuscript/v8-results
RELEASE_REF=runs/release-reference/artifacts/export-reference/attempt-0001/thg-reference.json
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

export THG_CODE_COMMIT=${THG_CODE_COMMIT:-unknown}
note "pipeline started at $THG_CODE_COMMIT"
[ -e "$RUN" ] && finish "$RUN exists; move it away first" 1

step reference "$PY" publication/ws1/run_build.py publication/ws1/v8-reference-rigs.json ||
  finish "reference build failed; see $STATE/reference.log" 1

step gates "$PY" publication/ws1/release_gates.py "$RUN" "$STATE/gates.json" ||
  finish "gates failed; downstream not run (see $STATE/gates.json)" 1

REF_DIR=$(latest "$RUN" export-reference)
REF=$REF_DIR/thg-reference.json
note "reference $REF $(sha256sum "$REF" | cut -c1-12)"

step tasks-gurobi "$PY" publication/scripts/run_tasks.py "$REF" v8 "$STATE/tasks" VerifyModel
step tasks-glpk env THG_SOLVER=glpk "$PY" publication/scripts/run_tasks.py "$REF" v8-glpk "$STATE/tasks"
step quality "$PY" publication/manuscript/draft-v4-results/quality/compare_versions.py "$STATE/compare" "v8=$REF"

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
  "$STATE/energy-all" "v8=$REF" "lung=$LUNG" "endothelial=$ENDO"
step quality-cell "$PY" publication/manuscript/draft-v4-results/quality/compare_versions.py \
  "$STATE/compare-cell" "lung=$LUNG" "endothelial=$ENDO"

cp "$REF_DIR/thg-reference.xml" "$MEMOTE/v8.xml" &&
  mkdir -p "$MEMOTE/memote-v8" &&
  step memote bash "$MEMOTE/run-model.sh" v8

step analyses env V7_ANALYSES="$STATE/analyses" ANALYSES_RUN="$RUN" \
  ANALYSES_LUNG_RUN="$LUNG_RUN" bash publication/ws1/v7_analyses.sh

step hd-flux "$PY" publication/manuscript/draft-v8-results/human_database_flux.py \
  "$RUN" "$STATE/hd-flux.json"
step connectivity "$PY" publication/scripts/measure_connectivity.py "$STATE/connectivity.json" \
  "v8=$REF" "release=$RELEASE_REF"
step hpa "$PY" publication/scripts/measure_hpa_agreement.py --model "v8=$REF" \
  --model "release=$RELEASE_REF" --out "$STATE/hpa"
# Informational: exits 1 because the Human Database adds reactions.
step compare-release "$PY" publication/scripts/compare_builds.py "$RELEASE_REF" "$REF" \
  "$STATE/compare-release.json"

finish "pipeline finished"
