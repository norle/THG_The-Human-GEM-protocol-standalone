"""Rhea-first placements on the v4 gapfill source (v5 plan, Task 3).

Two arms, each in its own process, with the pinned Gurobi settings:

- ``beta2``: the v4 gapfill source (``load-gapfill-source/source.json``) as is
- ``rhea``: plus the schema 2 catalogue placed by ``place_rhea_transports``,
  energy gate over every compartment

Blocked reactions use the validation's own call (``consistency.blocked_reactions``,
zero cutoff 1e-4), as in ``draft-v4-results/ptr-ceiling``.

Usage, from the repo root:
    python measure.py RUN_DIR CATALOGUE OUT_JSON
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


def arm(name, run, catalogue):
    sys.path.insert(0, "src")
    run_path("publication/ws1/run_build.py")["pin_solver"]()
    from thg_protocol.analysis import consistency
    from thg_protocol.gapfill.rhea import place_rhea_transports
    from thg_protocol.io.models import load_model

    source = Path(run) / "artifacts/load-gapfill-source/attempt-0001/source.json"
    model = load_model(source)
    start = time.time()
    result = {"source_sha256": hashlib.sha256(source.read_bytes()).hexdigest()}
    if name == "rhea":
        report = place_rhea_transports(
            model, json.loads(Path(catalogue).read_text()), energy_compartments="all"
        )
        report.pop("energy_gate", None)
        result["placement"] = report
        result["catalogue_sha256"] = hashlib.sha256(
            Path(catalogue).read_bytes()
        ).hexdigest()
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


def main(run, catalogue, out):
    with ProcessPoolExecutor(2) as pool:
        results = dict(pool.map(arm, ["beta2", "rhea"], [run] * 2, [catalogue] * 2))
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
    main(*sys.argv[1:4])
