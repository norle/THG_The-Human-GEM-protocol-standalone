"""Human Database dry run on the release β2 export.

Usage, from the repository root (Gurobi):
    PYTHONPATH=src python \
        publication/manuscript/draft-v8-results/human-database/dry_run.py \
        RUN_DIR OUT_JSON [--enzymes configs/rhea-enzymes-v1.json] \
        [--transports configs/rhea-transports-v4.json] \
        [--additions configs/rhea-chebi-additions-v1.json]

Takes ``RUN_DIR``'s ``export-beta2`` model, adds the curated ChEBI
cross-references, places the Rhea enzyme catalogue (``place_rhea_reactions``,
energy gate over all compartments), then the Rhea transports on the result,
as the ``add-human-database`` and ``add-rhea-transports`` stages will. Writes
both reports' counts, the enzyme funnel, records per compartment, transport
counts against the release (added 272, present 254, annotated 63), the wall
time of each placement, and the full reports next to ``OUT_JSON``.
"""

import argparse
import json
import time
from pathlib import Path

from thg_protocol.gapfill.rhea import (
    add_chebi_crossrefs,
    place_rhea_reactions,
    place_rhea_transports,
)
from thg_protocol.gapfill.solvers import default_solver, resolve_solver
from thg_protocol.io.models import load_model
from thg_protocol.runtime.hashing import sha256_file

RELEASE_TRANSPORTS = {"added": 272, "present": 254, "annotated": 63}


def _latest(run: Path, stage: str) -> Path:
    return sorted((run / "artifacts" / stage).glob("attempt-*"))[-1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--enzymes", type=Path, default=Path("configs/rhea-enzymes-v1.json")
    )
    parser.add_argument(
        "--transports", type=Path, default=Path("configs/rhea-transports-v4.json")
    )
    parser.add_argument(
        "--additions", type=Path, default=Path("configs/rhea-chebi-additions-v1.json")
    )
    args = parser.parse_args()
    source = _latest(args.run, "export-beta2") / "thg-beta2-candidate.json"
    enzymes = json.loads(args.enzymes.read_text())
    transports = json.loads(args.transports.read_text())
    result = {
        "source": {"path": str(source), "sha256": sha256_file(source)},
        "inputs": {
            str(p): sha256_file(p)
            for p in (args.enzymes, args.transports, args.additions)
        },
        "enzyme_funnel": enzymes["funnel"],
        "records_per_compartment": enzymes["funnel"]["records_per_compartment"],
    }
    with default_solver(resolve_solver(None)):
        model = load_model(source)
        result["reactions_before"] = len(model.reactions)
        add_chebi_crossrefs(model, json.loads(args.additions.read_text()))
        start = time.time()
        enzyme_report = place_rhea_reactions(model, enzymes, energy_compartments="all")
        result["enzyme_seconds"] = round(time.time() - start, 1)
        result["enzyme_counts"] = enzyme_report["counts"]
        result["reactions_after_enzymes"] = len(model.reactions)
        start = time.time()
        transport_report = place_rhea_transports(
            model, transports, energy_compartments="all"
        )
        result["transport_seconds"] = round(time.time() - start, 1)
        result["transport_counts"] = transport_report["counts"]
        result["reactions_after_transports"] = len(model.reactions)
    result["transport_change_vs_release"] = {
        key: transport_report["counts"][key] - value
        for key, value in RELEASE_TRANSPORTS.items()
    }
    result["enzyme_direction_rules"] = dict(
        sorted(
            {
                rule: sum(v == rule for v in enzyme_report["direction_rules"].values())
                for rule in set(enzyme_report["direction_rules"].values())
            }.items()
        )
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    for name, report in (("enzymes", enzyme_report), ("transports", transport_report)):
        path = args.output.with_name(f"{args.output.stem}-{name}-report.json")
        path.write_text(
            json.dumps(report, indent=1, sort_keys=True, default=str) + "\n"
        )
    print(
        json.dumps(
            {k: result[k] for k in ("enzyme_counts", "transport_counts")}, indent=1
        )
    )


if __name__ == "__main__":
    main()
