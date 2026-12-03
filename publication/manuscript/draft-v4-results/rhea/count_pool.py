"""Count the hybrid transport pool of a reference run's gapfill input.

Rebuilds the candidate pool exactly as compare_rhea_transports.py does for the
hybrid mode and counts Rhea placements (candidates with a catalogue equation)
and putative candidates (all others, including those an existing transport
already covers: the count the v2 README reports as 11,383 for Build B).

Usage, from the repo root: python count_pool.py RUN_DIR OUT_JSON
"""

import hashlib
import json
import sys
from pathlib import Path

import cobra

from thg_protocol.gapfill.core import _resolved_parameters
from thg_protocol.gapfill.ptr import generate_ptr_candidates, network_components

CATALOG = Path("configs/rhea-transports.json")


def main(run, out):
    run = Path(run)
    steps = json.loads((run / "manifest.json").read_text())["steps"]

    def artifact(stage, role):
        item = next(x for x in steps[stage]["outputs"] if x["role"] == role)
        path = run / item["path"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == item["sha256"]
        return path

    model = cobra.io.load_json_model(str(artifact("load-gapfill-source", "model")))
    report = json.loads(artifact("generate-gapfill-plan", "report").read_text())
    parameters = _resolved_parameters(
        "sink-milp",
        {
            **report["parameters"],
            "transport_mode": "hybrid",
            "rhea_transport_file": str(CATALOG),
        },
    )
    candidates = generate_ptr_candidates(
        model,
        parameters["allowed_connections"],
        parameters["candidate_types"],
        network_components(model),
        transport_mode="hybrid",
        rhea_transport_file=CATALOG,
        excluded_metabolites=parameters["excluded_metabolites"],
    )
    rhea = [c for c in candidates if c.equation is not None]
    putative = [c for c in candidates if c.equation is None]
    result = {
        "catalog_sha256": hashlib.sha256(CATALOG.read_bytes()).hexdigest(),
        "allowed_connections": parameters["allowed_connections"],
        "rhea_placements": len(rhea),
        "rhea_placement_ids": sorted(c.reaction_id for c in rhea),
        "putative_candidates": len(putative),
        "putative_already_present": sum(c.present for c in putative),
    }
    Path(out).write_text(json.dumps(result, indent=2) + "\n")
    print({k: v for k, v in result.items() if k != "allowed_connections"})


if __name__ == "__main__":
    main(*sys.argv[1:3])
