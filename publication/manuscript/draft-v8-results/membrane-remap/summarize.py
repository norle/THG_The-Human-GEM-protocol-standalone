"""Merge ``provenance.json`` and ``evaluations/*.json`` into ``summary.json``
and ``variants.csv`` (one row per model).

Usage, from the repo root:
    python publication/manuscript/draft-v8-results/membrane-remap/summarize.py
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ORDER = ["reference", "a_to_c", "a_to_e", "a_best", "a_parent", "v_to_c", "v_parent"]


def main():
    prov = json.loads((HERE / "provenance.json").read_text())
    evals = {}
    for name in ORDER:
        path = HERE / f"evaluations/{name}.json"
        if path.exists():
            evals[name] = json.loads(path.read_text())
    ref = evals.get("reference")
    ref_blocked = set(json.loads((HERE / "evaluations/reference-blocked.json").read_text())) if ref else set()
    rows = []
    for name, ev in evals.items():
        blocked = set(json.loads((HERE / f"evaluations/{name}-blocked.json").read_text()))
        source = name.split("_", 1)[0] if name != "reference" else ""
        var = prov[source]["variants"][name] if source else {}
        outcome = Counter()
        for origin_counts in var.get("by_origin", {}).values():
            outcome.update(origin_counts)
        copies = var.get("by_origin", {}).get("copy", {})
        moved = ev.get("moved", {})
        # Reactions that were not moved and whose status changed. A reaction
        # that a moved one merged into counts here if it changed status.
        if ref and name != "reference":
            moved_ids = set(json.loads((HERE / f"evaluations/{name}-status.json").read_text()))
            gained = sorted(r for r in ref_blocked - blocked if r not in moved_ids)
            lost = sorted(r for r in blocked - ref_blocked if r not in moved_ids)
            ev["newly_capable_outside_moved"] = len(gained)
            ev["newly_blocked_outside_moved"] = len(lost)
            ev["newly_capable_outside_moved_ids"] = gained
            ev["newly_blocked_outside_moved_ids"] = lost
        rows.append({
            "model": name,
            "reactions": ev["reactions"],
            "metabolites": ev["metabolites"],
            "flux_capable": ev["flux_capable"],
            "blocked": ev["blocked"],
            "delta_flux_capable_vs_reference": ev["flux_capable"] - ref["flux_capable"] if ref else "",
            "moved_reactions": moved.get("rows", ""),
            "copies_merge_existing": copies.get("merge-existing", 0) + copies.get("merge-existing-narrower", 0) if source else "",
            "copies_duplicate": copies.get("duplicate", 0) if source else "",
            "copies_new": copies.get("new", 0) if source else "",
            "all_merge_existing": outcome["merge-existing"] + outcome["merge-existing-narrower"] if source else "",
            "all_duplicate": outcome["duplicate"] if source else "",
            "all_new": outcome["new"] if source else "",
            "all_vanishes": outcome["vanishes"] if source else "",
            "new_reactions_flux_capable": moved.get("new_reactions_flux_capable", ""),
            "moved_functional_after": moved.get("functional_after", ""),
            "copies_functional_after": moved.get("by_origin", {}).get("copy", {}).get("functional_after", ""),
            "newly_capable_outside_moved": ev.get("newly_capable_outside_moved", ""),
            "newly_blocked_outside_moved": ev.get("newly_blocked_outside_moved", ""),
            "biomass": round(ev["biomass"], 4),
            "energy_passed": ev["energy_cycles"]["passed"],
            "energy_tested": ev["energy_cycles"]["tested"],
            "energy_cycles": " ".join(ev["energy_cycles"]["cycles"]),
            "leaks_produced": ev["leaks"]["produced"],
            "leaks_consumed": ev["leaks"]["consumed"],
            "fast_engine_agrees": ev["fast_engine_agrees"],
        })
    # Add the post-remap flux status of each moved reaction (its own, or that
    # of the reaction it merged into) to the per-copy and per-reaction CSVs.
    for source in ("a", "v"):
        statuses = {
            name: json.loads((HERE / f"evaluations/{name}-status.json").read_text())
            for name in evals
            if name.startswith(source + "_")
        }
        for stem, key in ((f"copies-{source}.csv", "copy_id"), (f"reactions-{source}.csv", "reaction")):
            path = HERE / stem
            with path.open() as fh:
                table = list(csv.DictReader(fh))
            for row in table:
                for name, status in statuses.items():
                    value = status.get(row[key])
                    row[f"{name}_flux_capable_after"] = "" if value is None else value
            with path.open("w", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=list(table[0]), lineterminator="\n")
                w.writeheader()
                w.writerows(table)
    with (HERE / "variants.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    summary = {"provenance": prov, "evaluations": {k: {kk: vv for kk, vv in v.items() if kk != "leak_ids"} for k, v in evals.items()},
               "leak_ids": {k: v.get("leak_ids") for k, v in evals.items()},
               "variants_table": rows}
    (HERE / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    for r in rows:
        print(r)


if __name__ == "__main__":
    main()
