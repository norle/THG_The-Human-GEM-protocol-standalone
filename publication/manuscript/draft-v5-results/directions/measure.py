"""Run direction curation on a β1 model outside the workflow.

Same settings as the reference stage: rules, frozen evidence, biomass and the
Essential task gate, and the all-compartment energy assay before and after.

Usage, from the repo root:
    python measure.py BETA1_JSON EVIDENCE_JSON TASK_SUITE OUT_JSON
"""

import json
import sys
import time
from pathlib import Path
from runpy import run_path

sys.path.insert(0, "src")
run_path("publication/ws1/run_build.py")["pin_solver"]()

from thg_protocol.curation.directions import curate_directions  # noqa: E402
from thg_protocol.io.models import load_model  # noqa: E402
from thg_protocol.workflow.directions import _checker, _energy  # noqa: E402

beta1, evidence, suite, out = sys.argv[1:5]
start = time.time()
model = load_model(beta1)
settings = {"task_suite": suite}
before = _energy(model)
report = curate_directions(
    model,
    rules=["oxygenation", "phosphate-hydrolysis"],
    evidence=json.loads(Path(evidence).read_text()),
    check=_checker(model, settings),
)
report["energy_before"], report["energy_after"] = before, _energy(model)
report["seconds"] = round(time.time() - start, 1)
Path(out).write_text(json.dumps(report, indent=1, sort_keys=True, default=str) + "\n")
print(json.dumps(report["counts"]), report["reverted"], report["checks"])
print("cycles before", sorted(before["cycles"]), "after", sorted(report["energy_after"]["cycles"]))
