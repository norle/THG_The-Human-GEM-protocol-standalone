"""Check the release gates of a finished reference run.

From ``v5_gates.py`` without the Rhea-first comparison, plus a closure check.
Passes when:
- ``gate-beta2`` and ``gate-gapfill`` are ``passed`` or ``warning``;
- the export re-assay finds no energy cycle in the JSON or the SBML, and
  covers more than the cytosol;
- the Essential tasks in the gapfill validation report pass;
- no reaction of the final reference reopens a closed or one-way reaction of
  the ``curate-directions`` output (patched Human-GEM closures such as
  MAR20193 and the curated directions), by stoichiometry up to a factor
  (``thg_protocol.analysis.closures.reopened_closures``).

Usage, from the repo root:
    PYTHONPATH=src python release_gates.py RUN_DIR OUT_JSON
Exit code 0 when every gate passes, 1 otherwise.
"""

import json
import sys
from collections import Counter
from pathlib import Path


def latest(run, stage, name):
    attempts = sorted((Path(run) / "artifacts" / stage).glob("attempt-*"))
    if not attempts:
        return None
    path = attempts[-1] / name
    return path if path.is_file() else None


def artifact(run, stage, name):
    path = latest(run, stage, name)
    return json.loads(path.read_text()) if path else None


def closures(run):
    from thg_protocol.analysis.closures import reopened_closures
    from thg_protocol.io.models import load_model

    baseline = latest(run, "curate-directions", "direction-curated-beta1.json")
    final = latest(run, "export-reference", "thg-reference.json")
    if baseline is None or final is None:
        return None, {"baseline": str(baseline), "model": str(final)}
    found = reopened_closures(load_model(baseline), load_model(final))
    return found, {"baseline": str(baseline), "model": str(final)}


def main(run, out):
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
    reopened, inputs = closures(run)
    checks["no-reopened-closures"] = reopened == []
    placement = artifact(run, "add-rhea-transports", "rhea-placement.json") or {}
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
        "closure_inputs": inputs,
        "reopened_closures_count": None if reopened is None else len(reopened),
        "reopened_baseline_reactions": None
        if reopened is None
        else dict(Counter(r["baseline_reaction"] for r in reopened)),
        "reopened_closures": reopened,
    }
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result["checks"]), "passed" if result["passed"] else "FAILED")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:3]))
