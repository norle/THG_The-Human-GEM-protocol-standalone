"""Part B: singleton, dead-end, ceiling and minimum sink sets per compartment.

For every compartment X of the v8 reference, sinks (reversible, [-1000, 1000])
are added only on metabolites of X:

- singletons: metabolites of X in exactly one reaction (no boundary reaction);
- dead ends: singletons plus metabolites bounds let only be made or only used;
- ceiling: a sink on every metabolite of X (the most sinks in X can unblock);
- minimum: fewest sinks of X (MILP over all X metabolites) that unblock every
  reaction touching X that the ceiling unblocks;
- budget curve: most ceiling targets the best k sinks unblock (k = 5, 12, 25).

Plus one global run with all singleton sinks of all compartments at once, and
one with all dead-end sinks at once.

Usage, from the repo root, in the thg_standalone env:
    python publication/manuscript/draft-v8-results/sinks/part_b.py [WORKERS] [COMP ...]
"""

import csv
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parent))
import sinklib as L  # noqa: E402

OUT = L.HERE / "part-b"
BUDGETS = (5, 12, 25)


def setup():
    model = L.load_reference()
    hd = L.human_db_ids()
    table = L.reaction_table(model, hd)
    base_net = L.Network(model)
    base_ok = base_net.flux_capable()
    assert int((~base_ok).sum()) == 6238
    return model, table, base_net, base_ok


def counts(table, net, ok, comp):
    ids = {r for r, o in zip(net.rxn_ids, ok) if o}
    return L.summarize(table, ids, comp)


def compartment(comp, threads=4):
    t0 = time.time()
    model, table, base_net, base_ok = setup()
    names = {m.id: m.name for m in model.metabolites}
    mets = [m.id for m in model.metabolites if m.compartment == comp]
    singletons, made, used = L.dead_ends(model, comp)
    dead = sorted(set(singletons) | set(made) | set(used))
    row = {"compartment": comp, "name": L.COMPARTMENTS[comp], "metabolites": len(mets),
           "singletons": len(singletons), "dead_ends": len(dead), "variants": {}}

    def run(label, sinks, keep=False):
        net = L.Network(model, sinks=sinks)
        ok = net.flux_capable(known_ok=base_ok, threads=threads)
        row["variants"][label] = {"sinks": len(sinks), **counts(table, net, ok, comp),
                                  "model_flux_capable": int(ok[: net.base_n].sum())}
        return net, ok

    run("base", [])
    _, ok_s = run("singletons", singletons)
    _, ok_d = run("dead_ends", dead)
    cnet, cok = run("ceiling", mets)
    n0 = cnet.base_n
    touch = L.touches(cnet, model, comp)
    targets = [j for j in range(n0) if touch[j] and cok[j] and not base_ok[j]]
    row["ceiling_targets"] = len(targets)
    row["targets_by_singletons"] = int(sum(ok_s[j] for j in targets))
    row["targets_by_dead_ends"] = int(sum(ok_d[j] for j in targets))
    (OUT / "logs").mkdir(parents=True, exist_ok=True)
    res = L.min_sinks(cnet, cok, mets, targets, threads=threads, time_limit=1800,
                      log=str(OUT / f"logs/milp-{comp}.log"))
    if res.get("chosen") is not None:
        _, ok_m = run("minimum", res["chosen"])
        res["validated_targets_unblocked"] = int(sum(ok_m[j] for j in targets))
        ch = set(res["chosen"])
        res["composition"] = {"singletons": len(ch & set(singletons)),
                              "dead_ends_not_singleton": len(ch & (set(dead) - set(singletons))),
                              "other": len(ch - set(dead))}
        res["names"] = sorted(names[m] for m in ch)
        deg = {m: len(model.metabolites.get_by_id(m).reactions) for m in ch}
        res["top_by_degree"] = [f"{names[m]} ({deg[m]})" for m in
                                sorted(ch, key=lambda m: -deg[m])[:8]]
    row["minimum"] = res
    row["budget"] = []
    for k in BUDGETS:
        b = L.budget_cover(cnet, cok, mets, targets, k, threads=threads)
        b["names"] = sorted(names[m] for m in b.get("chosen", []))
        row["budget"].append(b)
    row["seconds"] = round(time.time() - t0, 1)
    (OUT / f"{comp}.json").write_text(json.dumps(row, indent=2) + "\n")
    print(comp, "done", row["seconds"], "s; min", res.get("n_chosen"), flush=True)
    return comp


def global_runs():
    model, table, base_net, base_ok = setup()
    out = {}
    for label in ("singletons", "dead_ends"):
        sinks = []
        for comp in L.COMPARTMENTS:
            s, made, used = L.dead_ends(model, comp)
            sinks += s if label == "singletons" else sorted(set(s) | set(made) | set(used))
        net = L.Network(model, sinks=sinks)
        ok = net.flux_capable(known_ok=base_ok)
        out[label] = {"sinks": len(sinks),
                      "model_flux_capable": int(ok[: net.base_n].sum()),
                      "by_compartment": {c: counts(table, net, ok, c) for c in L.COMPARTMENTS}}
    out["base"] = {"model_flux_capable": int(base_ok.sum()),
                   "by_compartment": {c: counts(table, base_net, base_ok, c)
                                      for c in L.COMPARTMENTS}}
    (OUT / "global.json").write_text(json.dumps(out, indent=2) + "\n")
    print("global done", flush=True)
    return "global"


def job(item):
    return global_runs() if item == "global" else compartment(item)


def table_out():
    rows = [json.loads((OUT / f"{c}.json").read_text()) for c in L.COMPARTMENTS
            if (OUT / f"{c}.json").exists()]
    with (L.HERE / "part-b-compartments.csv").open("w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["compartment", "metabolites", "singletons", "dead_ends",
                    "copies", "copies_fc_base", "copies_fc_singletons",
                    "copies_fc_dead_ends", "copies_fc_ceiling",
                    "reactions_touching", "all_fc_base", "all_fc_singletons",
                    "all_fc_dead_ends", "all_fc_ceiling", "ceiling_targets",
                    "minimum_sinks", "minimum_optimal", "minimum_gap",
                    "targets_validated", "best5_targets", "best12_targets",
                    "best25_targets", "top_minimum_sink_names"])
        for r in rows:
            v = r["variants"]
            mn = r["minimum"]
            top = mn.get("top_by_degree", [])[:6]
            w.writerow([r["name"], r["metabolites"], r["singletons"], r["dead_ends"],
                        v["base"]["copies"]["total"],
                        *[v[k]["copies"]["flux_capable"] for k in
                          ("base", "singletons", "dead_ends", "ceiling")],
                        v["base"]["all_total"]["total"],
                        *[v[k]["all_total"]["flux_capable"] for k in
                          ("base", "singletons", "dead_ends", "ceiling")],
                        r["ceiling_targets"], mn.get("n_chosen"), mn.get("optimal"),
                        mn.get("gap"), mn.get("validated_targets_unblocked"),
                        *[b.get("covered") for b in r["budget"]],
                        "; ".join(top)])
    with (L.HERE / "part-b-origins.csv").open("w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["compartment", "variant", "origin", "total", "flux_capable"])
        for r in rows:
            for k, v in r["variants"].items():
                w.writerow([r["name"], k, "copies (id letter)", v["copies"]["total"],
                            v["copies"]["flux_capable"]])
                for o, c in v["all"].items():
                    w.writerow([r["name"], k, o, c["total"], c["flux_capable"]])
    if (OUT / "global.json").exists():
        global_table()


def global_table():
    g = json.loads((OUT / "global.json").read_text())
    with (L.HERE / "part-b-global.csv").open("w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["compartment", "origin", "total", "fc_base", "fc_all_singleton_sinks",
                    "fc_all_dead_end_sinks"])
        for c, name in L.COMPARTMENTS.items():
            b = g["base"]["by_compartment"][c]
            rows = [("copies (id letter)", "copies"), ("all reactions touching", "all_total")]
            for label, key in rows:
                w.writerow([name, label, b[key]["total"],
                            *[g[k]["by_compartment"][c][key]["flux_capable"]
                              for k in ("base", "singletons", "dead_ends")]])
            for o in b["all"]:
                w.writerow([name, o, b["all"][o]["total"],
                            *[g[k]["by_compartment"][c]["all"].get(o, {}).get("flux_capable", 0)
                              for k in ("base", "singletons", "dead_ends")]])
        w.writerow(["Whole model", "all reactions (excl. sinks)", None,
                    g["base"]["model_flux_capable"], g["singletons"]["model_flux_capable"],
                    g["dead_ends"]["model_flux_capable"]])


def main(workers, comps):
    OUT.mkdir(exist_ok=True)
    items = comps or ["global", *L.COMPARTMENTS]
    with ProcessPoolExecutor(workers) as pool:
        for done in pool.map(job, items):
            print("finished", done, flush=True)
    table_out()


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "table":
        table_out()
    else:
        main(int(args[0]) if args else 4, args[1:])
