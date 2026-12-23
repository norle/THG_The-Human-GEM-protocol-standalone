"""Measure one screened layout, with and without its declared links.

Usage, from the repository root (PYTHONPATH=src):
    python publication/ws1/placement/evaluate_screen.py LAYOUT RUN_DIR OUT.json \\
        --links yes|no [--processes N]

For the model after ``add-rhea-transports``:

* links (``links.json``), each kept only if it closes no energy cycle, and the
  ATP yield per glucose, which a proton leak would inflate;
* flux-capable reactions (exact engine of ``draft-v8-results/sinks/sinklib.py``,
  default bounds, cutoff 1e-4) and, of the added ones, those that can carry
  flux without an internal loop (``analysis.loopless``);
* energy-generating cycles in every compartment, the Essential tasks and the
  biomass optimum (MAR13082).

A search that ran out of time is "undecided", counted apart from loops.
"""

import argparse
import json
import re
import sys
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(ROOT / "publication/manuscript/draft-v8-results/sinks"))

BIOMASS = "MAR13082"
CELL = ("total", "active", "loop_free", "undecided")
SEARCH = None
#: Limit of one loop-free search, per direction.
SECONDS = 600.0


def _start(path, seed):
    global SEARCH
    import cobra

    from thg_protocol.analysis.loopless import LooplessSearch

    SEARCH = LooplessSearch(cobra.io.load_json_model(path), seed=seed)


def _capable(identifier):
    return identifier, SEARCH.capable(identifier, seconds=SECONDS)


def artifact(run, stage, name):
    """The recorded output of a stage, whichever attempt produced it."""
    manifest = json.loads((run / "manifest.json").read_text())
    (path,) = [
        run / item["path"]
        for item in manifest["steps"][stage]["outputs"]
        if item["path"].endswith("/" + name)
    ]
    return path


def atp_per_glucose(model):
    """Most ATP from one glucose with only O2, water, phosphate and H+ free."""
    import cobra

    def pool(name, compartment):
        (found,) = [
            m
            for m in model.metabolites
            if m.name == name and m.compartment == compartment
        ]
        return found

    with model:
        for reaction in model.boundary:
            reaction.bounds = 0, 1000
            if any(v > 0 for v in reaction.metabolites.values()):
                reaction.bounds = -1000, 0
        for name, uptake in (
            ("glucose", 1),
            ("O2", 1000),
            ("H2O", 1000),
            ("Pi", 1000),
            ("H+", 1000),
        ):
            for reaction in pool(name, "e").reactions:
                if reaction.boundary:
                    (value,) = reaction.metabolites.values()
                    if value < 0:
                        reaction.lower_bound = -uptake
                    else:
                        reaction.upper_bound = uptake
        use = cobra.Reaction("ATP_USE", lower_bound=0, upper_bound=1000)
        use.add_metabolites(
            {
                pool(name, "c"): value
                for name, value in (
                    ("ATP", -1),
                    ("H2O", -1),
                    ("ADP", 1),
                    ("Pi", 1),
                    ("H+", 1),
                )
            }
        )
        model.add_reactions([use])
        model.objective = use
        return model.slim_optimize()


def loop_free(model, path, wanted, processes):
    """Reaction ID -> True, False or None (search ran out of time)."""
    from thg_protocol.analysis.loopless import LooplessSearch

    result = dict.fromkeys(LooplessSearch(model, threads=4).sample(wanted), True)
    left = sorted(set(wanted) - set(result))
    if left:
        with ProcessPoolExecutor(
            processes, initializer=_start, initargs=(str(path), 0)
        ) as pool:
            result.update(pool.map(_capable, left))
    return result, len(left)


def added_reactions(model, run):
    """ID -> (origin, placement label) of every reaction the build added."""

    def report(stage, name):
        return json.loads(artifact(run, stage, name).read_text())

    database = set(
        report("add-human-database", "human-database-placement.json")["added"]
    )
    transports = set(report("add-rhea-transports", "rhea-placement.json")["added"])
    rows = {}
    for reaction in model.reactions:
        rid = reaction.id
        if match := re.match(r"THG_mar\d+_([a-z]+)_", rid):
            rows[rid] = ("copy", match[1])
        elif rid in database:
            rows[rid] = ("human-database", rid.rsplit("_", 1)[1])
        elif rid in transports:
            rows[rid] = ("transport", rid.rsplit("_", 1)[1])
        elif rid.startswith("THG_LINK_"):
            rows[rid] = ("link", "")
        elif rid.startswith("THG_"):
            raise ValueError(f"cannot tell where {rid} comes from")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layout")
    parser.add_argument("run", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--links", choices=("yes", "no"), required=True)
    parser.add_argument("--processes", type=int, default=4)
    args = parser.parse_args()

    from run_build import pin_solver

    pin_solver()
    import cobra
    import sinklib

    from thg_protocol.gapfill.links import add_compartment_links, drop_energy_links
    from thg_protocol.raven_tasks import load_task_input
    from thg_protocol.tasks import run_task_suite
    from thg_protocol.validation import energy_cycles

    started = time.time()
    folder = HERE / args.layout
    config = json.loads((folder / "config.json").read_text())
    source = artifact(args.run, "add-rhea-transports", "rhea-augmented.json")
    model = cobra.io.load_json_model(str(source))
    out = {"layout": args.layout, "links": args.links, "source": str(source)}
    if args.links == "yes":
        report = add_compartment_links(
            model,
            json.loads((folder / "links.json").read_text()),
            config["beta2"].get("compartment_types"),
        )
        report["energy_check"] = drop_energy_links(model, report.pop("added"))
        out["link_report"] = report
    rows = added_reactions(model, args.run)
    out["reactions"], out["metabolites"] = len(model.reactions), len(model.metabolites)
    path = args.output.with_suffix(".model.json")
    cobra.io.save_json_model(model, str(path))

    network = sinklib.Network(model)
    active = {
        rid
        for rid, ok in zip(network.rxn_ids, network.flux_capable(), strict=True)
        if ok
    }
    out["flux_capable"] = len(active)
    free, searched = loop_free(
        model, path, [rid for rid in rows if rid in active], args.processes
    )
    out["loop_free_searches"] = searched
    table = defaultdict(lambda: dict.fromkeys(CELL, 0))
    undecided = []
    for rid, (origin, label) in rows.items():
        cell = table[f"{origin}:{label}"]
        cell["total"] += 1
        cell["active"] += rid in active
        cell["loop_free"] += free.get(rid) is True
        if rid in active and free[rid] is None:
            cell["undecided"] += 1
            undecided.append(rid)
    out["added"] = dict(sorted(table.items()))
    out["undecided"] = undecided
    names = {True: "loop-free", False: "loop", None: "undecided"}
    out["status"] = {
        rid: names[free[rid]] if rid in active else "blocked" for rid in rows
    }
    out["atp_per_glucose"] = atp_per_glucose(model)
    model.objective = BIOMASS
    out["biomass"] = model.slim_optimize()
    energy = energy_cycles(model, "all")
    out["energy"] = {
        "passed": energy["passed"],
        "status": energy["status"],
        "tested": len(energy["tested"]),
        "cycles": sorted(energy["cycles"]),
    }
    suite = load_task_input(config["gapfill"]["task_suite"], model)
    tasks = run_task_suite(model, suite)
    out["tasks"] = {
        "counts": tasks.get("counts"),
        "failed": [
            row.get("id") for row in tasks["tasks"] if row.get("status") != "passed"
        ],
    }
    out["seconds"] = round(time.time() - started)
    args.output.write_text(json.dumps(out, indent=1) + "\n")
    print({k: v for k, v in out.items() if k not in ("status", "undecided")})


if __name__ == "__main__":
    main()
