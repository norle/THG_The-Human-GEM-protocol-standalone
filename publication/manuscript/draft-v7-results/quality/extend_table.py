"""Quality table rows for v5, v6 and v7 from their full validation reports.

The reports come from ``compare_versions.py`` (draft-v4 results), run by step
``quality`` of each rigs pipeline with the same profile and settings. The
columns for Human-GEM, THG-2023, the legacy build, Build B and v2-v4 are
carried over from ``draft-v5-results/quality/README.md``; v5 is recomputed
here to check that this script reproduces the published column.

Usage, from the repo root:
    python extend_table.py OUT.json label=REPORT.json:MODEL.json [...]
"""

import json
import sys
from pathlib import Path


def row(report_path: Path, model_path: Path) -> dict:
    report = json.loads(report_path.read_text())
    checks = {c.get("name") or c["id"]: c for c in report["checks"]}

    def det(check, key):
        return checks[check]["details"][key]

    model = json.loads(model_path.read_text())
    ids = [r["id"] for r in model["reactions"]]
    blocked = set(det("flux-consistency", "blocked"))
    rhea = [i for i in ids if i.startswith("THG_RHEA_")]
    copies = [i for i in ids if i.startswith("THG_") and i not in set(rhea)]
    ptr = [i for i in ids if i.startswith("GAPFILL_")]
    cycles = det("energy-generating-cycles", "cycles")
    leaks = det("metabolite-leaks", "produced") + det("metabolite-leaks", "consumed")

    def flux(group):
        return {
            "total": len(group),
            "flux_capable": sum(i not in blocked for i in group),
        }

    return {
        "reactions": len(ids),
        "metabolites": len(model["metabolites"]),
        "genes": len(model["genes"]),
        "mass_imbalanced": len(det("mass-balance", "unbalanced")),
        "charge_imbalanced": len(det("charge-balance", "unbalanced")),
        "unconserved_metabolites": len(
            det("stoichiometric-consistency", "unconserved")
        ),
        "energy_cycles_cytosol": len(cycles),
        "leaking_metabolites": len(set(leaks)),
        "fractional_coefficients": len(det("fractional-coefficients", "reactions")),
        "unusual_protons": len(det("unusual-protons", "reactions")),
        "dead_end_metabolites": len(det("dead-end-topology", "metabolites")),
        "blocked_reactions": len(blocked),
        "thg_copies": flux(copies),
        "gapfill_transfers": flux(ptr),
        "rhea_transports": flux(rhea),
    }


def main() -> int:
    out = Path(sys.argv[1])
    table = {}
    for arg in sys.argv[2:]:
        label, paths = arg.split("=", 1)
        report, model = paths.split(":", 1)
        table[label] = row(Path(report), Path(model))
    out.write_text(json.dumps(table, indent=2) + "\n")
    print(json.dumps(table, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
