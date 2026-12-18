"""Budget curve: most ceiling targets of a compartment the best k sinks unblock.

Targets are the reactions touching the compartment that a sink on every one of
its metabolites unblocks (as in part_a.py / part_b.py). For each budget k a
MILP (``sinklib.budget_cover``) maximises the targets one flux vector can
activate with at most k reversible sinks on metabolites of the compartment;
the chosen sets are re-checked with the exact consistency engine.

Usage, from the repo root, in the thg_standalone env:
    python publication/manuscript/draft-v8-results/sinks/pareto.py COMP [THREADS]

One process per budget.
"""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sinklib as L  # noqa: E402

BUDGETS = [5, 12, 25, 50, 100, 200, 400, 600, 800]


def one(comp, k, threads):
    model = L.load_reference()
    names = {m.id: m.name for m in model.metabolites}
    base = L.Network(model)
    base_ok = base.flux_capable(threads=threads)
    mets = [m.id for m in model.metabolites if m.compartment == comp]
    cnet = L.Network(model, sinks=mets)
    cok = cnet.flux_capable(known_ok=base_ok, threads=threads)
    touch = L.touches(cnet, model, comp)
    n0 = cnet.base_n
    targets = [j for j in range(n0) if touch[j] and cok[j] and not base_ok[j]]
    res = L.budget_cover(cnet, cok, mets, targets, k, threads=threads, time_limit=900)
    chosen = res.get("chosen", [])
    net = L.Network(model, sinks=chosen)
    ok = net.flux_capable(known_ok=base_ok, threads=threads)
    res["validated"] = int(sum(ok[j] for j in targets))
    res["names"] = sorted(names[m] for m in chosen)
    res["targets"] = len(targets)
    print(comp, k, res.get("covered"), res["validated"], res["optimal"], flush=True)
    return res


def main(comp, threads=4):
    with ProcessPoolExecutor(len(BUDGETS)) as pool:
        rows = list(pool.map(one, [comp] * len(BUDGETS), BUDGETS,
                             [threads] * len(BUDGETS)))
    out = {"compartment": comp, "targets": rows[0]["targets"], "budgets": rows}
    (L.HERE / f"pareto-{comp}.json").write_text(json.dumps(out, indent=2) + "\n")


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 4)
