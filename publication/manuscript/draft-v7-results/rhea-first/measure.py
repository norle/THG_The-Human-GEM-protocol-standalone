"""Rhea-first comparison on the v7 build: β2 export against the Rhea stage output.

Copy of ``draft-v5-results/rhea-first/measure.py`` for v7. Instead of placing
a catalogue again, it compares the two models the v7 build wrote, so the Rhea
arm is exactly what the build placed:

- ``beta2``: ``export-beta2/thg-beta2-candidate.json``
- ``rhea``: ``add-rhea-transports/rhea-augmented.json`` (the v7 gapfill source)

Each arm runs in its own process with the pinned Gurobi settings. Blocked
reactions use the validation's own call (``consistency.blocked_reactions``,
zero cutoff 1e-4), as in ``draft-v4-results/ptr-ceiling``.

Usage, from the repo root:
    python measure.py RUN_DIR OUT_JSON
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
    match = re.match(r"THG_mar\d+_([a-z]+)_", reaction_id)
    return f"copy:{match.group(1)}" if match else "native"


ARMS = {
    "beta2": "export-beta2/attempt-0001/thg-beta2-candidate.json",
    "rhea": "add-rhea-transports/attempt-0001/rhea-augmented.json",
}


def arm(name, run):
    sys.path.insert(0, "src")
    run_path("publication/ws1/run_build.py")["pin_solver"]()
    from thg_protocol.analysis import consistency
    from thg_protocol.io.models import load_model

    source = Path(run) / "artifacts" / ARMS[name]
    model = load_model(source)
    start = time.time()
    result = {
        "source": str(source),
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
    }
    if name == "rhea":
        stage = Path(run) / "artifacts/add-rhea-transports/attempt-0001"
        placement = json.loads((stage / "rhea-placement.json").read_text())
        result["placement"] = {"counts": placement.get("counts")}
    blocked = set(consistency.blocked_reactions(model))
    ids = [r.id for r in model.reactions]
    total = Counter(kind(i) for i in ids)
    stuck = Counter(kind(i) for i in ids if i in blocked)
    copies = [k for k in total if k.startswith("copy:")]
    result.update(
        reactions=len(ids),
        blocked=len(blocked),
        by_kind={
            k: {"total": total[k], "flux_capable": total[k] - stuck[k]}
            for k in sorted(total)
        },
        copies_flux_capable=sum(total[k] - stuck[k] for k in copies),
        blocked_ids=sorted(blocked),
        seconds=round(time.time() - start, 1),
    )
    return name, result


def main(run, out):
    with ProcessPoolExecutor(2) as pool:
        results = dict(pool.map(arm, ["beta2", "rhea"], [run] * 2))
    before = set(results["beta2"]["blocked_ids"])
    after = set(results["rhea"]["blocked_ids"])
    unblocked = before - after
    results["rhea"]["unblocked_vs_beta2"] = {
        "total": len(unblocked),
        "by_kind": dict(Counter(kind(i) for i in unblocked)),
        "native_ids": sorted(i for i in unblocked if kind(i) == "native"),
    }
    for result in results.values():
        result.pop("blocked_ids")
    Path(out).write_text(json.dumps(results, indent=2, default=str) + "\n")
    placement = results["rhea"]["placement"]["counts"]
    print("placement", placement)
    print(
        "blocked",
        results["beta2"]["blocked"],
        "->",
        results["rhea"]["blocked"],
        "copies flux-capable",
        results["beta2"]["copies_flux_capable"],
        "->",
        results["rhea"]["copies_flux_capable"],
        "unblocked",
        results["rhea"]["unblocked_vs_beta2"]["total"],
    )


if __name__ == "__main__":
    main(*sys.argv[1:3])
