"""Energy-cycle and leak checks for sink sets of the v8 reference.

For each sink set in ``part-a.json`` (minimum, cofactor sets, singletons):

- protocol assay: ``thg_protocol.validation.energy_cycles(model, "all")``, the
  all-compartment MEMOTE energy-couple test the reference passed. It closes
  every boundary reaction, sinks included, so it tests the network the sinks
  unblock, not the sinks themselves;
- sink-aware assay: the same call with MEMOTE's ``close_boundaries_sensibly``
  wrapped to reopen the added sinks at [-1, 1] (internal reactions are [-1, 1]
  or [0, 1] there), so a sink may supply or remove its metabolite while all
  exchanges stay closed;
- biomass at default bounds with the sinks, and with every exchange closed
  but the sinks open (biomass from sinks alone means they supply mass).

Usage, from the repo root, in the thg_standalone env (PYTHONPATH=src):
    python publication/manuscript/draft-v8-results/sinks/energy.py [label ...]

One JSON per sink set in energy/<label>.json.
"""

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sinklib as L  # noqa: E402


def sink_sets(part_a, model):
    singletons, made, used = L.dead_ends(model, "a")
    names = part_a["cofactor_metabolites"]
    cof = list(names.values())
    five = [names[n] for n in ("H2O", "Pi", "H+", "ATP", "ADP") if n in names]
    sets = {"none": [], "minimum": part_a["minimum"]["ceiling"]["chosen"] or [],
            "cofactors_12": cof, "cofactors_5": five,
            "singletons": singletons,
            "dead_ends": sorted(set(singletons) | set(made) | set(used))}
    return sets


def assay(model, reopen):
    import memote.support.helpers as helpers

    from thg_protocol.validation import energy_cycles

    original = helpers.close_boundaries_sensibly

    def patched(m):
        original(m)
        if reopen:
            for r in m.reactions:
                if r.id.startswith(L.SINK_PREFIX):
                    r.bounds = (-1.0, 1.0)

    helpers.close_boundaries_sensibly = patched
    try:
        res = energy_cycles(model, "all")
    finally:
        helpers.close_boundaries_sensibly = original
    positive = sorted(
        {f"{a['target']}@{a['compartment']}" for a in res.get("assays", [])
         if (a.get("maximum") or 0) > model.tolerance}
    )
    return {"passed": res["passed"], "status": res["status"],
            "tested": len(res["tested"]), "cycles": sorted(res["cycles"]),
            "positive_assays": positive}


def main(labels):
    import gurobipy

    gurobipy.setParam("Threads", 2)
    sys.path.insert(0, str(L.ROOT / "src"))
    part_a = json.loads((L.HERE / "part-a.json").read_text())
    sets = sink_sets(part_a, L.load_reference())
    (L.HERE / "energy").mkdir(exist_ok=True)
    for label in labels or list(sets):
        t0 = time.time()
        model = L.load_reference()
        sinks = sets[label]
        L.add_sinks(model, sinks)
        row = {"sinks": len(sinks)}
        row["biomass_default"] = model.slim_optimize()
        with model:
            for r in model.exchanges:
                r.bounds = (0.0, 0.0)
            row["biomass_exchanges_closed_sinks_open"] = model.slim_optimize(error_value=0.0)
        row["protocol_assay"] = assay(model, reopen=False)
        if sinks:
            row["sink_aware_assay"] = assay(model, reopen=True)
        row["seconds"] = round(time.time() - t0, 1)
        print(label, json.dumps(row)[:600], flush=True)
        (L.HERE / f"energy/{label}.json").write_text(json.dumps(row, indent=2) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
