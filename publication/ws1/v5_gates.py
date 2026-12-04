"""Check the release gates of a finished v5 reference run (v5 plan Task 6 Step 4).

Passes when:
- ``gate-beta2`` and ``gate-gapfill`` are ``passed`` or ``warning``;
- the export re-assay finds no energy cycle in the JSON or the SBML, and
  covers more than the cytosol;
- the Essential tasks in the gapfill validation report pass.

``add-rhea-transports`` counts are compared with the Task 3 measurement on the
v4 gapfill source and reported. A difference does not fail the check, because
v5 also curates directions before β2.

Usage, from the repo root:
    python v5_gates.py RUN_DIR RHEA_FIRST_JSON OUT_JSON
Exit code 0 when every gate passes, 1 otherwise.
"""

import json
import sys
from pathlib import Path


def artifact(run, stage, name):
    attempts = sorted((Path(run) / "artifacts" / stage).glob("attempt-*"))
    if not attempts:
        return None
    path = attempts[-1] / name
    return json.loads(path.read_text()) if path.is_file() else None


def main(run, rhea_first, out):
    checks = {}
    beta2 = artifact(run, "gate-beta2", "beta2-gate.json") or {}
    checks["gate-beta2"] = beta2.get("status") in {"passed", "warning"}
    gapfill = artifact(run, "gate-gapfill", "gapfill-gate.json") or {}
    checks["gate-gapfill"] = gapfill.get("status") in {"passed", "warning"}
    energy = artifact(run, "export-reference", "reference-energy-validation.json")
    if energy:
        cycles = {fmt: energy[fmt].get("cycles") for fmt in ("json", "xml")}
        compartments = sorted(
            {
                key.split("@", 1)[1]
                for key in energy["json"].get("tested", {})
                if "@" in key
            }
        )
        checks["energy-json-xml"] = not any(cycles.values())
        checks["energy-all-compartments"] = len(compartments) > 1
    else:
        cycles, compartments = None, []
        checks["energy-json-xml"] = checks["energy-all-compartments"] = False
    report = artifact(run, "export-gapfilled-reference", "validation-report.json") or {}
    tasks = report.get("tasks", {})
    checks["essential-tasks"] = tasks.get("status") == "passed"
    placement = artifact(run, "add-rhea-transports", "rhea-placement.json") or {}
    measured = {}
    if Path(rhea_first).is_file():
        measured = json.loads(Path(rhea_first).read_text())["rhea"]["placement"][
            "counts"
        ]
    result = {
        "passed": all(checks.values()),
        "checks": checks,
        "gate_beta2_status": beta2.get("status"),
        "gate_gapfill_status": gapfill.get("status"),
        "gapfill_warnings": gapfill.get("warnings"),
        "energy_cycles": cycles,
        "energy_compartments": compartments,
        "essential_tasks": tasks.get("counts"),
        "rhea_placement": placement.get("counts"),
        "rhea_placement_task3": measured,
        "rhea_counts_match_task3": placement.get("counts") == measured,
    }
    Path(out).write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result["checks"]), "passed" if result["passed"] else "FAILED")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:4]))
