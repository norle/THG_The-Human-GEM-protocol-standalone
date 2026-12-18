"""Provenance of the cell-membrane (``a``) and vesicle (``v``) reactions of the
v8 reference, and the remap classification for each placement variant.

Variants (rules in ``VARIANTS``):

* ``a_to_c``    every ``a`` reaction moved to the cytosol;
* ``a_to_e``    every ``a`` reaction moved to the extracellular space;
* ``a_best``    copies go to their parent's side: ``c`` if the parent is
  cytosolic, ``e`` if extracellular; any other parent (g, l, m, n, r, x) is
  flagged and placed in ``c``. Reactions without a parent (Human Database,
  gap-fill PTRs) go to the side, c or e, where more of their ``a``
  metabolites already exist (ties: c);
* ``a_parent``  every copy goes back to its parent compartment (it merges
  into its parent: the same as not expanding into ``a`` at all); other
  reactions as in ``a_best``. A reference point, not a placement rule;
* ``v_to_c``     every ``v`` reaction moved to the cytosol;
* ``v_parent``   ``v`` copies go back to their parent compartment; reactions
  without a parent go to c.

Writes, next to this script:

* ``copies-a.csv``, ``copies-v.csv``  one row per copy (provenance + outcome
  per variant)
* ``reactions-a.csv``, ``reactions-v.csv`` every reaction touching the
  compartment with its outcome per variant (copies, Human Database, PTRs)
* ``metabolite-maps.csv``  how each source metabolite maps per variant
* ``plans/<variant>.json``  the plan consumed by ``evaluate.py``
* ``provenance.json``      headline numbers (merged into ``summary.json`` by
  ``summarize.py``)

Usage, from the repo root (conda env thg_standalone):
    python publication/manuscript/draft-v8-results/membrane-remap/membrane_remap.py
"""

from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import remaplib as L  # noqa: E402

GENE = re.compile(r"ENSG\d+")
BLOCKED = L.ROOT / "runs/v8-rigs/compare/v8.json"


def rule_all(target):
    return lambda r, index: target


def make_rules(plan_by_new, b1_rx, b1_comp):
    def parent(rid):
        return L.copy_parent_compartment(rid, plan_by_new, b1_rx, b1_comp)

    def a_best(r, index):
        p = parent(r.id)
        if p in {"c", "e"}:
            return p
        if p:
            return "c"  # flagged: parent elsewhere
        return L.side_by_pools(r, index, "a")

    def v_parent(r, index):
        p = parent(r.id)
        if p and len(p) == 1:
            return p
        return "c"

    def a_parent(r, index):
        p = parent(r.id)
        if p and len(p) == 1:
            return p
        return L.side_by_pools(r, index, "a")

    return {
        "a_to_c": ("a", rule_all("c")),
        "a_to_e": ("a", rule_all("e")),
        "a_best": ("a", a_best),
        "a_parent": ("a", a_parent),
        "v_to_c": ("v", rule_all("c")),
        "v_parent": ("v", v_parent),
    }


def main():
    import cobra

    model = cobra.io.load_json_model(str(L.REF))
    hd_ids = set(L.load_json(L.HD_PLACEMENT)["added"])
    plan = L.jsonl(V := L.V8 / "generate-expansion-plan/attempt-0001/beta2-expansion-plan.jsonl")
    beta1 = L.load_json(L.V8 / "export-beta1/attempt-0001/thg-beta1-candidate.json")
    resolution = L.load_json(
        L.V8 / "resolve-compartment-evidence/attempt-0001/beta2-compartment-resolution-evidence.json"
    )
    rhea_tr = L.load_json(L.V8 / "add-rhea-transports/attempt-0001/rhea-placement.json")
    hd_place = L.load_json(L.HD_PLACEMENT)
    b1_comp = {m["id"]: m["compartment"] for m in beta1["metabolites"]}
    b1_rx = {r["id"]: r for r in beta1["reactions"]}
    symbol = {g["id"]: g.get("name") or g["id"] for g in beta1["genes"]}
    symbol.update({g.id: g.name or g.id for g in model.genes})
    plan_by_new = {r["new_reaction_id"]: r for r in plan if r.get("new_reaction_id")}
    blocked = set(
        {c.get("name") or c["id"]: c for c in L.load_json(BLOCKED)["checks"]}[
            "flux-consistency"
        ]["details"]["blocked"]
    )

    # Gene -> raw locations resolving to a compartment letter.
    gene_raw = defaultdict(lambda: defaultdict(set))  # gene -> letter -> {(raw, go, sl)}
    sl_of = {}
    for g, info in resolution["gene_locations"].items():
        for x in info["raw_locations"]:
            sl_of[(g, x["raw_location"])] = x.get("sl_id", "")
    for e in resolution["evidence"]:
        for letter in e.get("target_compartment_ids", []):
            gene_raw[e["gene_id"]][letter].add(
                (e["source"], e["raw_location"], e["go_id"], sl_of.get((e["gene_id"], e["raw_location"]), ""))
            )
    gene_locs = {g: v["locations"] for g, v in resolution["gene_locations"].items()}

    rules = make_rules(plan_by_new, b1_rx, b1_comp)
    plans = {}
    for name, (source, rule) in rules.items():
        plans[name] = L.plan_variant(model, source, rule, hd_ids)
        print(name, Counter(r["outcome"] for r in plans[name]["rows"]), flush=True)
    (L.HERE / "plans").mkdir(exist_ok=True)
    for name, p in plans.items():
        (L.HERE / f"plans/{name}.json").write_text(json.dumps(p) + "\n")

    out = {"sources": {
        "reference": str(L.REF.relative_to(L.ROOT)),
        "expansion_plan": str(V.relative_to(L.ROOT)),
        "beta1": "runs/v8-reference/artifacts/export-beta1/attempt-0001/thg-beta1-candidate.json",
        "resolution": "runs/v8-reference/artifacts/resolve-compartment-evidence/attempt-0001/beta2-compartment-resolution-evidence.json",
        "blocked_reference": str(BLOCKED.relative_to(L.ROOT)),
    }}
    out["evidence_sources_in_resolution"] = dict(Counter(e["source"] for e in resolution["evidence"]))
    out["go_terms"] = {"a": "GO:0005886 plasma membrane", "v": "GO:0031982 vesicle"}

    for source, variants in (("a", ["a_to_c", "a_to_e", "a_best", "a_parent"]), ("v", ["v_to_c", "v_parent"])):
        rows_by_var = {v: {r["reaction"]: r for r in plans[v]["rows"]} for v in variants}
        created = [r for r in plan if r.get("target_compartment") == source and r["action"] == "create"]
        retained = [r for r in plan if r.get("target_compartment") == source and r["action"] == "retain"]
        copy_rows = []
        drivers = Counter()
        by_parent = Counter()
        gene_counter = Counter()
        also_ce = Counter()
        for p in created:
            rid = p["new_reaction_id"]
            src = b1_rx[p["source_reaction"]]
            parent_c = "".join(sorted({b1_comp[m] for m in src["metabolites"]}))
            by_parent[parent_c] += 1
            genes = sorted(set(GENE.findall(p["gpr"])))
            loc_genes = [g for g in genes if source in gene_raw.get(g, {})]
            ev = sorted({x for g in loc_genes for x in gene_raw[g][source]})
            for x in {(x[0], x[1], x[2]) for x in ev}:
                drivers[x] += 1
            for g in loc_genes:
                gene_counter[g] += 1
            other_locs = sorted({loc for g in loc_genes for loc in gene_locs.get(g, [])})
            ce = {"Cytosol", "extracellular"} & set(other_locs)
            also_ce["+".join(sorted(ce)) or "neither"] += 1
            row = {
                "copy_id": rid,
                "flux_capable_reference": rid not in blocked,
                "parent_id": p["source_reaction"],
                "parent_name": src.get("name", ""),
                "parent_compartment": parent_c,
                "parent_subsystem": src.get("subsystem", ""),
                "parent_flux_capable_reference": p["source_reaction"] not in blocked,
                "gpr": p["gpr"],
                "located_genes": " ".join(loc_genes),
                "located_gene_symbols": " ".join(symbol.get(g, g) for g in loc_genes),
                "located_genes_other_locations": "; ".join(other_locs),
                "evidence_source": "; ".join(sorted({x[0] for x in ev})),
                "uniprot_locations": "; ".join(sorted({x[1] for x in ev})),
                "uniprot_sl_ids": " ".join(sorted({x[3] for x in ev if x[3]})),
                "go_terms": " ".join(sorted({x[2] for x in ev})),
            }
            for v in variants:
                vr = rows_by_var[v][rid]
                row[f"{v}_target"] = vr["target"]
                row[f"{v}_outcome"] = vr["outcome"]
                row[f"{v}_into"] = vr["into"]
                row[f"{v}_into_is_parent"] = vr["into"] == p["source_reaction"]
            copy_rows.append(row)
        copy_rows.sort(key=lambda r: r["copy_id"])
        with (L.HERE / f"copies-{source}.csv").open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(copy_rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(copy_rows)

        all_rows = []
        for rid, base in rows_by_var[variants[0]].items():
            row = {"reaction": rid, "origin": base["origin"],
                   "flux_capable_reference": rid not in blocked,
                   "name": model.reactions.get_by_id(rid).name,
                   "subsystem": model.reactions.get_by_id(rid).subsystem}
            for v in variants:
                vr = rows_by_var[v][rid]
                row[f"{v}_target"] = vr["target"]
                row[f"{v}_outcome"] = vr["outcome"]
                row[f"{v}_into"] = vr["into"]
            all_rows.append(row)
        with (L.HERE / f"reactions-{source}.csv").open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(all_rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(all_rows)

        outcome = {}
        for v in variants:
            per_origin = defaultdict(Counter)
            for r in plans[v]["rows"]:
                per_origin[r["origin"]][r["outcome"]] += 1
            merged_parent = sum(1 for c in copy_rows if c[f"{v}_into_is_parent"])
            maps = plans[v]["maps"]
            outcome[v] = {
                "by_origin": {k: dict(c) for k, c in per_origin.items()},
                "targets": dict(Counter(r["target"] for r in plans[v]["rows"])),
                "copies_merged_into_their_parent": merged_parent,
                "copies_by_parent_and_outcome": {
                    pc: dict(Counter(c[f"{v}_outcome"] for c in copy_rows if c["parent_compartment"] == pc))
                    for pc in sorted(by_parent)
                },
                "metabolite_maps": {
                    "pairs": len(maps),
                    "by_method": dict(Counter(m["method"] for m in maps)),
                    "name_mismatch_on_match": sum(1 for m in maps if m["name_matches"] is False),
                    "by_target_and_method": {
                        f"{t}:{k}": n for (t, k), n in Counter((m["target"], m["method"]) for m in maps).items()
                    },
                },
            }
        n_mets = sum(1 for m in model.metabolites if m.compartment == source)
        touching = [r for r in model.reactions if any(m.compartment == source for m in r.metabolites)]
        out[source] = {
            "metabolites": n_mets,
            "reactions_touching": len(touching),
            "reactions_touching_by_origin": dict(Counter(L.origin(r.id, hd_ids, r.boundary) for r in touching)),
            "flux_capable_touching_reference": sum(1 for r in touching if r.id not in blocked),
            "flux_capable_touching_by_origin": dict(Counter(L.origin(r.id, hd_ids, r.boundary) for r in touching if r.id not in blocked)),
            "reactions_only_in_compartment": sum(1 for r in touching if all(m.compartment == source for m in r.metabolites)),
            "plan_create": len(created),
            "plan_retain_equivalent": len(retained),
            "copies_flux_capable_reference": sum(c["flux_capable_reference"] for c in copy_rows),
            "copies_by_parent_compartment": dict(by_parent.most_common()),
            "copies_flux_capable_by_parent": dict(Counter(c["parent_compartment"] for c in copy_rows if c["flux_capable_reference"])),
            "copies_with_flux_capable_parent": sum(c["parent_flux_capable_reference"] for c in copy_rows),
            "drivers_source_location_go": [
                {"source": k[0], "location": k[1], "go": k[2], "copies": n} for k, n in drivers.most_common()
            ],
            "located_genes_driving_copies": len(gene_counter),
            "top_genes": [{"gene": g, "symbol": symbol.get(g, g), "copies": n} for g, n in gene_counter.most_common(20)],
            "located_genes_also_cytosol_or_extracellular": dict(also_ce),
            "copies_by_parent_subsystem": dict(Counter(c["parent_subsystem"] for c in copy_rows).most_common(15)),
            "variants": outcome,
        }

    # Human Database and Rhea transports that carry cell-membrane evidence.
    out["human_database_a"] = {
        "reactions_in_a": sum(1 for r in hd_ids if r.endswith("_a")),
        "records_membrane_a": dict(Counter(r["outcome"] for r in hd_place["per_record"] if r["membrane"] == "a")),
        "pools_created_in_a": dict(Counter(v["kind"] for v in hd_place["created_pools"].values() if v["compartment"] == "a")),
    }
    cm = [r for r in rhea_tr["per_record"] if "cell membrane" in r["membrane"].lower()]
    out["rhea_transports_cell_membrane_evidence"] = {
        "records": len(cm),
        "by_outcome": dict(Counter(r["outcome"] for r in cm)),
        "placed_reactions_by_sides": dict(Counter(r["reaction"].rsplit("_", 1)[-1] for r in cm if r["reaction"])),
        "rhea_transports_touching_a_in_reference": sum(
            1 for r in model.reactions if L.origin(r.id, hd_ids) == "rhea_transport"
            and any(m.compartment == "a" for m in r.metabolites)
        ),
    }
    (L.HERE / "provenance.json").write_text(json.dumps(out, indent=1) + "\n")

    with (L.HERE / "metabolite-maps.csv").open("w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["variant", "metabolite", "name", "target", "mapped_to", "method", "name_matches"])
        for v, p in plans.items():
            for m in sorted(p["maps"], key=lambda m: (m["metabolite"], m["target"])):
                w.writerow([v, m["metabolite"], m["name"], m["target"], m["mapped_to"], m["method"], m["name_matches"]])
    print(json.dumps({k: v for k, v in out.items() if k in ("a", "v")}, indent=1)[:5000])


if __name__ == "__main__":
    main()
