"""Place a Rhea transport catalogue on a model without building a reference.

Usage, from the repository root (Gurobi recommended):
    PYTHONPATH=src python publication/scripts/rhea_placement_dry_run.py \
        <source model.json> configs/rhea-transports-v3.json <report.json>

Runs ``place_rhea_transports`` with ``energy_compartments="all"`` on the
gapfill source model, as the ``add-rhea-transports`` stage does, writes the
placement report and prints its counts. The model is not saved.
"""

import argparse
import json
from pathlib import Path

from thg_protocol.gapfill.rhea import place_rhea_transports
from thg_protocol.io.models import load_model

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("catalogue", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--solver", default="gurobi")
    args = parser.parse_args()
    model = load_model(args.source)
    model.solver = args.solver
    catalogue = json.loads(args.catalogue.read_text(encoding="utf-8"))
    report = place_rhea_transports(model, catalogue, energy_compartments="all")
    report["source"] = str(args.source)
    report["catalogue"] = str(args.catalogue)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, default=str) + "\n")
    print(json.dumps(report["counts"], indent=2))
