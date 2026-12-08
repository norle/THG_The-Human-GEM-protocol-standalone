"""v6 -> v7 comparison: Rhea placement, flux status of Rhea transports, PTR.

Usage, on rigs-server from the repository root, after both pipelines finish:
    PYTHONPATH=src python publication/manuscript/draft-v7-results/rhea_summary.py \
        runs/draft-v6-reference runs/draft-v7-reference \
        --state v6=$HOME/v6 --state v7=$HOME/v7 > rhea-summary.json

For each run: placement counts (``add-rhea-transports`` report), and on the
final reference (``export-reference``) the default-bounds objective, the
number of blocked reactions, PTR transfers, and for every ``THG_RHEA_*``
reaction whether it can carry flux (FVA at fraction 0, Gurobi, threshold
1e-4) and, if blocked, whether it touches a pool created for Rhea placement.
``ptr_touching_created_pools`` must be 0. Task results are counted per table
from ``<state>/tasks/task_results_draft-<label>.csv`` when present.
"""

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

from cobra.flux_analysis import flux_variability_analysis

from thg_protocol.gapfill.rhea import RHEA_POOL
from thg_protocol.io.models import load_model

THRESHOLD = 1e-4


def _latest(run: Path, stage: str) -> Path:
    attempts = sorted((run / "artifacts" / stage).glob("attempt-*"))
    if not attempts:
        raise SystemExit(f"{run}: no {stage} attempt")
    return attempts[-1]


def _tasks(state: Path | None, label: str) -> dict:
    result = {}
    if state is None:
        return result
    for name in (f"draft-{label}", f"draft-{label}-glpk"):
        path = state / "tasks" / f"task_results_{name}.csv"
        if not path.is_file():
            continue
        with path.open(encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        result[name] = {
            table: dict(Counter(r["status"] for r in rows if r["table"] == table))
            for table in sorted({r["table"] for r in rows})
        }
    return result


def summarize(run: Path, label: str, state: Path | None, processes: int) -> dict:
    placement = json.loads(
        (_latest(run, "add-rhea-transports") / "rhea-placement.json").read_text()
    )
    model = load_model(_latest(run, "export-reference") / "thg-reference.json")
    model.solver = "gurobi"
    created = {m.id for m in model.metabolites if RHEA_POOL in m.annotation} | set(
        placement.get("created_pools", {})
    )
    created &= {m.id for m in model.metabolites}
    objective = model.slim_optimize()
    fva = flux_variability_analysis(model, fraction_of_optimum=0.0, processes=processes)
    carries = (fva["minimum"].abs() > THRESHOLD) | (fva["maximum"].abs() > THRESHOLD)
    rhea = []
    for reaction in sorted(model.reactions, key=lambda r: r.id):
        if not reaction.id.startswith("THG_RHEA_"):
            continue
        touches = sorted(m.id for m in reaction.metabolites if m.id in created)
        rhea.append(
            {
                "reaction": reaction.id,
                "rhea": reaction.annotation.get("rhea"),
                "flux_capable": bool(carries[reaction.id]),
                "created_pools": touches,
                "fva": [
                    float(fva.at[reaction.id, "minimum"]),
                    float(fva.at[reaction.id, "maximum"]),
                ],
            }
        )
    ptr = [r for r in model.reactions if r.id.startswith("GAPFILL_PTR_")]
    return {
        "label": label,
        "reference": str(_latest(run, "export-reference") / "thg-reference.json"),
        "placement_counts": placement.get("counts"),
        "reactions": len(model.reactions),
        "metabolites": len(model.metabolites),
        "genes": len(model.genes),
        "objective_default_bounds": objective,
        "blocked_reactions": int((~carries).sum()),
        "ptr_transfers": len(ptr),
        "ptr_touching_created_pools": sum(
            any(m.id in created for m in r.metabolites) for r in ptr
        ),
        "created_pools_in_reference": len(created),
        "rhea_reactions": len(rhea),
        "rhea_flux_capable": sum(r["flux_capable"] for r in rhea),
        "rhea_blocked": sum(not r["flux_capable"] for r in rhea),
        "rhea_blocked_touching_created_pools": sum(
            not r["flux_capable"] and bool(r["created_pools"]) for r in rhea
        ),
        "tasks": _tasks(state, label),
        "rhea_flux": rhea,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--state", action="append", default=[], metavar="LABEL=DIR")
    parser.add_argument("--processes", type=int, default=8)
    args = parser.parse_args()
    states = dict(item.split("=", 1) for item in args.state)
    out = {}
    for run, label in ((args.baseline, "v6"), (args.candidate, "v7")):
        state = Path(states[label]) if label in states else None
        out[label] = summarize(run, label, state, args.processes)
        print(f"{label} done", file=sys.stderr)
    json.dump(out, sys.stdout, indent=2)
    sys.stdout.write("\n")
