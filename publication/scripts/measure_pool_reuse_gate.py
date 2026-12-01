"""Pool reuse with the copy-level energy gate, on the frozen corrected reference inputs.

Uses the library implementation (``reuse_pools`` and ``energy_gate_expansion``), so the
result is what the registered workflow produces. The isolated-pool arm must reproduce the
archived expansion plan before anything else is measured.
"""

import json
from pathlib import Path
from runpy import run_path

import cobra
from cobra.flux_analysis import find_blocked_reactions

from thg_protocol.analysis.leakage import energy_generating_cycles
from thg_protocol.curation.beta2 import (
    apply_expansion_plan,
    energy_gate_expansion,
    generate_expansion_plan,
)
from thg_protocol.workflow.ids import DeterministicIdRegistry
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
OUT = ROOT / "runs/draft-v2-pool-reuse-gated"
PUB = ROOT / "publication/manuscript/draft-v2-results/pool-reuse-gated"


def save(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


def save(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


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
    registry = json.loads(artifact("normalize-compartments", "registry").read_text())
    registry = registry.get("compartments", registry)
    raw = json.loads(artifact("infer-complex-and-isoenzyme-locations", "locations").read_text())["rules"]
    rules = {k: (v.get("rules", {}) if isinstance(v, dict) else v) for k, v in raw.items()}
    archived = [
        json.loads(line)
        for line in artifact("generate-expansion-plan", "plan").read_text().splitlines()
    ]

    def plan(reuse):
        return generate_expansion_plan(
            parent, rules, registry=DeterministicIdRegistry(), compartments=registry, reuse_pools=reuse
        )

    isolated = plan(False)
    strip = lambda items: [{k: v for k, v in i.items() if k != "reused_pools"} for i in items]
    assert strip(isolated) == archived, "isolated arm does not reproduce the archived plan"
    plans = plan(True)
    created = [p for p in plans if p["action"] == "create"]
    summary = {
        "source_sha256": hashes,
        "isolated_copies": sum(p["action"] == "create" for p in isolated),
        "copies_proposed": len(created),
        "copies_with_reused_pool": sum(bool(p["reused_pools"]) for p in created),
        "pool_substitutions": sum(len(p["reused_pools"]) for p in created),
        "equivalent_existing": sum(
            p["action"] == "retain" and p.get("reason") == "equivalent-existing-reaction"
            for p in plans
        ),
    }
    parameters = json.loads(artifact("generate-gapfill-plan", "report").read_text())[
        "parameters"
    ]
    model, ledger = apply_expansion_plan(parent, plans)
    ids = {item["object_id"] for item in ledger if item["status"] == "applied"}
    summary["copies_applied"] = len(ids)
    gate = energy_gate_expansion(model, ledger)
    save(PUB / "expansion-energy-gate.json", gate)
    rejected = sorted(gate["rejected"])
    retained = sorted(ids - set(rejected))
    summary.update(
        gate_status=gate["status"],
        gate_rounds=gate["rounds"],
        copies_rejected_by_gate=rejected,
        copies_retained=len(retained),
    )
    save(PUB / "comparison.json", summary)
    print(json.dumps({k: v for k, v in summary.items() if k != "source_sha256"}, indent=1), flush=True)

    def measure(model, stage):
        blocked = find_blocked_reactions(
            model, reaction_list=model.reactions.get_by_any(retained), processes=1
        )
        summary[stage] = sorted(set(retained) - set(blocked))
        audit = energy_generating_cycles(model)
        save(PUB / (stage + "-energy.json"), audit)
        summary[stage + "_positive_energy_targets"] = sorted(audit["cycles"])
        save(PUB / "comparison.json", summary)
        print(stage, len(summary[stage]), "flux-capable copies;", len(audit["cycles"]), "energy cycles", flush=True)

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
