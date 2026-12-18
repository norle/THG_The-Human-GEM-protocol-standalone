"""Check the fast consistency engine against the project's own call.

Runs ``thg_protocol.analysis.consistency.blocked_reactions`` (COBRA FVA,
cutoff 1e-4, solver pinned as ``publication/ws1/run_build.py``) on the
reference as is and with sinks on the singleton metabolites of the cell
membrane, and compares the blocked sets with ``sinklib.Network.flux_capable``.

Usage, from the repo root (PYTHONPATH=src), with PROCESSES worker processes:
    python publication/manuscript/draft-v8-results/sinks/validate_engine.py PROCESSES
"""

import json
import sys
import time
from pathlib import Path

import cobra
import gurobipy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sinklib as L  # noqa: E402


def pin_solver(processes):
    # publication/ws1/run_build.py pin_solver, with more processes
    cobra.Configuration().solver = "gurobi"
    cobra.Configuration().processes = processes
    cobra.Configuration().tolerance = 1e-7
    for key, value in {"Threads": 2, "FeasibilityTol": 1e-7,
                       "OptimalityTol": 1e-7, "IntFeasTol": 1e-7}.items():
        gurobipy.setParam(key, value)


def main(processes):
    sys.path.insert(0, str(L.ROOT / "src"))
    from thg_protocol.analysis import consistency

    pin_solver(processes)
    out = {}
    for label in ("base", "a_singleton_sinks"):
        model = cobra.io.load_json_model(L.REF)
        sinks = L.dead_ends(model, "a")[0] if label != "base" else []
        L.add_sinks(model, sinks)
        t0 = time.time()
        cobra_blocked = set(consistency.blocked_reactions(model))
        t1 = time.time()
        net = L.Network(model)
        ok = net.flux_capable()
        fast_blocked = {r for r, o in zip(net.rxn_ids, ok) if not o}
        out[label] = {
            "sinks": len(sinks),
            "cobra_blocked": len(cobra_blocked),
            "fast_blocked": len(fast_blocked),
            "only_cobra": sorted(cobra_blocked - fast_blocked),
            "only_fast": sorted(fast_blocked - cobra_blocked),
            "cobra_seconds": round(t1 - t0, 1),
            "fast_seconds": round(time.time() - t1, 1),
        }
        print(label, {k: v for k, v in out[label].items() if not isinstance(v, list)},
              len(out[label]["only_cobra"]), len(out[label]["only_fast"]), flush=True)
    (L.HERE / "validate-engine.json").write_text(json.dumps(out, indent=2) + "\n")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 1)
