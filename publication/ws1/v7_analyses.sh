#!/usr/bin/env bash
# Draft v5 analyses on the finished v7 build (no rebuild), on rigs-server.
#
# Steps, each independent (a failure is recorded and the next step runs):
#   ptr-ceiling     PTR-only ceiling on the v7 gapfill source (3 arms)
#   rhea-first      v7 export-beta2 against the add-rhea-transports output
#   transport-arms  blocked reactions by kind, v6 reference against v7
#   biomass-reopen  biomass with each of the 25 curated directions reopened
#   protons         unusual-proton and fractional-coefficient origins
#   lung-trace      removed reactions needed by Full tasks 241-244 (4 processes)
# Every step logs to ~/v7-analyses/<step>.log, writes its exit code to
# ~/v7-analyses/<step>.rc and a line to ~/v7-analyses/pipeline.log.
# ~/v7-analyses/pipeline.done marks the end.
#
# Usage, from the repo root on rigs-server:
#   mkdir -p ~/v7-analyses && nohup bash publication/ws1/v7_analyses.sh \
#     > ~/v7-analyses/pipeline.out 2>&1 < /dev/null &
# Another build: set V7_ANALYSES (state directory), ANALYSES_RUN (reference run)
# and ANALYSES_LUNG_RUN (lung run), as release_pipeline.sh does.
set -u
cd "$(dirname -- "$0")/../.." || exit 1
export GRB_LICENSE_FILE=$HOME/gurobi.lic PYTHONPATH=src
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2
PY=$HOME/thg_standalone_run/env/bin/python
OUT=${V7_ANALYSES:-$HOME/v7-analyses}
LOG=$OUT/pipeline.log
RUN=${ANALYSES_RUN:-runs/draft-v7-reference}
LUNG_RUN=${ANALYSES_LUNG_RUN:-runs/draft-v7-lung-preserved}
V6=runs/draft-v6-reference
V5R=publication/manuscript/draft-v5-results
V7R=publication/manuscript/draft-v7-results
mkdir -p "$OUT"
rm -f "$OUT/pipeline.done"

note() { echo "$(date -Iseconds) $*" >> "$LOG"; }
step() {
  local name=$1
  shift
  note "START $name"
  "$@" > "$OUT/$name.log" 2>&1
  local rc=$?
  echo "$rc" > "$OUT/$name.rc"
  note "END $name rc=$rc"
  return "$rc"
}
latest() { ls -d "$1/artifacts/$2"/attempt-* 2>/dev/null | sort | tail -1; }

REF=$(latest "$RUN" export-reference)/thg-reference.json
LUNG=$(latest "$LUNG_RUN" export-cell-specific)/cell-specific-model.json
note "analyses started at $(git rev-parse --short HEAD 2>/dev/null || echo archive) on $REF $(sha256sum "$REF" | cut -c1-12)"

lung_trace() {
  local pids=() rc=0 id
  for id in 241 242 243 244; do
    "$PY" $V5R/lung-preserved/trace_tasks.py "$REF" "$LUNG" \
      files/metabolic_tasks/metabolicTasks_Full.txt files/metabolic_tasks/human_gem_names.json \
      "$OUT/lung-trace-$id.json" "$id" > "$OUT/lung-trace-$id.log" 2>&1 &
    pids+=($!)
  done
  for id in "${pids[@]}"; do wait "$id" || rc=1; done
  return "$rc"
}

step ptr-ceiling "$PY" $V7R/ptr-ceiling/measure.py "$RUN" "$OUT/ptr-ceiling.json"
step rhea-first "$PY" $V7R/rhea-first/measure.py "$RUN" "$OUT/rhea-first.json"
step transport-arms "$PY" $V5R/transport-arms/measure.py "$V6" "$RUN" "$OUT/transport-arms.json"
step biomass-reopen "$PY" $V7R/directions/biomass_reopen.py "$RUN" "$OUT/biomass-reopen.json"
step protons "$PY" $V5R/protons/measure.py "$REF" runs/human211-patched/Human_211_patched.xml \
  "$OUT/protons.json"
step lung-trace lung_trace

note "analyses finished"
echo "analyses finished" > "$OUT/pipeline.done"
