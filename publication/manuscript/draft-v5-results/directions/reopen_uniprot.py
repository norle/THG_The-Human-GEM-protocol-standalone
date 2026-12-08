"""Do the UniProt-derived directions matter? Reopen them on the v5 reference.

Reopens every reaction whose curated direction came from UniProt (35 parents
plus their β2 copies, which inherit the curated direction), or only the 28
without experimental evidence (no ``ECO:0000269``), and reports the
default-bounds biomass optimum and the all-compartment energy assay. Pinned
Gurobi. Writes JSON to OUT_JSON.

Usage, from the repo root:
    python reopen_uniprot.py beta1-curation.json V5_REFERENCE_JSON OUT_JSON
"""

import json
import sys
from pathlib import Path
from runpy import run_path

sys.path.insert(0, "src")
run_path("publication/ws1/run_build.py")["pin_solver"]()

from thg_protocol.analysis.leakage import energy_generating_cycles  # noqa: E402
from thg_protocol.validation import load_model  # noqa: E402


def main(curation, reference, out):
    report = json.loads(Path(curation).read_text())
    uniprot, experimental = [], []
    for change in report["applied"]:
        if "uniprot" not in change["sources"]:
            continue
        uniprot.append(change["reaction"])
        codes = {
            code
            for proteins in change["evidence"]["uniprot"].values()
            for value in proteins.values()
            for code in value["evidence"]
        }
        if "ECO:0000269" in codes:
            experimental.append(change["reaction"])
    model = load_model(reference)

    def targets(parents):
        found = []
        for reaction in model.reactions:
            parent = (
                reaction.id.split("_")[1].upper()
                if reaction.id.startswith("THG_mar")
                else reaction.id
            )
            if parent in parents:
                found.append(reaction)
        return found

    result = {
        "uniprot": len(uniprot),
        "experimental": sorted(experimental),
        "baseline_biomass": model.slim_optimize(),
    }
    arms = {
        "reopen_all_uniprot": set(uniprot),
        "reopen_non_experimental": set(uniprot) - set(experimental),
    }
    for label, parents in arms.items():
        with model:
            reactions = targets(parents)
            for reaction in reactions:
                reaction.bounds = (-1000, 1000)
            result[label] = {
                "reactions_reopened": len(reactions),
                "biomass": model.slim_optimize(),
                "cycles": sorted(
                    energy_generating_cycles(model, compartments="all")["cycles"]
                ),
            }
    Path(out).write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main(*sys.argv[1:4])
