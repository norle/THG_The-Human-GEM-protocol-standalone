"""Tabulate the least-flux (pFBA) witness of every detected energy cycle.

Reads the per-model assay reports written by ``assay.py`` and the models they
assayed, and writes one row per reaction carrying flux in a cycle's witness:
model, cycle (``<MetaNetX target>@<compartment>``), dissipation maximum,
reaction, flux, reversibility, gene rule, name and equation.

Usage, from the repo root:
    python witnesses.py OUT_CSV label=report.json=model_path [...]
"""

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, "src")

from thg_protocol.validation import load_model  # noqa: E402


def rows(label, report_path, model_path):
    report = json.loads(Path(report_path).read_text())
    model = load_model(model_path)
    for assay in report["assays"]:
        maximum = assay["maximum"]
        if maximum is None or maximum <= report["tolerance"]:
            continue
        cycle = f"{assay['target']}@{assay['compartment']}"
        for identifier, flux in sorted(assay["witness"].items()):
            reaction = model.reactions.get_by_id(identifier)
            yield {
                "model": label,
                "cycle": cycle,
                "dissipation_maximum": maximum,
                "reaction": identifier,
                "flux": round(flux, 9),
                "reversible": reaction.reversibility,
                "gene_rule": reaction.gene_reaction_rule,
                "name": reaction.name,
                "equation": reaction.build_reaction_string(use_metabolite_names=True),
            }


def main():
    out = Path(sys.argv[1])
    table = []
    for item in sys.argv[2:]:
        label, report_path, model_path = item.split("=", 2)
        table.extend(rows(label, report_path, model_path))
    with out.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(table[0]))
        writer.writeheader()
        writer.writerows(table)
    print(len(table), "rows")


if __name__ == "__main__":
    main()
