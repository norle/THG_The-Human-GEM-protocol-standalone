#!/usr/bin/env bash
# Comparison-model analyses on rigs-server, independent of the v8 build.
#
# Runs from its own checkout (~/thg-comparison, a `git archive` of a commit)
# and reads models only from ~/thg-comparison/inputs/, whose SHA256SUMS file
# is checked first. The HPA inputs (publication/ws2/hpa/source and
# go/go-basic.obo, not tracked in git) are copied in alongside.
#
# Models (label=inputs/<file>):
#   humangem211    runs/human211-patched/Human_211_patched.xml
#   human1_2022    models/Human-GEM_2022-06-21.xml
#   thg2023        models/THG-2023-02-25.xml
#   legacy2025     models/THG-beta-batch_251106_canonical_compartments_with_glycocalyx_cytoskeleton.json
#   legacy2025ptr  models/THG-beta-batch_251106_connected_minptr_canonical_compartments_with_glycocalyx_cytoskeleton.json
#   recon3d        publication/comparison-models/source/Recon3D.json
#   release        runs/release-reference/artifacts/export-reference/attempt-0001/thg-reference.json
#
# Steps: inputs (SHA-256 check; a failure stops the pipeline), connectivity,
# energy (all compartments), hpa (Ensembl-gene models only: Recon3D uses
# Entrez gene IDs and the 2025 legacy builds are left out as in the paper's
# HPA comparison), then pipeline.done. Every step logs to
# ~/comparison/<step>.log and writes ~/comparison/<step>.rc and a line to
# ~/comparison/pipeline.log; a failed analysis step is recorded and the next
# one still runs.
#
# Usage, from ~/thg-comparison on rigs-server:
#   mkdir -p ~/comparison && THG_CODE_COMMIT=<sha> nohup bash \
#     publication/ws1/comparison_pipeline.sh > ~/comparison/pipeline.out 2>&1 < /dev/null &
set -u
cd "$(dirname -- "$0")/../.." || exit 1
export GRB_LICENSE_FILE=$HOME/gurobi.lic PYTHONPATH=src
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2
export THG_CODE_COMMIT=${THG_CODE_COMMIT:-unknown}
PY=$HOME/thg_standalone_run/env/bin/python
STATE=$HOME/comparison
LOG=$STATE/pipeline.log
IN=inputs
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

note "pipeline started at $THG_CODE_COMMIT"

step inputs sh -c "cd $IN && sha256sum -c SHA256SUMS" ||
  finish "input SHA-256 check failed; see $STATE/inputs.log" 1

ALL=(
  "humangem211=$IN/Human_211_patched.xml"
  "human1_2022=$IN/Human-GEM_2022-06-21.xml"
  "thg2023=$IN/THG-2023-02-25.xml"
  "legacy2025=$IN/THG-beta-batch_251106_canonical_compartments_with_glycocalyx_cytoskeleton.json"
  "legacy2025ptr=$IN/THG-beta-batch_251106_connected_minptr_canonical_compartments_with_glycocalyx_cytoskeleton.json"
  "recon3d=$IN/Recon3D.json"
  "release=$IN/thg-reference-release.json"
)
HPA_MODELS=()
for spec in "${ALL[@]}"; do
  case $spec in
    humangem211=* | human1_2022=* | thg2023=* | release=*) HPA_MODELS+=(--model "$spec") ;;
  esac
done

step connectivity "$PY" publication/scripts/measure_connectivity.py "$STATE/connectivity.json" "${ALL[@]}"
step energy "$PY" publication/manuscript/draft-v5-results/energy-all-compartments/assay.py \
  "$STATE/energy" "${ALL[@]}"
step hpa "$PY" publication/scripts/measure_hpa_agreement.py "${HPA_MODELS[@]}" --out "$STATE/hpa"

finish "pipeline finished"
