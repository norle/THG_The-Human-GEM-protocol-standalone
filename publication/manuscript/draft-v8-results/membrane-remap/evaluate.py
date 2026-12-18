"""Build a remapped model from ``plans/<variant>.json`` and check it.

For the variant (or ``reference`` for the unchanged v8 reference):

* flux-capable reactions with the project rule,
  ``thg_protocol.analysis.consistency.blocked_reactions`` (COBRA
  ``find_blocked_reactions``, zero cutoff 1e-4), solver pinned as
  ``publication/ws1/run_build.py`` (Gurobi, tolerances 1e-7), default bounds;
  cross-checked with the exact fast engine of ``../sinks/sinklib.py``;
* biomass (MAR13082) at default bounds;
* the all-compartment energy-cycle assay ``validation.energy_cycles(model,
  "all")`` (MEMOTE couples via ``analysis.leakage``);
* metabolite leaks with all boundaries closed (``analysis.leakage.
  metabolite_leaks``).

Writes ``evaluations/<variant>.json`` (status per reaction in
``evaluations/<variant>-blocked.json``).

Usage, from the repo root (PYTHONPATH=src):
    python publication/manuscript/draft-v8-results/membrane-remap/evaluate.py VARIANT [PROCESSES]
"""

from __future__ import annotations

import json
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "sinks"))
import remaplib as L  # noqa: E402


def pin_solver(processes):
    import cobra
    import gurobipy

    cobra.Configuration().solver = "gurobi"
    cobra.Configuration().processes = processes
    cobra.Configuration().tolerance = 1e-7
    for key, value in {"Threads": 2, "FeasibilityTol": 1e-7,
                       "OptimalityTol": 1e-7, "IntFeasTol": 1e-7}.items():
        gurobipy.setParam(key, value)


def main(variant, processes):
    import cobra

    sys.path.insert(0, str(L.ROOT / "src"))
    from thg_protocol.analysis import consistency
    from thg_protocol.analysis.leakage import metabolite_leaks
    from thg_protocol.validation import energy_cycles

    import sinklib

    pin_solver(processes)
    t0 = time.time()
    model = cobra.io.load_json_model(str(L.REF))
    hd_ids = set(L.load_json(L.HD_PLACEMENT)["added"])
    plan = None
    if variant != "reference":
        plan = L.load_json(HERE / f"plans/{variant}.json")
        source = variant.split("_", 1)[0]  # a_* or v_*
        L.build_variant(model, source, plan)
    model.objective = L.BIOMASS
    out = {
        "variant": variant,
        "reactions": len(model.reactions),
        "metabolites": len(model.metabolites),
        "compartments": sorted(model.compartments),
        "build_seconds": round(time.time() - t0, 1),
    }
    t = time.time()
    blocked = set(consistency.blocked_reactions(model))
    out["blocked_seconds"] = round(time.time() - t, 1)
    t = time.time()
    net = sinklib.Network(model)
    ok = net.flux_capable()
    fast_blocked = {r for r, o in zip(net.rxn_ids, ok) if not o}
    out["fast_engine_seconds"] = round(time.time() - t, 1)
    out["fast_engine_agrees"] = fast_blocked == blocked
    out["fast_engine_diff"] = sorted(fast_blocked ^ blocked)[:50]
    out["blocked"] = len(blocked)
    out["flux_capable"] = len(model.reactions) - len(blocked)
    by_origin = Counter()
    by_origin_ok = Counter()
    copies_by_letter = Counter()
    copies_by_letter_ok = Counter()
    for r in model.reactions:
        o = L.origin(r.id, hd_ids, r.boundary)
        by_origin[o] += 1
        by_origin_ok[o] += r.id not in blocked
        hit = L.COPY.match(r.id)
        if hit:
            copies_by_letter[hit.group(2)] += 1
            copies_by_letter_ok[hit.group(2)] += r.id not in blocked
    out["by_origin"] = {o: {"reactions": by_origin[o], "flux_capable": by_origin_ok[o]} for o in sorted(by_origin)}
    out["copies_by_letter"] = {k: {"reactions": copies_by_letter[k], "flux_capable": copies_by_letter_ok[k]} for k in sorted(copies_by_letter)}
    if plan is not None:
        status = {}
        for row in plan["rows"]:
            rid = row["reaction"]
            if row["outcome"] == "vanishes":
                status[rid] = None
            elif row["outcome"] == "new":
                status[rid] = rid not in blocked
            else:
                status[rid] = row["into"] not in blocked
        per = Counter()
        for row in plan["rows"]:
            key = (row["origin"], row["outcome"], status[row["reaction"]])
            per[key] += 1
        out["moved"] = {
            "rows": len(plan["rows"]),
            "functional_after": sum(1 for v in status.values() if v),
            "by_origin": {
                o: {
                    "rows": sum(1 for r in plan["rows"] if r["origin"] == o),
                    "functional_after": sum(1 for r in plan["rows"] if r["origin"] == o and status[r["reaction"]]),
                }
                for o in sorted({r["origin"] for r in plan["rows"]})
            },
            "by_origin_outcome_status": [
                {"origin": k[0], "outcome": k[1], "flux_capable": k[2], "n": n}
                for k, n in sorted(per.items(), key=lambda x: (x[0][0], x[0][1], str(x[0][2])))
            ],
            "new_reactions": sum(1 for r in plan["rows"] if r["outcome"] == "new"),
            "new_reactions_flux_capable": sum(1 for r in plan["rows"] if r["outcome"] == "new" and status[r["reaction"]]),
        }
        (HERE / "evaluations").mkdir(exist_ok=True)
        (HERE / f"evaluations/{variant}-status.json").write_text(json.dumps(status) + "\n")
    t = time.time()
    out["biomass"] = model.slim_optimize(error_value=float("nan"))
    res = energy_cycles(model, "all")
    out["energy_cycles"] = {
        "passed": res["passed"],
        "status": res["status"],
        "tested": len(res["tested"]),
        "cycles": sorted(res["cycles"]),
        "positive_assays": sorted(
            {f"{a['target']}@{a['compartment']}" for a in res.get("assays", [])
             if (a.get("maximum") or 0) > model.tolerance}
        ),
    }
    out["energy_seconds"] = round(time.time() - t, 1)
    t = time.time()
    leaks = metabolite_leaks(model)
    out["leaks"] = {k: len(v) for k, v in leaks.items()}
    out["leak_ids"] = leaks
    out["leak_seconds"] = round(time.time() - t, 1)
    (HERE / "evaluations").mkdir(exist_ok=True)
    (HERE / f"evaluations/{variant}-blocked.json").write_text(json.dumps(sorted(blocked)) + "\n")
    (HERE / f"evaluations/{variant}.json").write_text(json.dumps(out, indent=1) + "\n")
    print(variant, json.dumps({k: v for k, v in out.items() if k not in ("leak_ids", "fast_engine_diff")})[:3000], flush=True)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 1)
