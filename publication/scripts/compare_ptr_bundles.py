"""Sweep transport budgets on frozen Build B using no-sink flux witnesses.

Usage: python publication/scripts/compare_ptr_bundles.py OUTDIR [BUDGET ...]
The frozen source, final model and candidate pool are verified against their
manifest. Exploratory outputs go to OUTDIR.
"""

import hashlib
import json
import random
import runpy
import sys
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import cobra
import gurobipy as gp
from memote.support.consistency import ENERGY_COUPLES
from memote.support.helpers import close_boundaries_sensibly

from thg_protocol.analysis.leakage import _dissipation
from thg_protocol.gapfill.ptr import (
    EPSILON,
    PtrCandidate,
    _add_ptr,
    _flux_variables,
    _solve,
    unblockable,
)
from thg_protocol.gapfill.rhea import merge_transport_evidence

RUN = Path("runs/thg-ws1-b")
CATALOG = Path("configs/rhea-transports.json")
BUDGETS = (120, 150, 178, 225, 300, 500)
SAMPLE_SIZE = 120


def save(path, payload):
    path.write_text(json.dumps(payload, indent=2) + "\n")


def energy_probe(model):
    """Use inherited cytosolic IDs for lookup and all metabolites for flux."""
    reference = SimpleNamespace(
        metabolites=cobra.DictList(
            m
            for m in model.metabolites
            if m.compartment == "c" and not m.id.startswith("THG_")
        )
    )
    resolved, unresolved = {}, {}
    for couple in ENERGY_COUPLES:
        try:
            resolved[couple] = _dissipation(reference, couple, "c")
        except RuntimeError as error:
            unresolved[couple] = str(error)

    fluxes = {}
    with model:
        close_boundaries_sensibly(model)
        for couple, equation in resolved.items():
            with model:
                drain = cobra.Reaction("__bundle_energy", lower_bound=0, upper_bound=1)
                drain.add_metabolites(equation)
                model.add_reactions([drain])
                model.objective = drain
                value = _solve(model)
                if value is None:
                    raise RuntimeError(f"Infeasible energy probe for {couple}")
                fluxes[couple] = value
    if not fluxes:
        raise RuntimeError("No energy probes could be resolved")
    return {
        "fluxes": fluxes,
        "cycles": sorted(
            couple for couple, value in fluxes.items() if value > model.tolerance
        ),
        "unresolved": unresolved,
        "mapped_metabolites": {
            key: {m.id: v for m, v in equation.items()}
            for key, equation in resolved.items()
        },
    }


def generate_bundles(base, candidates, targets):
    """Minimize added transport flux for each feasible target direction."""
    bundles = []
    with base:
        for candidate in candidates.values():
            _add_ptr(base, candidate)
        variables = _flux_variables(base, candidates)
        base.objective = base.problem.Objective(0, direction="min")
        base.objective.set_linear_coefficients(
            {
                variable: 1.0 if candidates[rid].evidence else 2.0
                for rid, pair in variables.items()
                for variable in pair
            }
        )
        for index, rid in enumerate(targets, 1):
            reaction = base.reactions.get_by_id(rid)
            for sign in (1, -1):
                bound = reaction.upper_bound if sign == 1 else -reaction.lower_bound
                if bound < EPSILON:
                    continue
                with base:
                    if sign == 1:
                        reaction.lower_bound = max(reaction.lower_bound, EPSILON)
                    else:
                        reaction.upper_bound = min(reaction.upper_bound, -EPSILON)
                    if _solve(base) is None:
                        continue
                    support = tuple(
                        sorted(
                            key
                            for key, (forward, reverse) in variables.items()
                            if abs(forward.primal - reverse.primal) > 1e-8
                        )
                    )
                    if support:
                        bundles.append(
                            {"target": rid, "direction": sign, "transports": support}
                        )
            if index % 20 == 0:
                print(
                    f"Targets checked {index}/{len(targets)}, bundles {len(bundles)}",
                    flush=True,
                )
    return bundles


def select_bundles(bundles, candidates, budget):
    """Share the cost of a transport across bundles and count each target once."""
    covered = sorted({bundle["target"] for bundle in bundles})
    possible = sorted({rid for bundle in bundles for rid in bundle["transports"]})
    if not possible:
        return []
    with gp.Model("ptr-bundles") as mip:
        mip.Params.OutputFlag = 0
        mip.Params.MIPGap = 0
        used = mip.addVars(possible, vtype=gp.GRB.BINARY)
        chosen = mip.addVars(len(bundles), vtype=gp.GRB.BINARY)
        targets = mip.addVars(covered, vtype=gp.GRB.BINARY)
        by_target = {rid: [] for rid in covered}
        for index, bundle in enumerate(bundles):
            by_target[bundle["target"]].append(chosen[index])
            for rid in bundle["transports"]:
                mip.addConstr(chosen[index] <= used[rid])
        for rid, alternatives in by_target.items():
            mip.addConstr(targets[rid] <= gp.quicksum(alternatives))
        mip.addConstr(used.sum() <= budget)
        mip.ModelSense = gp.GRB.MAXIMIZE
        mip.setObjectiveN(targets.sum(), 0, priority=3)
        mip.setObjectiveN(
            -gp.quicksum(used[rid] for rid in possible if not candidates[rid].evidence),
            1,
            priority=2,
        )
        mip.setObjectiveN(-used.sum(), 2, priority=1)
        mip.optimize()
        if mip.Status != gp.GRB.OPTIMAL:
            raise RuntimeError(f"Bundle MILP status {mip.Status}")
        return [rid for rid in possible if used[rid].X > 0.5]


def main():
    out = Path(sys.argv[1])
    budgets = sorted(set(map(int, sys.argv[2:])) or BUDGETS)
    if min(budgets) < 1:
        raise ValueError("Budgets must be positive")
    out.mkdir(parents=True, exist_ok=False)
    runpy.run_path("publication/ws1/run_build.py")["pin_solver"]()
    steps = json.loads((RUN / "manifest.json").read_text())["steps"]
    hashes = {}

    def artifact(stage, role):
        entry = next(item for item in steps[stage]["outputs"] if item["role"] == role)
        path = RUN / entry["path"]
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != entry["sha256"]:
            raise ValueError(f"Manifest hash mismatch for {path}")
        hashes[str(path)] = digest
        return path

    source = cobra.io.load_json_model(str(artifact("load-gapfill-source", "model")))
    final = cobra.io.load_json_model(
        str(artifact("export-gapfilled-reference", "model"))
    )
    pool = [
        PtrCandidate.from_dict(json.loads(line))
        for line in artifact("generate-gapfill-candidates", "candidates")
        .read_text()
        .splitlines()
    ]
    report = json.loads(artifact("generate-gapfill-plan", "report").read_text())
    hashes[str(CATALOG)] = hashlib.sha256(CATALOG.read_bytes()).hexdigest()

    input_ids = set(source.reactions.list_attr("id"))
    frozen_ids = set(final.reactions.list_attr("id"))
    retained = frozen_ids - input_ids
    input_blocked = input_ids - unblockable(source, input_ids, EPSILON)
    frozen_active = unblockable(final, frozen_ids, EPSILON)
    frozen_input_active = frozen_active & input_ids
    recovered = input_blocked & frozen_active
    baseline = {
        "configured_cap": report["parameters"]["max_additions"],
        "transports": len(retained),
        "recovered": sorted(recovered),
        "blocked": len(frozen_ids - frozen_active),
        "energy": energy_probe(final),
    }

    # Preserve Build B recoveries before spending the available budget on bundles.
    base = None
    inactive = sorted(retained - frozen_active)
    for number in (len(inactive), 80, 60, 40, 20, 10, 0):
        with final:
            removed = inactive[:number]
            final.remove_reactions(removed)
            if recovered <= unblockable(final, recovered, EPSILON):
                base = final.copy()
                break
    if base is None:
        raise RuntimeError("Could not preserve measured Build B recoveries")
    base_count = len(retained) - len(removed)
    print(
        f"Base keeps {base_count}/{len(retained)} PTRs and {len(recovered)} recoveries",
        flush=True,
    )

    hybrid = merge_transport_evidence(source, pool, str(CATALOG), "hybrid")
    candidates = {
        c.reaction_id: c
        for c in hybrid
        if not c.present and c.reaction_id not in frozen_ids
    }
    with base:
        for candidate in candidates.values():
            _add_ptr(base, candidate)
        potential = unblockable(base, input_blocked - recovered, EPSILON)
    copies = sorted(rid for rid in potential if rid.startswith("THG_"))
    targets = sorted(random.Random(0).sample(copies, min(SAMPLE_SIZE, len(copies))))
    print(
        f"{len(potential)} potential extra recoveries, {len(targets)} sampled targets",
        flush=True,
    )
    bundles = generate_bundles(base, candidates, targets)
    save(out / "bundles.json", bundles)

    results = {
        "inputs": hashes,
        "flux_threshold": EPSILON,
        "baseline": baseline,
        "base_removed": removed,
        "potential": len(potential),
        "targets": targets,
        "bundle_sizes": dict(Counter(len(b["transports"]) for b in bundles)),
        "arms": [],
    }
    save(out / "sweep.json", results)
    for budget in budgets:
        if budget < base_count:
            results["arms"].append({"budget": budget, "status": "below_preserved_base"})
            continue
        selected = select_bundles(bundles, candidates, budget - base_count)
        with base:
            for rid in selected:
                _add_ptr(base, candidates[rid])
            ids = set(base.reactions.list_attr("id"))
            active = unblockable(base, ids, EPSILON)
            gained = input_blocked & active
            energy = energy_probe(base)
            accepted = (
                frozen_input_active <= active
                and energy["mapped_metabolites"]
                == baseline["energy"]["mapped_metabolites"]
                and set(energy["cycles"]) <= set(baseline["energy"]["cycles"])
            )
            arm = {
                "budget": budget,
                "transports": base_count + len(selected),
                "selected": selected,
                "supported": [rid for rid in selected if candidates[rid].evidence],
                "blocked": len(ids - active),
                "recovered": sorted(gained),
                "new_recoveries": len(gained - recovered),
                "lost_recoveries": sorted(recovered - gained),
                "energy": energy,
                "status": "passes_flux_and_energy" if accepted else "rejected",
            }
            assert arm["transports"] <= budget
            if accepted:
                cobra.io.save_json_model(base, str(out / f"budget-{budget}.json"))
            results["arms"].append(arm)
            save(out / "sweep.json", results)
            print(
                budget,
                arm["transports"],
                arm["blocked"],
                len(gained),
                arm["status"],
                flush=True,
            )
    save(out / "sweep.json", results)


if __name__ == "__main__":
    main()
