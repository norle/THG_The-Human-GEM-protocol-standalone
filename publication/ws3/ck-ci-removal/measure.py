"""Measure β2 copies with cytoskeleton/cilium kept, removed, or aliased to cytosol.

Reruns β2 location resolution and expansion planning (reuse_pools=True) on the
frozen inputs of the draft v3 replay (the run that carried the sGPR location
fix), with three compartment registries:

* ``current``  - ck and ci kept (v3); aliases cytoplasm->c, extracellular->e
* ``removed``  - ck and ci dropped from the registry and GO terms
* ``aliased``  - ck and ci dropped; GO:0005856 and GO:0005929 aliased to c

For each it writes copies proposed, copies retained after the expansion
energy gate, flux-capable copies per compartment and the genes whose
resolved location set differs from ``current``.

Usage: python publication/ws3/ck-ci-removal/measure.py RUN_DIR VARIANT OUT_DIR
"""

from __future__ import annotations

import collections
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, "src")
from runpy import run_path

run_path("publication/ws1/run_build.py")["pin_solver"]()

import cobra  # noqa: E402
from cobra.flux_analysis import find_blocked_reactions  # noqa: E402

from thg_protocol.curation.beta2 import (  # noqa: E402
    apply_expansion_plan,
    energy_gate_expansion,
    generate_expansion_plan,
    resolve_gpr_locations,
)
from thg_protocol.curation.go import resolve_go_compartment  # noqa: E402
from thg_protocol.workflow.beta2._stages import (  # noqa: E402
    _location_gpr,
    _target_names,
)
from thg_protocol.workflow.ids import DeterministicIdRegistry  # noqa: E402

BASE_ALIASES = {"GO:0005737": "c", "GO:0005576": "e"}
CK_CI_ALIASES = {"GO:0005856": "c", "GO:0005929": "c"}


def variant_registry(registry: dict, variant: str):
    compartments = dict(registry["compartments"])
    terms = dict(registry["compartment_go_terms"])
    aliases = dict(BASE_ALIASES)
    if variant in {"removed", "aliased"}:
        for key in ("ck", "ci"):
            compartments.pop(key, None)
            terms.pop(key, None)
    if variant == "aliased":
        aliases.update(CK_CI_ALIASES)
    return compartments, terms, aliases


def gene_locations(evidence: dict, graph: dict, compartments, terms, aliases):
    out = {}
    for gene, record in sorted(evidence["gene_locations"].items()):
        targets = set()
        for item in record.get("raw_locations", []):
            item = item if isinstance(item, dict) else {"raw_location": item}
            resolved = resolve_go_compartment(
                str(item.get("raw_location", item.get("location", ""))),
                str(item.get("go_id", "")) or None,
                graph,
                terms,
                compartments,
                aliases,
            )
            if resolved.get("status") == "resolved":
                targets.update(_target_names(resolved))
        out[gene] = sorted(targets)
    return out


def main(run_dir: str, variant: str, out_dir: str) -> None:
    artifacts = Path(run_dir) / "artifacts"

    def art(stage: str, name: str) -> Path:
        return artifacts / stage / "attempt-0001" / name

    registry = json.loads(
        art("normalize-compartments", "compartment-registry.json").read_text()
    )
    evidence = json.loads(
        art("collect-location-evidence", "beta2-location-evidence.json").read_text()
    )
    gprs = json.loads(art("resolve-gprs", "beta2-gprs.json").read_text())["records"]
    compartments, terms, aliases = variant_registry(registry, variant)
    locations = gene_locations(
        evidence, registry["go_graph"], compartments, terms, aliases
    )
    baseline = gene_locations(
        evidence, registry["go_graph"], *variant_registry(registry, "current")
    )
    changed = {
        gene: {"current": baseline[gene], variant: locations[gene]}
        for gene in locations
        if locations[gene] != baseline[gene]
    }
    rules = {}
    for reaction_id, record in sorted(gprs.items()):
        genes = [str(item) for item in record.get("genes", ())]
        result = resolve_gpr_locations(
            _location_gpr(str(record["gpr"]), record.get("candidate_sgpr"), genes),
            {gene: locations[gene] for gene in genes if gene in locations},
        )
        rules[reaction_id] = dict(result.rules)
    parent = cobra.io.load_json_model(
        str(art("resolve-gprs", "beta2-resolved-gprs-model.json"))
    )
    plans = generate_expansion_plan(
        parent,
        rules,
        registry=DeterministicIdRegistry(),
        compartments=compartments,
        reuse_pools=True,
    )
    creates = [plan for plan in plans if plan["action"] == "create"]
    by_compartment = {p["new_reaction_id"]: p["target_compartment"] for p in creates}
    print(variant, "creates", len(creates), flush=True)
    started = time.time()
    model, ledger = apply_expansion_plan(parent, plans)
    gate = energy_gate_expansion(model, ledger)
    rejected = sorted(gate["rejected"])
    retained = [
        rid
        for rid in by_compartment
        if rid not in rejected and rid in model.reactions
    ]
    print(variant, "gate", len(rejected), round(time.time() - started), "s", flush=True)
    blocked = set(
        find_blocked_reactions(
            model, reaction_list=model.reactions.get_by_any(retained), processes=1
        )
    )
    flux_capable = [rid for rid in retained if rid not in blocked]
    result = {
        "variant": variant,
        "compartments": sorted(compartments),
        "aliases": aliases,
        "creates": len(creates),
        "creates_by_compartment": dict(
            collections.Counter(by_compartment.values()).most_common()
        ),
        "gate_rejected": rejected,
        "retained": len(retained),
        "retained_by_compartment": dict(
            collections.Counter(by_compartment[r] for r in retained).most_common()
        ),
        "flux_capable": len(flux_capable),
        "flux_capable_by_compartment": dict(
            collections.Counter(by_compartment[r] for r in flux_capable).most_common()
        ),
        "flux_capable_ids": flux_capable,
        "genes_changed": changed,
    }
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    (Path(out_dir) / f"{variant}.json").write_text(
        json.dumps(result, indent=1, sort_keys=True)
    )
    print(variant, "retained", len(retained), "flux-capable", len(flux_capable))


if __name__ == "__main__":
    main(*sys.argv[1:4])
