"""Does the all-compartment gate alone remove the cell-membrane cycles?

On the uncurated-direction build (v4 reference), the membrane copy of MAR02125
is either removed (what an all-compartment β2 gate would do by rejecting it) or
restricted to hydrolysis (what pre-expansion curation does through the parent),
and the all-compartment assay is rerun. Writes JSON to OUT_JSON.

Usage, from the repo root:
    python copy_ablation.py V4_REFERENCE_JSON OUT_JSON
"""

import json
import sys
from pathlib import Path
from runpy import run_path

sys.path.insert(0, "src")
run_path("publication/ws1/run_build.py")["pin_solver"]()

from thg_protocol.analysis.leakage import energy_generating_cycles  # noqa: E402
from thg_protocol.validation import load_model  # noqa: E402

COPY = "THG_mar02125_a_3c0b92b481e2"


def main():
    model = load_model(sys.argv[1])
    result = {
        "copy": COPY,
        "baseline": sorted(
            energy_generating_cycles(model, compartments="all")["cycles"]
        ),
    }
    for label in ("removed", "irreversible"):
        with model:
            reaction = model.reactions.get_by_id(COPY)
            if label == "removed":
                reaction.knock_out()
            else:
                reaction.bounds = (0, 1000)
            result[label] = sorted(
                energy_generating_cycles(model, compartments="all")["cycles"]
            )
    Path(sys.argv[2]).write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
