"""PTR-only (v4) against Rhea-first (v5) final references (v5 plan Task 7 Step 3).

For each run: transports added (Rhea placements and selected PTRs), energy-gate
rejections, and blocked reactions by kind with the validation's own call
(``consistency.blocked_reactions``, zero cutoff 1e-4, pinned Gurobi), one
process per model. Native reactions unblocked in v5 are listed.

Usage, from the repo root:
    python measure.py V4_RUN V5_RUN OUT_JSON
"""

import hashlib
import json
import re
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from runpy import run_path


def kind(reaction_id):
    if reaction_id.startswith("THG_RHEA_"):
        return "rhea"
    if reaction_id.startswith("GAPFILL_"):
        return "ptr"
    match = re.match(r"THG_mar\d+_([a-z]+)_", reaction_id)
    return f"copy:{match.group(1)}" if match else "native"


def latest(run, stage, name):
    attempts = sorted((Path(run) / "artifacts" / stage).glob("attempt-*"))
    path = attempts[-1] / name if attempts else None
    return path if path and path.is_file() else None


def arm(run):
    sys.path.insert(0, "src")
    run_path("publication/ws1/run_build.py")["pin_solver"]()
    from thg_protocol.analysis import consistency
    from thg_protocol.io.models import load_model

    path = latest(run, "export-reference", "thg-reference.json")
    model = load_model(path)
    start = time.time()
    blocked = set(consistency.blocked_reactions(model))
    ids = [r.id for r in model.reactions]
    total = Counter(kind(i) for i in ids)
    stuck = Counter(kind(i) for i in ids if i in blocked)
    report = json.loads(
        latest(run, "export-gapfilled-reference", "gapfill-report.json").read_text()
    )
    gate = json.loads(
        latest(run, "export-gapfilled-reference", "gapfill-gate.json").read_text()
    )
    placement = latest(run, "add-rhea-transports", "rhea-placement.json")
    placement = json.loads(placement.read_text()) if placement else None
    copies = [k for k in total if k.startswith("copy:")]
    return {
        "model_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "reactions": len(ids),
        "blocked": len(blocked),
        "by_kind": {
            k: {"total": total[k], "flux_capable": total[k] - stuck[k]}
            for k in sorted(total)
        },
        "copies_flux_capable": sum(total[k] - stuck[k] for k in copies),
        "ptrs_selected": len(report.get("selected", [])),
        "gapfill_energy_rejected": gate.get("energy_rejected", []),
        "rhea": None
        if placement is None
        else {
            "counts": placement["counts"],
            "rejected_energy": placement["rejected_energy"],
        },
        "blocked_ids": sorted(blocked),
        "seconds": round(time.time() - start, 1),
    }


def main(v4, v5, out):
    with ProcessPoolExecutor(2) as pool:
        arms = list(pool.map(arm, [v4, v5]))
    results = dict(zip(("ptr_only_v4", "rhea_first_v5"), arms, strict=True))
    before = set(results["ptr_only_v4"]["blocked_ids"])
    after = set(results["rhea_first_v5"]["blocked_ids"])
    results["native_unblocked_in_v5"] = sorted(
        i for i in before - after if kind(i) == "native"
    )
    results["native_blocked_only_in_v5"] = sorted(
        i for i in after - before if kind(i) == "native"
    )
    for name in ("ptr_only_v4", "rhea_first_v5"):
        results[name].pop("blocked_ids")
    Path(out).write_text(json.dumps(results, indent=2) + "\n")
    for name in ("ptr_only_v4", "rhea_first_v5"):
        r = results[name]
        print(
            name, r["blocked"], r["copies_flux_capable"], r["ptrs_selected"], r["rhea"]
        )
    print("native unblocked", len(results["native_unblocked_in_v5"]))


if __name__ == "__main__":
    main(*sys.argv[1:4])
