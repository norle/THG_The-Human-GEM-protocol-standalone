"""Write ``publication/manuscript/table1-v5.csv`` (Table 1 of draft v5) from v7 results.

Rows THG-2023, patched Human-GEM 2.1.1 and the uncurated THG build are carried
over from ``table1-v4.csv`` (the uncurated build is the v4 code's reference;
the table's footnote says so). The v7 reference, lung and endothelial rows are
read from:

- the full validation reports (``compare_versions.py``): ``runs/v7-rigs/compare``
  for the reference, ``runs/v7-analyses/compare-cell`` for lung and endothelial
- the energy assay over all 11 compartments: ``runs/v7-rigs/energy-all``
- tasks: ``runs/v7-rigs/tasks`` (VerifyModel Gurobi; Essential and Full GLPK),
  and the cell-specific validation reports for the lung and endothelial Full
  tasks
- MEMOTE: ``draft-v7-results/memote/comparison.json``

Usage, from the repo root: python table1.py
"""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RES = ROOT / "publication/manuscript/draft-v7-results"
OUT = ROOT / "publication/manuscript/table1-v5.csv"


def load(path):
    return json.loads(Path(path).read_text())


def checks(report):
    return {c.get("name") or c["id"]: c["details"] for c in report["checks"]}


def suite(counts):
    return f"{counts['passed']}/{sum(counts.values())}"


def row(label, report_path, summary, energy, tasks, memote):
    details = checks(load(report_path))
    leaks = details["metabolite-leaks"]
    return {
        "model": label,
        "reactions": summary["reactions"],
        "metabolites": summary["metabolites"],
        "genes": summary["genes"],
        "compartments": len(summary["compartments"]),
        "biomass_optimum": f"{summary['objective_value_default_bounds']:.2f}",
        "mass_imbalanced": len(details["mass-balance"]["unbalanced"]),
        "charge_imbalanced": len(details["charge-balance"]["unbalanced"]),
        "unconserved_metabolites": len(
            details["stoichiometric-consistency"]["unconserved"]
        ),
        "closed_boundary_leaks": len(set(leaks["produced"] + leaks["consumed"])),
        "blocked_reactions": len(details["flux-consistency"]["blocked"]),
        "energy_cycles_all_comp": f"{len(energy['cycles'])}/{energy['assays']}",
        "memote_score": memote,
        **tasks,
    }


def main():
    with (ROOT / "publication/manuscript/table1-v4.csv").open() as handle:
        v4 = {r["model"]: r for r in csv.DictReader(handle)}
    energy = {
        item["label"]: item
        for item in load(ROOT / "runs/v7-rigs/energy-all/summary.json")
    }
    gurobi = load(ROOT / "runs/v7-rigs/tasks/task_results_draft-v7.json")["reports"]
    glpk = load(ROOT / "runs/v7-rigs/tasks/task_results_draft-v7-glpk.json")["reports"]
    memote = load(RES / "memote/comparison.json")
    cell = load(ROOT / "runs/v7-analyses/compare-cell/summary.json")
    reference = load(ROOT / "runs/v7-rigs/compare/summary.json")["v7"]
    none = {"verify_model": "—", "essential_tasks": "—"}
    rows = [
        v4["THG-2023 (historical)"],
        v4["Patched Human-GEM 2.1.1"],
        {**v4["Uncurated THG (cytosol-gated)"], "model": "Uncurated THG (v4 code)"},
        row(
            "THG reference (v7)",
            ROOT / "runs/v7-rigs/compare/v7.json",
            reference,
            energy["v7"],
            {
                "verify_model": suite(gurobi["VerifyModel"]["counts"]),
                "essential_tasks": suite(glpk["Essential"]["counts"]),
                "full_tasks": suite(glpk["Full"]["counts"]),
            },
            f"{memote['v7']['total_score']:.4f}",
        ),
    ]
    for label, key, run in (
        ("Lung-informed (GIMME)", "lung", "lung-preserved"),
        ("Endothelial + lung (GIMME)", "endothelial", "endothelial"),
    ):
        tasks = load(ROOT / f"runs/v7-rigs/{run}/validation-report.json")["tasks"]
        rows.append(
            row(
                label,
                ROOT / f"runs/v7-analyses/compare-cell/{key}.json",
                cell[key],
                energy[key],
                {**none, "full_tasks": suite(tasks["counts"])},
                "—",
            )
        )
    with OUT.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(OUT.read_text())


if __name__ == "__main__":
    main()
