"""Ceiling of PTR-only gapfill on the v7 gapfill source (β2 export + Rhea).

Copy of ``draft-v4-results/ptr-ceiling/measure.py`` for v7. In v7 the gapfill
source (``load-gapfill-source/source.json``) is the ``add-rhea-transports``
output, so the first arm already holds the 272 Rhea transports. Rhea
transports are counted as their own kind.

Adds PTR candidates to the gapfill input exactly as the gapfill stage adds them
(``thg_protocol.gapfill.ptr._add_ptr``) and counts blocked reactions with the
validation's own call (``consistency.blocked_reactions``, zero cutoff 1e-4,
pinned Gurobi). Three arms, each in its own process:

- ``source``: the gapfill input as is
- ``selected``: plus the 55 PTRs the v7 plan kept
- ``all``: plus all 3,489 generated candidates (the most any PTR-only plan
  under the v7 rules could reach)

The ``all`` arm is also run through the energy-cycle assay.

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
    if reaction_id.startswith("GAPFILL_"):
        return "gapfill"
    match = re.match(r"THG_mar\d+_([a-z]+)_", reaction_id)
    return f"copy:{match.group(1)}" if match else "native"


def arm(name, run):
    sys.path.insert(0, "src")
    run_path("publication/ws1/run_build.py")["pin_solver"]()
    from thg_protocol.analysis import consistency
    from thg_protocol.gapfill.ptr import PtrCandidate, _add_ptr
    from thg_protocol.io.models import load_model
    from thg_protocol.validation import energy_cycles

    artifacts = Path(run) / "artifacts"
    source = artifacts / "load-gapfill-source/attempt-0001/source.json"
    model = load_model(source)
    candidates = [
        PtrCandidate.from_dict(json.loads(line))
        for line in (
            artifacts / "generate-gapfill-candidates/attempt-0001/ptr-candidates.jsonl"
        ).open()
    ]
    plan = artifacts / "generate-gapfill-plan/attempt-0001"
    report = json.loads((plan / "gapfill-report.json").read_text())
    if name == "selected":
        keep = set(report["selected"])
        candidates = [c for c in candidates if c.reaction_id in keep]
        assert len(candidates) == len(keep), "selected PTRs missing from candidates"
    elif name == "source":
        candidates = []
    present = {r.id for r in model.reactions}
    added = 0
    for candidate in candidates:
        if candidate.reaction_id not in present:
            _add_ptr(model, candidate)
            added += 1
    start = time.time()
    blocked = set(consistency.blocked_reactions(model))
    ids = [r.id for r in model.reactions]
    total = Counter(kind(i) for i in ids)
    stuck = Counter(kind(i) for i in ids if i in blocked)
    result = {
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "ptrs_added": added,
        "reactions": len(ids),
        "blocked": len(blocked),
        "by_kind": {
            k: {"total": total[k], "flux_capable": total[k] - stuck[k]}
            for k in sorted(total)
        },
        "blocked_ids": sorted(blocked),
        "seconds": round(time.time() - start, 1),
    }
    if name == "all":
        cycles = energy_cycles(model)
        result["energy_cycles"] = {
            k: v for k, v in cycles.items() if not isinstance(v, (list, dict))
        }
        result["energy_cycles"]["positive"] = [
            a["energy_metabolite"]
            for a in cycles.get("assays", [])
            if (a.get("maximum") or 0) > 1e-7
        ]
    return name, result


def main(run, out):
    with ProcessPoolExecutor(3) as pool:
        results = dict(pool.map(arm, ["source", "selected", "all"], [run] * 3))
    original = set(results["source"]["blocked_ids"])
    for name in ("selected", "all"):
        results[name]["unblocked_vs_source"] = len(
            original - set(results[name]["blocked_ids"])
        )
    for result in results.values():
        result.pop("blocked_ids")
    Path(out).write_text(json.dumps(results, indent=2) + "\n")
    for name, result in results.items():
        print(
            name,
            result["ptrs_added"],
            result["blocked"],
            result.get("unblocked_vs_source"),
        )


if __name__ == "__main__":
    main(*sys.argv[1:3])
