"""Compare legacy 2023 compartment copies with the evidence behind the current rules.

Usage: measure_legacy_placement.py BETA1.xml BETA2.xml EVIDENCE.json OUT.json

BETA1/BETA2 are the archived 2023 SBML files (see ws3/legacy-copy-flux.md), EVIDENCE is
the frozen ``beta2-compartment-resolution-evidence.json`` of the corrected reference run.
"""

import collections
import json
import sys
from pathlib import Path

import cobra

ROOT = Path(__file__).resolve().parents[2]
EXTRACELLULAR_REGION = "GO:0005576"  # parent of the modeled extracellular space


def main(beta1, beta2, evidence, out):
    cobra.Configuration().solver = "glpk"
    b1 = cobra.io.read_sbml_model(beta1)
    b2 = cobra.io.read_sbml_model(beta2)
    evidence = json.loads(Path(evidence).read_text())
    genes = evidence["gene_locations"]
    rejected = collections.defaultdict(set)
    for item in evidence["evidence"]:
        if item["status"] == "rejected":
            rejected[item["gene_id"]].add(item["go_id"])
    capable = set(
        json.loads((ROOT / "publication/ws3/legacy-2023-copy-flux.json").read_text())["beta2"][
            "flux_capable_ids"
        ]
    )
    copies = [r for r in b2.reactions if r.id not in b1.reactions]
    by_compartment = collections.defaultdict(lambda: [0, 0])
    support = {"e": collections.Counter(), "c": collections.Counter()}
    for reaction in copies:
        (compartment,) = reaction.compartments
        by_compartment[compartment][0] += 1
        by_compartment[compartment][1] += reaction.id in capable
        if compartment not in support:
            continue
        known = [g.id for g in reaction.genes if g.id in genes]
        if not known:
            label = "gene not in the current reference"
        elif compartment == "e" and any(EXTRACELLULAR_REGION in rejected[g] for g in known):
            label = "secreted evidence, rejected as broader than the modeled space"
        elif compartment == "c" and any("Cytosol" in genes[g]["locations"] for g in known):
            label = "current evidence places the gene in the cytosol"
        elif any(genes[g]["locations"] for g in known):
            label = "current evidence places the gene only elsewhere"
        else:
            label = "no resolved location in the current evidence"
        support[compartment][label] += 1
    result = {
        "legacy_copies_by_compartment": {
            k: {"copies": v[0], "flux_capable": v[1]} for k, v in sorted(by_compartment.items())
        },
        "support_in_current_evidence": {k: dict(v) for k, v in support.items()},
        "rejected_extracellular_region_records": sum(
            item["status"] == "rejected" and item["go_id"] == EXTRACELLULAR_REGION
            for item in evidence["evidence"]
        ),
    }
    Path(out).write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main(*sys.argv[1:5])
