"""Compare frozen Build B PTR, Rhea-only and hybrid plans on the same model."""

import argparse
import hashlib
import json
from pathlib import Path

import cobra
import gurobipy

from thg_protocol.gapfill.core import _add_candidate, _resolved_parameters
from thg_protocol.gapfill.ptr import (
    EPSILON,
    compute_coverage,
    generate_ptr_candidates,
    network_components,
    run_sink_milp,
    select_connectors,
    unblockable,
)

RUN = Path("runs/thg-ws1-b")
CATALOG = Path("configs/rhea-transports.json")
OUT = Path("publication/ws1/gapfill-change/rhea-comparison.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=RUN)
    parser.add_argument("--output", type=Path, default=OUT)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    cobra.Configuration().solver = "gurobi"
    cobra.Configuration().processes = 1
    cobra.Configuration().tolerance = 1e-7
    for key in ("FeasibilityTol", "OptimalityTol", "IntFeasTol"):
        gurobipy.setParam(key, 1e-7)
    gurobipy.setParam("Threads", 2)
    steps = json.loads((args.run / "manifest.json").read_text())["steps"]

    def artifact(stage, role):
        item = next(x for x in steps[stage]["outputs"] if x["role"] == role)
        path = args.run / item["path"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == item["sha256"]
        return path

    source = artifact("load-gapfill-source", "model")
    model = cobra.io.load_json_model(str(source))
    ids = {r.id for r in model.reactions}
    blocked = ids - unblockable(model, ids, EPSILON)
    report = json.loads(artifact("generate-gapfill-plan", "report").read_text())
    output = {
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "catalog_sha256": hashlib.sha256(CATALOG.read_bytes()).hexdigest(),
        "input_blocked": len(blocked),
        "modes": {},
    }
    components = network_components(model)
    for mode in ["ptr-only", "rhea-only", "hybrid"]:
        if mode == "ptr-only":
            final = cobra.io.load_json_model(str(artifact("apply-gapfill", "model")))
            selected = report["selected"]
            solver = report["solver"]
        else:
            parameters = _resolved_parameters(
                "sink-milp",
                {
                    **report["parameters"],
                    "transport_mode": mode,
                    "rhea_transport_file": str(CATALOG),
                },
            )
            candidates = generate_ptr_candidates(
                model,
                parameters["allowed_connections"],
                parameters["candidate_types"],
                components,
                transport_mode=mode,
                rhea_transport_file=CATALOG,
                excluded_metabolites=parameters["excluded_metabolites"],
            )
            connectors = select_connectors(candidates)
            with model:
                for candidate in connectors:
                    _add_candidate(model, candidate.as_gapfill_candidate(phase=2))
                coverage = compute_coverage(
                    model,
                    candidates,
                    components,
                    workers=args.workers,
                    min_component_size=parameters["min_component_size"],
                )
            result = run_sink_milp(
                model,
                parameters,
                candidates=candidates,
                connectors=connectors,
                coverage=coverage,
            )
            if result.status == "failed":
                raise RuntimeError(result.failure)
            final, selected, solver = result.model, result.selected, result.solver
        supported = [
            rid
            for rid in selected
            if final.reactions.get_by_id(rid).annotation.get("rhea")
        ]
        output["modes"][mode] = {
            "selected": len(selected),
            "rhea_supported": supported,
            "putative": len(selected) - len(supported),
            "newly_unblocked": sorted(unblockable(final, blocked, EPSILON)),
            "connectors": solver["connectors"],
            "energy_gate": solver["energy_cycle_gate"]["status"],
            "selected_ids": selected,
            "energy_assay": solver["energy_cycle_gate"],
        }
        print(
            mode,
            len(selected),
            len(output["modes"][mode]["newly_unblocked"]),
            flush=True,
        )
    args.output.write_text(json.dumps(output, indent=2) + "\n")


if __name__ == "__main__":
    main()
