"""Compare two gapfill runs that differ only in ``carrier_compartments``.

For each run: β2 copies blocked before and after gapfill per compartment,
transports added, energy-gate rejections with their carriers, and the energy
assay of the retained model (tested pools, cycles, unassayed carrier pools).

Usage: python compare.py RUN_DIR [RUN_DIR ...] > result.json
"""

from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path

COPY = re.compile(r"^THG_mar\d+_([a-z]+)_[0-9a-f]+$")


def _artifact(run: Path, stage: str, name: str) -> Path:
    attempts = sorted((run / "artifacts" / stage).glob("attempt-*"))
    return attempts[-1] / name


def summarize(run: Path) -> dict[str, object]:
    validation = json.loads(
        _artifact(run, "validate-gapfill", "validation-report.json").read_text()
    )
    report = json.loads(
        _artifact(run, "generate-gapfill-plan", "gapfill-report.json").read_text()
    )
    gate = json.loads(_artifact(run, "gate-gapfill", "gapfill-gate.json").read_text())
    model = json.loads(
        _artifact(run, "apply-gapfill", "gapfilled-candidate.json").read_text()
    )
    copies = {
        reaction["id"]: COPY.match(reaction["id"]).group(1)
        for reaction in model["reactions"]
        if COPY.match(reaction["id"])
    }
    blocked = {
        label: collections.Counter(
            copies[rid]
            for rid in validation[label]["blocked_reactions"]
            if rid in copies
        )
        for label in ("before", "after")
    }
    added = report.get("selected", [])
    energy = validation.get("energy_cycle_check", {})
    rejected = report.get("solver", {}).get("energy_cycle_gate", {}).get("rejected", {})
    return {
        "run": run.name,
        "carrier_compartments": report.get("parameters", {}).get(
            "carrier_compartments", []
        ),
        "copies": dict(collections.Counter(copies.values())),
        "blocked_copies_before": dict(blocked["before"]),
        "blocked_copies_after": dict(blocked["after"]),
        "blocked_copies_total": {
            label: sum(counter.values()) for label, counter in blocked.items()
        },
        "transports_added": len(added),
        "inactive_dropped": len(report.get("inactive_selected", []))
        + len(report.get("inactive_connectors", [])),
        "gate_rejected": rejected,
        "gate_rejected_by_carrier": dict(
            collections.Counter(
                energy_metabolite
                for energies in rejected.values()
                for energy_metabolite in energies
            )
        ),
        "gate_status": gate.get("status"),
        "energy_cycle_gate_status": gate.get("energy_cycle_gate_status"),
        "blocking_findings": gate.get("blocking_findings", []),
        "final_energy": {
            key: energy.get(key)
            for key in (
                "passed",
                "status",
                "tested",
                "cycles",
                "not_found",
                "missing_pools",
                "unassayed_pools",
            )
        },
    }


if __name__ == "__main__":
    print(
        json.dumps(
            [summarize(Path(path)) for path in sys.argv[1:]], indent=1, sort_keys=True
        )
    )
