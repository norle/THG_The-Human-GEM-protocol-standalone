"""Paired pool-reuse experiment on the frozen corrected reference inputs."""

import json
from pathlib import Path
from runpy import run_path

import cobra
from cobra.flux_analysis import find_blocked_reactions

from thg_protocol.analysis.leakage import energy_generating_cycles
from thg_protocol.curation.beta2 import apply_expansion_plan
from thg_protocol.gapfill.core import _add_candidate
from thg_protocol.gapfill.ptr import (
    ComponentCoverage,
    compute_coverage,
    generate_ptr_candidates,
    network_components,
    run_sink_milp,
    select_connectors,
)
from thg_protocol.runtime.hashing import sha256_file

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "runs/draft-v2-reference-replay"
OUT = ROOT / "runs/draft-v2-pool-reuse"
PUB = ROOT / "publication/manuscript/draft-v2-results/pool-reuse"


def save(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


def match(source, compartment, metabolites):
    # Human-GEM's compartment suffix leaves the curated MAM pool identity intact.
    stem = source.id.removesuffix(source.compartment)
    if not (stem.startswith("MAM") and stem[3:].isdigit() and stem != source.id):
        return None
    target = metabolites.get(stem + compartment)
    if target is None or target.compartment != compartment:
        return None
    if not source.formula or source.charge is None or not source.name:
        return None
    if (source.name, source.formula, source.charge) != (
        target.name,
        target.formula,
        target.charge,
    ):
        return None
    structure = source.annotation.get("inchi")
    if not isinstance(structure, str) or not structure.startswith("InChI=1S/"):
        return None
    if structure != target.annotation.get("inchi"):
        return None
    for namespace in ("chebi", "kegg.compound", "metanetx.chemical"):
        left, right = source.annotation.get(namespace), target.annotation.get(namespace)
        if left and right and left != right:
            return None
    return target.id


def signature(stoich, bounds):
    return tuple(sorted(stoich.items())), tuple(bounds)


def main():
    run_path(str(ROOT / "publication/ws1/run_build.py"))["pin_solver"]()
    steps = json.loads((RUN / "manifest.json").read_text())["steps"]
    PUB.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    hashes = {}

    def artifact(stage, role):
        record = next(o for o in steps[stage]["outputs"] if o["role"] == role)
        path = RUN / record["path"]
        assert sha256_file(path) == record["sha256"]
        hashes[record["path"]] = record["sha256"]
        return path

    parent = cobra.io.load_json_model(str(artifact("resolve-gprs", "model")))
    plans = [
        json.loads(line)
        for line in artifact("generate-expansion-plan", "plan").read_text().splitlines()
    ]
    saved = cobra.io.load_json_model(str(artifact("load-gapfill-source", "model")))
    original, _ = apply_expansion_plan(parent, plans)

    def reactions(model):
        return {
            r.id: signature({m.id: v for m, v in r.metabolites.items()}, r.bounds)
            for r in model.reactions
        }

    assert reactions(original) == reactions(saved)
    del original, saved
    metabolites = {m.id: m for m in parent.metabolites}
    existing = {v: k for k, v in reactions(parent).items()}
    aliases, duplicates, ids = {}, {}, set()
    for plan in plans:
        if plan["action"] != "create":
            continue
        rid = plan["new_reaction_id"]
        ids.add(rid)
        mapping = plan["metabolite_ids"]
        for mid, generated in list(mapping.items()):
            native = match(metabolites[mid], plan["target_compartment"], metabolites)
            if native:
                assert aliases.setdefault(generated, native) == native
                mapping[mid] = native
        assert len(set(mapping.values())) == len(mapping)
        parent_rxn = parent.reactions.get_by_id(plan["reaction_id"])
        key = signature(
            {mapping[m.id]: v for m, v in parent_rxn.metabolites.items()},
            plan["bounds"],
        )
        if key in existing:
            duplicates[rid] = existing[key]
            plan["action"] = "retain"
        else:
            existing[key] = rid
    model, _ = apply_expansion_plan(parent, plans)
    del parent
    assert len(ids) == 2140
    check = json.loads(artifact("validate-gapfill", "validation").read_text())
    parameters = json.loads(artifact("generate-gapfill-plan", "report").read_text())[
        "parameters"
    ]
    retained = sorted(ids - duplicates.keys())
    summary = {
        "baseline": {
            stage: sorted(ids - set(check[stage]["blocked_reactions"]))
            for stage in ("before", "after")
        },
        "source_sha256": hashes,
        "reused_pool_ids": aliases,
        "equivalent_reactions": duplicates,
        "copies": len(retained),
        "gapfill_parameters": parameters,
    }
    assert [len(v) for v in summary["baseline"].values()] == [4, 9]
    save(PUB / "comparison.json", summary)

    def measure(model, stage):
        blocked = find_blocked_reactions(
            model, reaction_list=model.reactions.get_by_any(retained), processes=1
        )
        summary[stage] = sorted(set(retained) - set(blocked))
        audit = energy_generating_cycles(model)
        save(PUB / (stage + "-energy.json"), audit)
        save(PUB / "comparison.json", summary)
        print(
            stage,
            len(summary[stage]),
            "flux-capable copies;",
            len(audit["cycles"]),
            "energy cycles",
            flush=True,
        )

    cobra.io.save_json_model(model, str(OUT / "beta2.json"))
    measure(model, "before")
    components = network_components(model)
    candidates = generate_ptr_candidates(
        model,
        parameters["allowed_connections"],
        parameters["candidate_types"],
        components,
        excluded_metabolites=parameters["excluded_metabolites"],
    )
    connectors = select_connectors(candidates)
    print("Gapfill coverage", len(candidates), "candidates", flush=True)
    # Coverage dominates runtime. Reuse completed components only for this exact input.
    checkpoint = OUT / ("coverage-" + sha256_file(OUT / "beta2.json") + ".jsonl")
    completed = {}
    if checkpoint.exists():
        for line in checkpoint.read_text().splitlines():
            entry = ComponentCoverage(**json.loads(line))
            completed[entry.component] = entry

    def record(entry):
        with checkpoint.open("a") as handle:
            handle.write(json.dumps(entry.to_dict()) + "\n")

    with model:
        for c in connectors:
            _add_candidate(model, c.as_gapfill_candidate(phase=2))
        coverage = compute_coverage(
            model,
            candidates,
            components,
            workers=8,
            done=completed,
            on_component=record,
            min_component_size=parameters["min_component_size"],
        )
    result = run_sink_milp(
        model,
        parameters,
        candidates=candidates,
        connectors=connectors,
        coverage=coverage,
    )
    if result.status == "failed":
        raise RuntimeError(result.failure)
    final = OUT / "gapfilled.json"
    cobra.io.save_json_model(result.model, str(final))
    summary.update(
        selected=result.selected,
        gapfill_status=result.status,
        final_sha256=sha256_file(final),
    )
    save(PUB / "energy-gate.json", result.solver["energy_cycle_gate"])
    measure(cobra.io.load_json_model(str(final)), "after")


if __name__ == "__main__":
    main()
