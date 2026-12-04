"""Reject gapfill additions with a demonstrated new cycle witness."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from thg_protocol.analysis.leakage import (
    energy_assay_complete,
    energy_generating_cycles,
)


def apply_energy_cycle_gate(
    model: Any,
    added: Sequence[str],
    *,
    source: Any = None,
    compartments: str | Sequence[str] | None = None,
) -> dict[str, Any]:
    """Screen additions and verify the model after the last rejection.

    ``compartments`` is passed to ``energy_generating_cycles``: ``None`` assays
    the cytosol only, ``"all"`` or a list each named compartment.
    """

    def assay(target: Any) -> dict[str, Any]:
        return energy_generating_cycles(target, compartments=compartments)

    report: dict[str, Any] = {
        "status": "skipped",
        "tested": [],
        "rejected": {},
        "rejection_evidence": [],
        "rounds": 0,
    }
    kept = set(added)
    try:
        if source is None and kept:
            with model:
                model.remove_reactions(sorted(kept))
                baseline = assay(model)
        else:
            baseline = assay(model if source is None else source)
    except ImportError:
        report["reason"] = "memote is not installed"
        return report
    report["baseline"] = baseline
    baseline_flux = {
        tuple(sorted(row["equation"].items())): row["maximum"]
        for row in baseline["assays"]
    }
    outcome = assay(model) if kept else baseline
    while True:
        offenders: dict[str, set[str]] = {}
        for row in outcome["assays"]:
            if not row["witness"]:
                continue
            equation = tuple(sorted(row["equation"].items()))
            before = baseline_flux.get(equation)
            if before is None or row["maximum"] <= before + model.tolerance:
                continue
            participating = kept & row["witness"].keys()
            if participating:
                report["rejection_evidence"].append(
                    {
                        **row,
                        "baseline_maximum": before,
                        "rejected": sorted(participating),
                    }
                )
            for identifier in participating:
                offenders.setdefault(identifier, set()).add(row["energy_metabolite"])
        if not offenders:
            break
        model.remove_reactions(sorted(offenders))
        kept.difference_update(offenders)
        report["rejected"].update(
            {identifier: sorted(items) for identifier, items in offenders.items()}
        )
        report["rounds"] += 1
        outcome = assay(model)
    report.update(tested=outcome["tested"], final=outcome)
    report["review_proposals"] = [
        {
            "action": "review-reaction-direction-placement-or-stoichiometry",
            "target": row["target"],
            "energy_metabolite": row["energy_metabolite"],
            "reactions": row["witness"],
            "maximum": row["maximum"],
        }
        for row in outcome["assays"]
        if row["witness"]
    ]
    if energy_assay_complete(baseline) and energy_assay_complete(outcome):
        report["status"] = "checked"
    else:
        report["reason"] = "energy assay incomplete on source or retained model"
    return report


__all__ = ["apply_energy_cycle_gate"]
