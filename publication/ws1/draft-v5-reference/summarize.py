"""Summarize a reference replay for the draft v5 versus v4 comparison.

For each run: β2 copies proposed, retained after the expansion energy gate
and flux-capable (before and after gapfill) per target compartment; gapfill
additions, inactive drops and energy-gate rejections; blocked reactions
before and after gapfill; the reference energy assay; Essential tasks; and
the checksums of the exported reference.

Usage: python summarize.py RUN_DIR [RUN_DIR ...] > result.json
"""

from __future__ import annotations

import collections
import json
import sys
from pathlib import Path


def _artifact(run: Path, stage: str, name: str) -> Path:
    attempts = sorted((run / "artifacts" / stage).glob("attempt-*"))
    return attempts[-1] / name


def _json(run: Path, stage: str, name: str) -> dict:
    return json.loads(_artifact(run, stage, name).read_text())


def _count(ids, compartment_of) -> dict[str, int]:
    return dict(sorted(collections.Counter(compartment_of[i] for i in ids).items()))


def _optional(run: Path, stage: str, name: str) -> dict | None:
    attempts = sorted((run / "artifacts" / stage).glob("attempt-*"))
    path = attempts[-1] / name if attempts else None
    return json.loads(path.read_text()) if path and path.is_file() else None


def _v5(run: Path, ref_report: dict) -> dict[str, object]:
    directions = _optional(run, "curate-directions", "direction-curation.json")
    placement = _optional(run, "add-rhea-transports", "rhea-placement.json")
    energy = ref_report.get("energy") or {}
    return {
        "direction_curation": None
        if directions is None
        else {
            "counts": directions["counts"],
            "reoriented": sum(a["reoriented"] for a in directions["applied"]),
            "skipped": directions["skipped"],
            "checks": directions["checks"],
        },
        "rhea_placement": None
        if placement is None
        else {
            "counts": placement["counts"],
            "added": placement["added"],
            "rejected_energy": placement["rejected_energy"],
            "new_genes": placement["new_genes"],
        },
        "energy_by_compartment": {
            c: {
                "tested": len(v["tested"]),
                "not_found": len(v["not_found"]),
                "missing_pools": len(v["missing_pools"]),
                "cycles": v["cycles"],
            }
            for c, v in sorted(energy.get("by_compartment", {}).items())
        },
    }


def summarize(run: Path) -> dict[str, object]:
    plan = [
        json.loads(line)
        for line in _artifact(
            run, "generate-expansion-plan", "beta2-expansion-plan.jsonl"
        )
        .read_text()
        .splitlines()
        if line.strip()
    ]
    creates = {
        p["new_reaction_id"]: p["target_compartment"]
        for p in plan
        if p["action"] == "create"
    }
    egate = _json(run, "apply-expansion", "beta2-energy-gate.json")
    validation = _json(run, "validate-gapfill", "validation-report.json")
    reference = json.loads(
        _artifact(run, "export-reference", "thg-reference.json").read_text()
    )
    in_reference = {r["id"] for r in reference["reactions"]}
    retained = [r for r in creates if r not in egate["rejected"] and r in in_reference]
    blocked = {
        label: set(validation[label]["blocked_reactions"])
        for label in ("before", "after")
    }
    report = _json(run, "generate-gapfill-plan", "gapfill-report.json")
    gate = _json(run, "gate-gapfill", "gapfill-gate.json")
    tasks = validation.get("tasks", {})
    energy = _json(run, "export-reference", "reference-energy-validation.json")
    ref_report = _json(run, "export-reference", "reference-report.json")
    checksums = _json(run, "export-reference", "reference-checksums.json")
    return {
        "run": run.name,
        "copies_proposed": len(creates),
        "copies_proposed_by_compartment": _count(creates, creates),
        "expansion_gate_rejected": len(egate["rejected"]),
        "copies_retained": len(retained),
        "copies_retained_by_compartment": _count(retained, creates),
        "copies_flux_capable_before_gapfill": len(
            [r for r in retained if r not in blocked["before"]]
        ),
        "copies_flux_capable_after_gapfill": len(
            [r for r in retained if r not in blocked["after"]]
        ),
        "copies_flux_capable_after_gapfill_by_compartment": _count(
            [r for r in retained if r not in blocked["after"]], creates
        ),
        "gapfill_candidates": len(report.get("candidate_coverage", {})),
        "gapfill_selected": len(report.get("selected", [])),
        "gapfill_selected_blocked": len(
            set(report.get("selected", [])) & blocked["after"]
        ),
        "gapfill_inactive_dropped": len(report.get("inactive_selected", []))
        + len(report.get("inactive_connectors", [])),
        "gapfill_gate_status": gate.get("status"),
        "gapfill_energy_rejected": gate.get("energy_rejected"),
        "blocked_reactions_before_gapfill": len(blocked["before"]),
        "blocked_reactions_after_gapfill": len(blocked["after"]),
        "reactions_unblocked_by_gapfill": len(blocked["before"] - blocked["after"]),
        "counts_after": ref_report["overall"]["counts_after"],
        **_v5(run, ref_report),
        "energy_section": ref_report.get("energy"),
        "energy_export": {
            fmt: {
                k: energy[fmt].get(k) for k in ("passed", "status", "tested", "cycles")
            }
            for fmt in ("json", "xml")
        },
        "tasks": {k: v for k, v in tasks.items() if not isinstance(v, (list, dict))}
        | {
            "n_tasks": len(tasks.get("results", tasks.get("tasks", []))),
        },
        "reference_sha256": {
            name: sha
            for name, sha in zip(
                ("thg-reference.json", "thg-reference.xml"),
                checksums["export-reference"],
                strict=True,
            )
        },
    }


if __name__ == "__main__":
    print(
        json.dumps(
            [summarize(Path(path)) for path in sys.argv[1:]], indent=1, sort_keys=True
        )
    )
