#!/usr/bin/env bash
set -u
cd -- "$(dirname -- "$0")" || exit 1
model=$1
out="memote-$model"
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4
date -Iseconds > "$out/started.txt"
status=0
.env/bin/python run_memote.py "$model.xml" "$out/result.json" &&
  .env/bin/python score_memote_result.py "$out/result.json" || status=$?
printf '%s\n' "$status" > "$out/exit-code.txt"
date -Iseconds > "$out/finished.txt"
exit "$status"
