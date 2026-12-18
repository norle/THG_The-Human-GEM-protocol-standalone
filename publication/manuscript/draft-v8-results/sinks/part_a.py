"""Part A: sinks that unblock the cell membrane compartment (``a``) of the v8 reference.

Steps (see README.md):
1. singleton and directional dead-end metabolites of ``a``;
2. flux-capable counts with sinks on singletons, on all dead ends (reversible
   [-1000, 1000] and consumption-only [0, 1000]), iterated effective dead ends,
   the cofactor-only hypothesis, and the ceiling (a sink on every ``a``
   metabolite);
3. minimum sink sets (MILP) for the ceiling targets, and for the targets of the
   singleton and dead-end variants restricted to their candidates;
4. energy and leak checks for the minimum and cofactor sets (``energy.py``).

Usage, from the repo root, in the thg_standalone env:
    python publication/manuscript/draft-v8-results/sinks/part_a.py
"""

import csv
import hashlib
import json
import sys
import time
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parent))
import sinklib as L  # noqa: E402

COMP = "a"
OUT = L.HERE


def counts(table, net, ok, comp):
    ids = {r for r, o in zip(net.rxn_ids, ok) if o}
    return L.summarize(table, ids, comp)


def main():
    t0 = time.time()
    model = L.load_reference()
    hd = L.human_db_ids()
    table = L.reaction_table(model, hd)
    names = {m.id: m.name for m in model.metabolites}
    base_net = L.Network(model)
    base_ok = base_net.flux_capable()
    n_blocked = int((~base_ok).sum())
    assert n_blocked == 6238, n_blocked  # ptr-ceiling "selected" arm (= reference)
    out = {
        "model": str(L.REF.relative_to(L.ROOT)),
        "sha256": hashlib.sha256(L.REF.read_bytes()).hexdigest(),
        "cutoff": L.CUTOFF,
        "base_blocked_all": n_blocked,
        "variants": {},
    }

    # 1. dead ends
    singletons, only_made, only_used = L.dead_ends(model, COMP)
    dead = sorted(set(singletons) | set(only_made) | set(only_used))
    a_mets = [m.id for m in model.metabolites if m.compartment == COMP]
    out["metabolites_in_a"] = len(a_mets)
    out["dead_ends"] = {
        "singletons": len(singletons),
        "only_produced": len(only_made),
        "only_consumed": len(only_used),
        "union": len(dead),
        "singletons_that_are_also_directional": len(
            set(singletons) & (set(only_made) | set(only_used))
        ),
    }
    with (OUT / "part-a-dead-ends.csv").open("w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["metabolite", "name", "singleton", "only_produced", "only_consumed",
                    "n_reactions"])
        for mid in dead:
            met = model.metabolites.get_by_id(mid)
            w.writerow([mid, names[mid], mid in singletons, mid in only_made,
                        mid in only_used, len(met.reactions)])

    a_touch_base = L.touches(base_net, model, COMP)

    def run(label, sinks, bounds=(-1000.0, 1000.0), keep=False):
        net = L.Network(model, sinks=sinks, sink_bounds=bounds)
        ok = net.flux_capable(known_ok=base_ok)
        row = {"sinks": len(sinks), "sink_bounds": list(bounds),
               **counts(table, net, ok, COMP),
               "all_compartments_flux_capable": int(ok[: net.base_n].sum()),
               "sinks_carrying_flux": int(ok[net.base_n:].sum())}
        out["variants"][label] = row
        c = row["copies"]
        print(f"{label:38s} sinks {len(sinks):5d}  a-copies {c['flux_capable']:4d}/{c['total']}"
              f"  a-all {row['all_total']['flux_capable']:4d}/{row['all_total']['total']}"
              f"  model {row['all_compartments_flux_capable']}", flush=True)
        return (net, ok) if keep else ok

    run("base", [])
    run("singletons", singletons)
    run("singletons_consume_only", singletons, (0.0, 1000.0))
    ok_dead = run("dead_ends", dead)
    run("dead_ends_consume_only", dead, (0.0, 1000.0))

    # iterate effective dead ends (blocked reactions outside a removed)
    sunk = list(dead)
    rounds = []
    ok_it = ok_dead
    for rnd in range(1, 21):
        net = L.Network(model, sinks=sunk)
        new = L.effective_dead_ends(net, model, COMP, ok_it, set(sunk))
        if not new:
            break
        sunk += new
        ok_it = run(f"iterated_round_{rnd}", sunk)
        rounds.append({"round": rnd, "new_sinks": len(new),
                       "examples": [names[m] for m in new[:15]]})
    out["iteration"] = rounds
    out["iterated_sinks"] = len(sunk)

    # cofactor hypothesis
    by_name = {}
    for mid in a_mets:
        by_name.setdefault(names[mid], []).append(mid)
    cof = [mid for n in L.COFACTORS for mid in by_name.get(n, [])]
    out["cofactor_metabolites"] = {names[m]: m for m in cof}
    run("cofactors_12", cof)
    run("cofactors_5_h2o_pi_h_atp_adp", [m for m in cof if names[m] in
                                          ("H2O", "Pi", "H+", "ATP", "ADP")])
    run("cofactors_12_plus_singletons", sorted(set(cof) | set(singletons)))

    # ceiling: a sink on every a metabolite
    ceil_net, ceil_ok = run("ceiling_all_a_metabolites", a_mets, keep=True)
    ceil_touch = L.touches(ceil_net, model, COMP)
    n0 = ceil_net.base_n
    targets = [j for j in range(n0) if ceil_touch[j] and ceil_ok[j] and not base_ok[j]]
    still = [ceil_net.rxn_ids[j] for j in range(n0) if ceil_touch[j] and not ceil_ok[j]]
    out["ceiling_targets"] = len(targets)
    out["ceiling_still_blocked_a"] = len(still)
    (OUT / "part-a-still-blocked-at-ceiling.txt").write_text("\n".join(still) + "\n")

    # 3. minimum sink sets
    mins = {}
    log = str(OUT / "logs/part-a-milp-ceiling.log")
    (OUT / "logs").mkdir(exist_ok=True)
    res = L.min_sinks(ceil_net, ceil_ok, a_mets, targets, log=log)
    mins["ceiling"] = res
    print("MILP ceiling:", {k: v for k, v in res.items() if k != "chosen"}, flush=True)
    if res.get("chosen") is not None:
        ok_min = run("minimum_set", res["chosen"])
        res["names"] = sorted(names[m] for m in res["chosen"])
        res["validated_targets_unblocked"] = int(
            sum(ok_min[j] for j in targets)
        )
        # minimum consume-only set for comparison
    # consume-only ceiling and minimum
    cnet, cok = run("ceiling_consume_only", a_mets, (0.0, 1000.0), keep=True)
    ctargets = [j for j in range(n0) if ceil_touch[j] and cok[j] and not base_ok[j]]
    res_c = L.min_sinks(cnet, cok, a_mets, ctargets, irreversible=True)
    mins["ceiling_consume_only"] = res_c
    if res_c.get("chosen") is not None:
        res_c["names"] = sorted(names[m] for m in res_c["chosen"])
    # minimum within singleton candidates and within dead-end candidates
    for label, cands in (("singletons", singletons), ("dead_ends", dead)):
        net, ok = L.Network(model, sinks=cands), None
        ok = net.flux_capable(known_ok=base_ok)
        tg = [j for j in range(n0) if ceil_touch[j] and ok[j] and not base_ok[j]]
        r = L.min_sinks(net, ok, cands, tg)
        if r.get("chosen") is not None:
            r["names"] = sorted(names[m] for m in r["chosen"])
        mins[label] = r
        print(f"MILP {label}:", {k: v for k, v in r.items() if k not in ("chosen", "names")},
              flush=True)
    out["minimum"] = mins

    # composition of the ceiling minimum set
    if res.get("chosen"):
        ch = set(res["chosen"])
        res["composition"] = {
            "singletons": len(ch & set(singletons)),
            "directional_dead_ends_not_singleton": len(ch & (set(dead) - set(singletons))),
            "other": len(ch - set(dead)),
            "cofactors": sorted(names[m] for m in ch & set(cof)),
            "dead_ends_not_needed": len(set(dead) - ch),
        }
        with (OUT / "part-a-minimum-set.csv").open("w", newline="") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(["metabolite", "name", "singleton", "dead_end", "n_reactions"])
            for mid in sorted(ch, key=lambda x: names[x].lower()):
                w.writerow([mid, names[mid], mid in singletons, mid in dead,
                            len(model.metabolites.get_by_id(mid).reactions)])

    # island test: a-reactions that stay flux-capable with every reaction
    # linking a to another compartment closed carry flux only in loops inside a
    cross = [r.id for r in model.reactions
             if COMP in {m.compartment for m in r.metabolites}
             and len({m.compartment for m in r.metabolites}) > 1]
    out["cross_compartment_reactions"] = [
        {"id": rid, "equation": model.reactions.get_by_id(rid).build_reaction_string(True),
         "flux_capable": bool(base_ok[base_net.rxn_ids.index(rid)])} for rid in cross]
    with model:
        for rid in cross:
            model.reactions.get_by_id(rid).bounds = (0.0, 0.0)
        net = L.Network(model)
        ok = net.flux_capable()
        island = [net.rxn_ids[j] for j in range(net.base_n)
                  if a_touch_base[j] and ok[j]]
    out["island_flux_capable_a_reactions"] = len(island)
    (OUT / "part-a-island-flux-capable.txt").write_text(
        "\n".join(f"{rid}\t{model.reactions.get_by_id(rid).build_reaction_string(True)}"
                  for rid in island) + "\n")
    print("island flux-capable a reactions:", len(island), flush=True)

    with (OUT / "part-a-variants.csv").open("w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["variant", "sinks", "sink_bounds", "a_copies_total",
                    "a_copies_flux_capable", "a_all_total", "a_all_flux_capable",
                    "a_human_db_flux_capable", "a_human_db_total", "a_ptr_flux_capable",
                    "a_ptr_total", "model_flux_capable_excl_sinks"])
        for k, v in out["variants"].items():
            hdb = v["all"].get("human_db", {"total": 0, "flux_capable": 0})
            ptr = v["all"].get("ptr", {"total": 0, "flux_capable": 0})
            w.writerow([k, v["sinks"], "/".join(map(str, v["sink_bounds"])),
                        v["copies"]["total"], v["copies"]["flux_capable"],
                        v["all_total"]["total"], v["all_total"]["flux_capable"],
                        hdb["flux_capable"], hdb["total"], ptr["flux_capable"],
                        ptr["total"], v["all_compartments_flux_capable"]])
    out["seconds"] = round(time.time() - t0, 1)
    (OUT / "part-a.json").write_text(json.dumps(out, indent=2) + "\n")


if __name__ == "__main__":
    main()
