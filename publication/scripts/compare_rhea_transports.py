"""Compare frozen Build B PTR, Rhea-only and hybrid plans on the same model."""

import hashlib
import json
from pathlib import Path

import cobra
import gurobipy

from thg_protocol.gapfill.ptr import EPSILON, run_sink_milp, unblockable

RUN = Path("runs/thg-ws1-b")
CATALOG = Path("configs/rhea-transports.json")
OUT = Path("publication/ws1/gapfill-change/rhea-comparison.json")


def main():
    cobra.Configuration().solver = "gurobi"
    cobra.Configuration().processes = 1
    cobra.Configuration().tolerance = 1e-7
    for key in ("FeasibilityTol", "OptimalityTol", "IntFeasTol"):
        gurobipy.setParam(key, 1e-7)
    gurobipy.setParam("Threads", 2)
    steps = json.loads((RUN / "manifest.json").read_text())["steps"]

    def artifact(stage, role):
        item = next(x for x in steps[stage]["outputs"] if x["role"] == role)
        path = RUN / item["path"]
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
    for mode in ["ptr-only", "rhea-only", "hybrid"]:
        if mode == "ptr-only":
            final = cobra.io.load_json_model(
                str(artifact("export-gapfilled-reference", "model"))
            )
            selected = report["selected"]
            solver = report["solver"]
        else:
            result = run_sink_milp(
                model,
                {
                    **report["parameters"],
                    "transport_mode": mode,
                    "rhea_transport_file": str(CATALOG),
                },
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
        }
        print(
            mode,
            len(selected),
            len(output["modes"][mode]["newly_unblocked"]),
            flush=True,
        )
    OUT.write_text(json.dumps(output, indent=2) + "\n")


if __name__ == "__main__":
    main()
