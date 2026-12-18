"""Why the v8 reference has 491 reaction copies in compartment ``i``.

Counts reactions touching compartment ``i`` ("inner mitochondria") in
patched Human-GEM 2.1.1, THG-2023 and the THG builds, and traces the ``i``
copies of the v8 reference back to the expansion plan and the UniProt
location evidence that placed them.

Reads only archived files under ``runs/`` and ``models/``. Writes, next to
this script:

* ``summary.json``            all headline numbers
* ``model-counts.csv``        reactions touching ``i`` per model
* ``copies.csv``              one row per v8 ``i`` copy
* ``native-i-reactions.csv``  the Human-GEM reactions that touch ``i``
* ``genes.csv``               genes whose UniProt location sends them to ``i``
* ``mito-location-resolution.csv`` how every UniProt mitochondrial location
  resolved to a compartment

Usage, from the repo root (conda env thg_standalone):
    python publication/manuscript/draft-v8-results/inner-mitochondria/inner_mitochondria.py
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
RUNS = ROOT / "runs"
V8 = RUNS / "v8-reference/artifacts"
HUMAN_GEM = RUNS / "human211-patched/Human_211_patched.xml"
THG2023 = ROOT / "models/THG-2023-02-25.xml"
BUILDS = {
    "draft-v4": RUNS / "draft-v4-reference",
    "draft-v5": RUNS / "draft-v5-reference",
    "draft-v6": RUNS / "draft-v6-reference",
    "draft-v7": RUNS / "draft-v7-reference",
    "release": RUNS / "release-reference",
    "v8": RUNS / "v8-reference",
}
REF = "artifacts/export-reference/attempt-0001/thg-reference.json"
PLAN = "artifacts/generate-expansion-plan/attempt-0001/beta2-expansion-plan.jsonl"
BLOCKED = RUNS / "v8-rigs/compare/v8.json"
PTR_CEILING = RUNS / "v8-rigs/analyses/ptr-ceiling.json"
COPY = re.compile(r"^THG_mar\d+_([a-z]+)_[0-9a-f]+$")
GENE = re.compile(r"ENSG\d+")


def rel(path: Path) -> str:
    return str(path.relative_to(ROOT))


def load(path: Path):
    return json.loads(path.read_text())


def jsonl(path: Path):
    with path.open() as stream:
        return [json.loads(line) for line in stream if line.strip()]


# ---------------------------------------------------------------- SBML input
def sbml_reactions(path: Path) -> tuple[dict, dict]:
    """Return {species: compartment} and {reaction: {species: coef}} from SBML.

    A plain parser: the two files are large and only stoichiometry, gene
    rules and names are needed.
    """
    import xml.etree.ElementTree as ET

    ns = {
        "s": "http://www.sbml.org/sbml/level3/version1/core",
        "fbc": "http://www.sbml.org/sbml/level3/version1/fbc/version2",
        "groups": "http://www.sbml.org/sbml/level3/version1/groups/version1",
    }
    root = ET.parse(path).getroot()
    model = root.find("s:model", ns)
    comp = {
        sp.get("id"): sp.get("compartment")
        for sp in model.find("s:listOfSpecies", ns)
    }
    reactions: dict[str, dict] = {}
    for rx in model.find("s:listOfReactions", ns):
        stoich: dict[str, float] = {}
        for tag, sign in (("listOfReactants", -1), ("listOfProducts", 1)):
            lst = rx.find(f"s:{tag}", ns)
            if lst is None:
                continue
            for ref in lst:
                stoich[ref.get("species")] = sign * float(
                    ref.get("stoichiometry", 1)
                )
        genes = sorted(
            {
                g.get(f"{{{ns['fbc']}}}geneProduct")
                for g in rx.iter(f"{{{ns['fbc']}}}geneProductRef")
            }
        )
        reactions[rx.get("id")] = {
            "name": rx.get("name", ""),
            "metabolites": stoich,
            "genes": genes,
            "subsystem": "",
        }
    groups = model.find("groups:listOfGroups", ns)
    if groups is not None:
        for group in groups:
            name = group.get(f"{{{ns['groups']}}}name") or group.get("name") or ""
            members = group.find("groups:listOfMembers", ns)
            for member in members if members is not None else []:
                rid = member.get(f"{{{ns['groups']}}}idRef")
                if rid in reactions:
                    reactions[rid]["subsystem"] = name
    return comp, reactions


def classify_sbml(path: Path) -> dict:
    comp, reactions = sbml_reactions(path)
    i_mets = sorted(s for s, c in comp.items() if c == "i")
    rows = []
    for rid, rx in reactions.items():
        comps = {comp[s] for s in rx["metabolites"]}
        if "i" not in comps:
            continue
        rows.append(
            {
                "id": rid[2:] if rid.startswith("R_") else rid,
                "name": rx["name"],
                "subsystem": rx["subsystem"],
                "compartments": "".join(sorted(comps)),
                "kind": "internal-i" if comps == {"i"} else "transport",
                "genes": " ".join(g[2:] if g.startswith("G_") else g for g in rx["genes"]),
                "equation": equation(
                    {
                        (s[2:] if s.startswith("M_") else s): v
                        for s, v in rx["metabolites"].items()
                    }
                ),
            }
        )
    return {
        "reactions": len(reactions),
        "i_metabolites": [s[2:] if s.startswith("M_") else s for s in i_mets],
        "rows": rows,
    }


def equation(stoich: dict) -> str:
    left = [f"{-v:g} {k}" for k, v in stoich.items() if v < 0]
    right = [f"{v:g} {k}" for k, v in stoich.items() if v > 0]
    return " + ".join(left) + " => " + " + ".join(right)


# ---------------------------------------------------------- THG JSON models
def classify_json(model: dict) -> dict:
    comp = {m["id"]: m["compartment"] for m in model["metabolites"]}
    counts: Counter[str] = Counter()
    other_by_comp: Counter[str] = Counter()
    for rx in model["reactions"]:
        comps = {comp[m] for m in rx["metabolites"]}
        if "i" not in comps:
            continue
        hit = COPY.match(rx["id"])
        if hit and hit.group(1) == "i":
            counts["i_copies"] += 1
        elif rx["id"].startswith("MAR"):
            counts["native_" + ("internal" if comps == {"i"} else "transport")] += 1
        else:
            counts["other_" + ("internal" if comps == {"i"} else "transport")] += 1
            other_by_comp["".join(sorted(comps))] += 1
    copies_all = sum(1 for rx in model["reactions"] if COPY.match(rx["id"]))
    return {
        "reactions": len(model["reactions"]),
        "i_metabolites": sum(1 for c in comp.values() if c == "i"),
        "all_copies": copies_all,
        **counts,
        "other_by_compartments": dict(other_by_comp),
    }


def plan_i(path: Path) -> dict:
    if not path.exists():
        return {}
    rows = jsonl(path)
    i_rows = [r for r in rows if r.get("target_compartment") == "i"]
    return {
        "plan_rows_i": len(i_rows),
        "plan_create_i": sum(r["action"] == "create" for r in i_rows),
        "plan_retain_i_equivalent": sum(r["action"] == "retain" for r in i_rows),
        "plan_create_all": sum(r["action"] == "create" for r in rows),
    }


def parent_compartments(source: dict, comp: dict) -> str:
    return "".join(sorted({comp[m] for m in source["metabolites"]}))


def loop_test(ref_path: Path, blocked_ref: set) -> dict:
    """FVA on the reactions that lie entirely in ``i``, with free exchange of
    the two native ``i`` pools (H+, Pi), the only ``i`` pools that any
    reaction links to another compartment. This is a relaxation of the full
    model, so a reaction that cannot carry loopless flux here cannot carry
    loopless flux in the reference either."""
    import cobra
    from cobra.flux_analysis import flux_variability_analysis as fva

    model = cobra.io.load_json_model(str(ref_path))
    inside = [r for r in model.reactions if all(m.compartment == "i" for m in r.metabolites)]
    sub = cobra.Model("i-subnetwork")
    sub.add_reactions([r.copy() for r in inside])
    for mid in ("MAM02039i", "MAM02751i"):
        if mid in sub.metabolites:
            sub.add_boundary(sub.metabolites.get_by_id(mid), type="sink", lb=-1000, ub=1000)
    try:
        sub.solver = "gurobi"
    except Exception:  # noqa: BLE001 - fall back to the default solver
        pass
    ids = [r.id for r in inside]
    free = fva(sub, ids, fraction_of_optimum=0)
    capable = sorted(
        free.index[(free.minimum.abs() > 1e-6) | (free.maximum.abs() > 1e-6)]
    )
    loopless = fva(sub, capable, fraction_of_optimum=0, loopless="cycleFreeFlux") if capable else None
    loopless_capable = (
        sorted(
            loopless.index[
                (loopless.minimum.abs() > 1e-6) | (loopless.maximum.abs() > 1e-6)
            ]
        )
        if loopless is not None
        else []
    )
    ref_capable = {r.id for r in inside if r.id not in blocked_ref}
    return {
        "reactions_entirely_in_i": len(inside),
        "flux_capable_in_subnetwork": len(capable),
        "same_set_as_reference_flux_consistency": set(capable) == ref_capable,
        "loopless_flux_capable": loopless_capable,
        "solver": sub.solver.interface.__name__,
    }


def main() -> int:
    summary: dict = {"sources": {}}

    # 1. Model counts -----------------------------------------------------
    hg = classify_sbml(HUMAN_GEM)
    thg23 = classify_sbml(THG2023)
    summary["sources"]["human_gem"] = rel(HUMAN_GEM)
    summary["sources"]["thg2023"] = rel(THG2023)

    def sbml_counts(res):
        kinds = Counter(r["kind"] for r in res["rows"])
        return {
            "reactions": res["reactions"],
            "i_metabolites": len(res["i_metabolites"]),
            "i_metabolite_ids": res["i_metabolites"],
            "reactions_touching_i": len(res["rows"]),
            "internal_i": kinds["internal-i"],
            "transport_touching_i": kinds["transport"],
            "by_compartments": dict(Counter(r["compartments"] for r in res["rows"])),
            "by_subsystem": dict(
                Counter(r["subsystem"] for r in res["rows"]).most_common()
            ),
        }

    counts = {
        "Human-GEM 2.1.1 patched": sbml_counts(hg),
        "THG-2023": sbml_counts(thg23),
    }
    builds = {}
    for name, folder in BUILDS.items():
        path = folder / REF
        if not path.exists():
            continue
        builds[name] = {**classify_json(load(path)), **plan_i(folder / PLAN)}
        summary["sources"][f"build_{name}"] = rel(path)
    counts.update({f"THG {k}": v for k, v in builds.items()})
    summary["model_counts"] = counts

    with (HERE / "model-counts.csv").open("w", newline="") as stream:
        w = csv.writer(stream, lineterminator="\n")
        w.writerow(
            [
                "Model",
                "Reactions",
                "i metabolites",
                "Native reactions touching i (all transmembrane)",
                "Native reactions entirely in i",
                "i copies (THG_mar..._i_)",
                "Other added reactions touching i",
                "All beta2 copies",
            ]
        )
        for name, c in counts.items():
            if "reactions_touching_i" in c:
                native, internal, copies, other, allc = (
                    c["transport_touching_i"],
                    c["internal_i"],
                    0,
                    0,
                    "",
                )
            else:
                native = c.get("native_transport", 0)
                internal = c.get("native_internal", 0)
                copies = c.get("i_copies", 0)
                other = c.get("other_internal", 0) + c.get("other_transport", 0)
                allc = c["all_copies"]
            w.writerow(
                [name, c["reactions"], c["i_metabolites"], native, internal, copies, other, allc]
            )

    with (HERE / "native-i-reactions.csv").open("w", newline="") as stream:
        w = csv.DictWriter(
            stream,
            fieldnames=["id", "name", "subsystem", "compartments", "kind", "genes", "equation"],
            lineterminator="\n",
        )
        w.writeheader()
        w.writerows(sorted(hg["rows"], key=lambda r: r["id"]))

    # 2. Provenance of the v8 copies -------------------------------------
    ref_path = V8 / "export-reference/attempt-0001/thg-reference.json"
    ref = load(ref_path)
    beta1 = load(V8 / "export-beta1/attempt-0001/thg-beta1-candidate.json")
    plan = jsonl(V8 / "generate-expansion-plan/attempt-0001/beta2-expansion-plan.jsonl")
    resolution = load(
        V8
        / "resolve-compartment-evidence/attempt-0001/"
        "beta2-compartment-resolution-evidence.json"
    )
    registry = load(V8 / "normalize-compartments/attempt-0001/compartment-registry.json")
    for key, path in {
        "reference": ref_path,
        "beta1": V8 / "export-beta1/attempt-0001/thg-beta1-candidate.json",
        "plan": V8 / "generate-expansion-plan/attempt-0001/beta2-expansion-plan.jsonl",
        "resolution": V8
        / "resolve-compartment-evidence/attempt-0001/"
        "beta2-compartment-resolution-evidence.json",
        "registry": V8 / "normalize-compartments/attempt-0001/compartment-registry.json",
        "blocked": BLOCKED,
        "ptr_ceiling": PTR_CEILING,
    }.items():
        summary["sources"][key] = rel(path)
    summary["compartment_go_terms"] = registry["compartment_go_terms"]
    summary["compartment_go_aliases"] = registry["compartment_go_aliases"]

    b1_comp = {m["id"]: m["compartment"] for m in beta1["metabolites"]}
    b1_rx = {r["id"]: r for r in beta1["reactions"]}
    ref_comp = {m["id"]: m["compartment"] for m in ref["metabolites"]}
    ref_rx = {r["id"]: r for r in ref["reactions"]}
    symbol = {g["id"]: g.get("name") or g["id"] for g in beta1["genes"]}
    symbol.update({g["id"]: g.get("name") or g["id"] for g in ref["genes"]})

    # UniProt mitochondrial locations and the compartment they resolved to.
    mito = Counter()
    mito_genes: dict[tuple, set] = defaultdict(set)
    for e in resolution["evidence"]:
        if "itochond" not in e["raw_location"]:
            continue
        key = (
            e["source"],
            e["raw_location"],
            e["go_id"],
            "".join(e.get("target_compartment_ids", [])),
            e["status"],
        )
        mito[key] += 1
        mito_genes[key].add(e["gene_id"])
    with (HERE / "mito-location-resolution.csv").open("w", newline="") as stream:
        w = csv.writer(stream, lineterminator="\n")
        w.writerow(
            ["Source", "UniProt location", "GO term", "Resolved compartment", "Status",
             "Evidence records", "Genes"]
        )
        for key, n in mito.most_common():
            w.writerow([*key, n, len(mito_genes[key])])
    summary["mito_location_resolution"] = [
        {
            "source": k[0],
            "raw_location": k[1],
            "go_id": k[2],
            "compartment": k[3],
            "records": n,
            "genes": len(mito_genes[k]),
        }
        for k, n in mito.most_common()
    ]
    drivers = Counter(
        (e["source"], e["raw_location"], e["go_id"])
        for e in resolution["evidence"]
        if "i" in e.get("target_compartment_ids", [])
    )
    summary["i_drivers"] = [
        {"source": k[0], "raw_location": k[1], "go_id": k[2], "records": n}
        for k, n in drivers.items()
    ]

    gene_locs = {
        g: v["locations"] for g, v in resolution["gene_locations"].items()
    }
    i_genes = sorted(g for g, locs in gene_locs.items() if "inner mitochondria" in locs)

    # Plan rows for i, and the m rows for the same source reaction.
    plan_by_source: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for r in plan:
        if r.get("target_compartment"):
            plan_by_source[r["source_reaction"]][r["target_compartment"]].append(r)
    i_plan = [r for r in plan if r.get("target_compartment") == "i"]
    created = [r for r in i_plan if r["action"] == "create"]

    blocked_ref = set(
        {c.get("name") or c["id"]: c for c in load(BLOCKED)["checks"]}[
            "flux-consistency"
        ]["details"]["blocked"]
    )
    ptr = load(PTR_CEILING)["source"]["by_kind"]["copy:i"]
    summary["flux"] = {
        "s12_rhea_augmented_model": ptr,
        "reference_blocked_list_size": len(blocked_ref),
    }

    # Pools: which i metabolites are linked to another compartment.
    met_rxns: dict[str, list[str]] = defaultdict(list)
    for rx in ref["reactions"]:
        for m in rx["metabolites"]:
            met_rxns[m].append(rx["id"])
    i_mets = [m for m, c in ref_comp.items() if c == "i"]
    linked = {
        m
        for m in i_mets
        for rid in met_rxns[m]
        if {ref_comp[x] for x in ref_rx[rid]["metabolites"]} != {"i"}
    }
    transports_i_pools = sorted(
        {
            rid
            for m in i_mets
            if m.startswith("THG_")
            for rid in met_rxns[m]
            if {ref_comp[x] for x in ref_rx[rid]["metabolites"]} != {"i"}
        }
    )
    summary["i_pools"] = {
        "i_metabolites_reference": len(i_mets),
        "native_i_metabolites": sorted(m for m in i_mets if not m.startswith("THG_")),
        "new_i_pools": sum(m.startswith("THG_") for m in i_mets),
        "pools_linked_to_other_compartment": len(linked),
        "new_pools_linked": sum(m.startswith("THG_") for m in linked),
        "reactions_linking_new_i_pools": transports_i_pools,
    }

    copy_rows = []
    by_gene: Counter[str] = Counter()
    by_parent: Counter[str] = Counter()
    by_subsystem: Counter[str] = Counter()
    by_subsystem_capable: Counter[str] = Counter()
    gene_loc_class: Counter[str] = Counter()
    m_twin: Counter[str] = Counter()
    native_h = Counter()
    for r in created:
        rid = r["new_reaction_id"]
        source = b1_rx[r["source_reaction"]]
        parent = parent_compartments(source, b1_comp)
        genes = GENE.findall(r["gpr"])
        in_ref = rid in ref_rx
        capable = in_ref and rid not in blocked_ref
        locs = sorted({loc for g in genes for loc in gene_locs.get(g, [])})
        only_i = all(gene_locs.get(g, []) == ["inner mitochondria"] for g in genes)
        twin = plan_by_source[r["source_reaction"]].get("m", [])
        if parent == "m":
            twin_kind = "parent-is-matrix"
        elif twin:
            twin_kind = "matrix-copy-also-planned"
        else:
            twin_kind = "no-matrix-version"
        m_twin[twin_kind] += 1
        gene_loc_class["only-inner-membrane" if only_i else "also-other-locations"] += 1
        reused = sorted(r.get("reused_pools", {}).values())
        uses_native = sorted(
            m for m in (ref_rx[rid]["metabolites"] if in_ref else {}) if not m.startswith("THG_")
        )
        native_h[bool(uses_native)] += 1
        for g in genes:
            by_gene[g] += 1
        by_parent[parent] += 1
        sub = source.get("subsystem") or ""
        by_subsystem[sub] += 1
        if capable:
            by_subsystem_capable[sub] += 1
        copy_rows.append(
            {
                "copy_id": rid,
                "in_reference": in_ref,
                "flux_capable_reference": capable,
                "parent_id": r["source_reaction"],
                "parent_name": source.get("name", ""),
                "parent_compartments": parent,
                "parent_subsystem": sub,
                "gpr": r["gpr"],
                "gene_symbols": " ".join(symbol.get(g, g) for g in genes),
                "gene_locations": "; ".join(locs),
                "genes_only_inner_membrane": only_i,
                "matrix_version": twin_kind,
                "native_i_metabolites_used": " ".join(uses_native),
                "evidence_id": r["evidence_id"],
                "uniprot_location": "Mitochondrion inner membrane (SL-0168, GO:0005743)",
            }
        )
    with (HERE / "copies.csv").open("w", newline="") as stream:
        w = csv.DictWriter(stream, fieldnames=list(copy_rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(sorted(copy_rows, key=lambda r: r["parent_id"]))

    ref_copies = [rid for rid in ref_rx if (h := COPY.match(rid)) and h.group(1) == "i"]
    capable_ids = [r["copy_id"] for r in copy_rows if r["flux_capable_reference"]]
    capable_with_native = sum(
        1 for r in copy_rows if r["flux_capable_reference"] and r["native_i_metabolites_used"]
    )

    # Gene table.
    gene_rows = []
    gene_capable = Counter(
        g for r in copy_rows if r["flux_capable_reference"] for g in GENE.findall(r["gpr"])
    )
    for g in i_genes:
        raw = sorted(
            {
                x["raw_location"]
                for x in resolution["gene_locations"][g]["raw_locations"]
            }
        )
        gene_rows.append(
            {
                "gene": g,
                "symbol": symbol.get(g, ""),
                "i_copies": by_gene.get(g, 0),
                "flux_capable_i_copies": gene_capable.get(g, 0),
                "resolved_locations": "; ".join(gene_locs[g]),
                "uniprot_locations": "; ".join(raw),
            }
        )
    gene_rows.sort(key=lambda r: (-r["i_copies"], r["symbol"]))
    with (HERE / "genes.csv").open("w", newline="") as stream:
        w = csv.DictWriter(stream, fieldnames=list(gene_rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(gene_rows)

    # Counterfactual: GO:0005743 resolving to m instead of i.
    counter = Counter()
    for r in copy_rows:
        if r["matrix_version"] in {"parent-is-matrix", "matrix-copy-also-planned"}:
            counter["absorbed_by_existing_or_planned_m"] += 1
        else:
            counter["would_become_new_m_copy"] += 1

    summary["v8_copies"] = {
        "plan_rows_target_i": len(i_plan),
        "plan_create_i": len(created),
        "plan_retain_i_equivalent_to_other_i_copy": len(i_plan) - len(created),
        "reference_i_copies": len(ref_copies),
        "flux_capable_reference": len(capable_ids),
        "flux_capable_ids": capable_ids,
        "flux_capable_using_native_i_metabolite": capable_with_native,
        "copies_using_native_i_metabolite": native_h[True],
        "genes_resolved_to_i": len(i_genes),
        "genes_driving_copies": sum(1 for g in by_gene if by_gene[g]),
        "genes_only_inner_membrane_vs_other": dict(gene_loc_class),
        "by_parent_compartments": dict(by_parent.most_common()),
        "matrix_version": dict(m_twin),
        "counterfactual_go0005743_to_m": dict(counter),
        "by_subsystem": dict(by_subsystem.most_common()),
        "flux_capable_by_subsystem": dict(by_subsystem_capable.most_common()),
        "top_genes": [
            {"gene": g, "symbol": symbol.get(g, g), "copies": n}
            for g, n in by_gene.most_common(30)
        ],
    }

    # 3. Native i reactions in the reference: still present, which subsystems.
    native_ref = [
        rid
        for rid, rx in ref_rx.items()
        if rid.startswith("MAR") and any(ref_comp[m] == "i" for m in rx["metabolites"])
    ]
    summary["native_i_reactions"] = {
        "human_gem": len(hg["rows"]),
        "human_gem_ids": sorted(r["id"] for r in hg["rows"]),
        "reference": len(native_ref),
        "reference_flux_capable": sum(1 for rid in native_ref if rid not in blocked_ref),
        "missing_in_reference": sorted(
            {r["id"] for r in hg["rows"]} - set(native_ref)
        ),
    }

    # Copies attributable to gene groups (a copy counts once per group).
    groups = {
        "mitochondrial beta-oxidation / carnitine shuttle "
        "(HADHA, HADHB, ACADVL, ACAD9, CPT2, CRAT)": {
            "HADHA", "HADHB", "ACADVL", "ACAD9", "CPT2", "CRAT"},
        "cytochromes P450 (CYP1A1, CYP2E1, CYP2U1, CYP27A1, CYP11A1, CYP11B1, "
        "CYP11B2)": {
            "CYP1A1", "CYP2E1", "CYP2U1", "CYP27A1", "CYP11A1", "CYP11B1",
            "CYP11B2"},
        "THEM4 (acyl-CoA thioesterase)": {"THEM4"},
        "HIGD2A (Human-GEM GPR of HACD dehydratases)": {"HIGD2A"},
    }
    covered = set()
    group_counts = {}
    for name, members in groups.items():
        ids = {
            r["copy_id"] for r in copy_rows if members & set(r["gene_symbols"].split())
        }
        group_counts[name] = len(ids)
        covered |= ids
    group_counts["all of the above"] = len(covered)
    summary["v8_copies"]["copies_by_gene_group"] = group_counts

    # Other reactions entirely in i: Human Database (Rhea) enzymes placed by
    # the same UniProt evidence.
    hd_i = sorted(
        rid
        for rid, rx in ref_rx.items()
        if not COPY.match(rid)
        and not rid.startswith("MAR")
        and all(ref_comp[m] == "i" for m in rx["metabolites"])
    )
    summary["human_database_i_reactions"] = {
        "count": len(hd_i),
        "flux_capable": sum(1 for rid in hd_i if rid not in blocked_ref),
        "ids": hd_i,
    }
    summary["loop_test"] = loop_test(ref_path, blocked_ref)

    (HERE / "summary.json").write_text(json.dumps(summary, indent=1, sort_keys=False) + "\n")
    print(json.dumps({k: v for k, v in summary.items() if k != "sources"}, indent=1)[:6000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
