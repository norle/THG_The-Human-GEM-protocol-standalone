"""Run 8 models x 2 conditions, 16 jobs in parallel (2 Gurobi threads each)."""

import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HOME = Path.home()
WORK = HOME / "analyses-20261216/blocked"
PY = str(HOME / "thg_standalone_run/env/bin/python")
SCRIPT = (
    "publication/manuscript/draft-v8-results/blocked-comparison/blocked_comparison.py"
)
MODELS = [
    "THG-2023",
    "Human1 2022-06-21",
    "Patched Human-GEM 2.1.1",
    "Recon3D (BiGG)",
    "Earlier THG build, uncurated directions",
    "THG reference (updated)",
    "Lung (THG)",
    "Lung + endothelial module (THG)",
]
ENV = {**os.environ, "GRB_LICENSE_FILE": str(HOME / "gurobi.lic"), "PYTHONPATH": "src"}
(WORK / "logs").mkdir(exist_ok=True)


def job(args):
    model, condition = args
    log = WORK / "logs" / f"{model.replace(' ', '_').replace('/', '')}.{condition}.log"
    with log.open("w") as fh:
        rc = subprocess.call(
            [PY, SCRIPT, "run", model, condition, "out"],
            cwd=WORK,
            env=ENV,
            stdout=fh,
            stderr=subprocess.STDOUT,
        )
    print(model, condition, "rc", rc, flush=True)
    return rc


with ThreadPoolExecutor(16) as pool:
    rcs = list(pool.map(job, [(m, c) for c in ("default", "open") for m in MODELS]))
(WORK / "all.done").write_text(f"{rcs}\n")
