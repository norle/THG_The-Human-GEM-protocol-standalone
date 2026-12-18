"""Budgeted PTR sweep on the v8 gap-filling source (Stage 6 inputs).

Question: how many putative single-solute transports (PTRs) are worth adding?
For each budget k the Stage 6 selection is re-solved with ``sum(y) <= k`` and
the result is checked without temporary sinks, exactly as the protocol does
(energy-cycle gate in all compartments, then flux verification, inactive PTRs
dropped).

Two selection arms:

``protocol``
    The Stage 6 MILP of ``thg_protocol.gapfill.ptr.select_unblockers``,
    reimplemented in gurobipy only to add a time limit and read the MIP gap:
    same coverage (``ptr-coverage.jsonl``, temporary sinks, single-PTR
    credit), objective ``sum z - lambda * sum y`` (lambda 0.01), budget,
    then coverage and cost held fixed and ties broken by type rank and ID.
    The 34 phase-2 connectors are added as in the protocol and are not part
    of k. The pool is all 3,461 candidates, but only the 290 with any
    single-PTR coverage can enter the objective, so the curve stops at the
    protocol optimum (126 selections).

``bundle``
    Extension that reaches the all-candidate ceiling. In the source model with
    every addable candidate (3,399; the 62 ``present`` ones are never added)
    one LP per potential target and direction forces 1e-4 flux through the
    target without temporary sinks and minimizes the summed PTR flux. Its PTR
    support is a "bundle" that alone lets the target carry flux. The MILP
    then picks bundles: max covered targets - lambda * PTRs, ``sum y <= k``,
    with the same Stage 6 targets.

Run from the repo root with ``PYTHONPATH=src``::

    python ptr_sweep.py INPUTS OUT [--workers 16] [--stage all]

INPUTS holds source.json, ptr-candidates.jsonl, ptr-connectors.jsonl,
ptr-coverage.jsonl and gapfill-report.json of runs/v8-reference.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import multiprocessing
import re
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from runpy import run_path

BUDGETS = [5, 10, 25, 40, 57, 75, 100, 126, 150, 200, 300, 400, 600, 800, 1200, 1600]
LAMBDA = 0.01  # Stage 6 tradeoff_lambda (gapfill-report parameters)
TIME_LIMIT = 900.0  # seconds per primary MILP solve
MILP_THREADS = 16
SUPPORT_TOL = 1e-8
INPUT_FILES = (
    "source.json",
    "ptr-candidates.jsonl",
    "ptr-connectors.jsonl",
    "ptr-coverage.jsonl",
    "gapfill-report.json",
)
RANK = {"A": 0, "B": 1, "C": 2}


def pin() -> None:
    run_path("publication/ws1/run_build.py")["pin_solver"]()


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def jsonl(path: Path) -> list[dict]:
    rows = [json.loads(line) for line in path.read_text().splitlines() if line]
    return [row for row in rows if set(row) != {"fingerprint"}]


def save(path: Path, payload) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n")
    tmp.replace(path)


def load(inputs: Path):
    from thg_protocol.gapfill.ptr import ComponentCoverage, PtrCandidate
    from thg_protocol.io.models import load_model

    model = load_model(inputs / "source.json")
    candidates = [
        PtrCandidate.from_dict(r) for r in jsonl(inputs / "ptr-candidates.jsonl")
    ]
    connectors = [
        PtrCandidate.from_dict(r) for r in jsonl(inputs / "ptr-connectors.jsonl")
    ]
    coverage = [
        ComponentCoverage.from_dict(r) for r in jsonl(inputs / "ptr-coverage.jsonl")
    ]
    return model, candidates, connectors, coverage


def add_ptrs(model, candidates) -> None:
    """Bulk version of ``ptr._add_ptr`` (same reaction, one solver update)."""
    from cobra import Reaction

    reactions = []
    for candidate in candidates:
        item = candidate.as_gapfill_candidate()
        reaction = Reaction(
            item.id, lower_bound=item.lower_bound, upper_bound=item.upper_bound
        )
        reaction.add_metabolites(
            {model.metabolites.get_by_id(m): c for m, c in item.metabolites.items()}
        )
        reaction.annotation.update(item.annotation)
        reaction.annotation["thg_protocol"] = "gapfill"
        reactions.append(reaction)
    model.add_reactions(reactions)


def origins(model) -> dict[str, str]:
    """native, copy, humandb (Human Database), rhea (Rhea transports), ptr."""
    result = {}
    for reaction in model.reactions:
        rid = reaction.id
        if rid.startswith("GAPFILL_"):
            result[rid] = "ptr"
        elif rid.startswith("THG_mar"):
            result[rid] = "copy"
        elif rid.startswith("THG_RHEA_"):
            human = reaction.subsystem == "Human Database (Rhea)"
            result[rid] = "humandb" if human else "rhea"
        else:
            result[rid] = "native"
    return result


def location(model, rid: str) -> str:
    """Copy compartment from the ID; else the single compartment or 'multi'."""
    match = re.match(r"THG_mar\d+_([a-z]+)_", rid)
    if match:
        return match.group(1)
    found = model.reactions.get_by_id(rid).compartments
    return next(iter(found)) if len(found) == 1 else "multi"


# --------------------------------------------------------------- prepare


def stage_prepare(inputs: Path, out: Path) -> dict:
    path = out / "prepare.json"
    if path.exists():
        return json.loads(path.read_text())
    pin()
    from thg_protocol.gapfill.ptr import EPSILON, unblockable

    model, candidates, connectors, coverage = load(inputs)
    kinds = origins(model)
    counts = Counter(kinds.values())
    assert counts == {"native": 12748, "copy": 4314, "humandb": 2123, "rhea": 272}, (
        counts
    )
    ids = {r.id for r in model.reactions}
    start = time.time()
    blocked = sorted(ids - unblockable(model, ids, EPSILON))
    seconds_source = round(time.time() - start, 1)
    print(f"source: {len(blocked)} blocked ({seconds_source}s)", flush=True)
    addable = [c for c in candidates if not c.present]
    start = time.time()
    with model:
        add_ptrs(model, addable)
        ptr_ids = {c.reaction_id for c in addable}
        active = unblockable(model, set(blocked) | ptr_ids, EPSILON)
    seconds_all = round(time.time() - start, 1)
    targets = sorted({t for item in coverage for t in item.targets})
    sink_only = sorted({t for item in coverage for t in item.sink_only})
    result = {
        "inputs": {name: sha256(inputs / name) for name in INPUT_FILES},
        "blocked_source": blocked,
        "potential_all": sorted(active - ptr_ids),
        "active_ptrs_all": sorted(active & ptr_ids),
        "targets": targets,
        "sink_only": sink_only,
        "candidates": len(candidates),
        "addable": len(addable),
        "present": len(candidates) - len(addable),
        "connectors": [c.reaction_id for c in connectors],
        "seconds": {"source": seconds_source, "all": seconds_all},
    }
    save(path, result)
    print(
        f"all addable: {len(result['potential_all'])} recovered, "
        f"{len(result['active_ptrs_all'])} active PTRs ({seconds_all}s)",
        flush=True,
    )
    return result


# --------------------------------------------------------------- bundles

_W: dict = {}


def _bundle_worker_init(inputs: str) -> None:
    pin()
    from thg_protocol.gapfill.ptr import _flux_variables

    model, candidates, _, _ = load(Path(inputs))
    addable = [c for c in candidates if not c.present]
    add_ptrs(model, addable)
    ptr_ids = [c.reaction_id for c in addable]
    variables = _flux_variables(model, ptr_ids)
    model.objective = model.problem.Objective(0, direction="min")
    model.objective.set_linear_coefficients(
        {var: 1.0 for pair in variables.values() for var in pair}
    )
    _W.update(model=model, variables=variables)


def _bundle_task(targets: list[str]) -> list[dict]:
    from thg_protocol.gapfill.ptr import EPSILON, _solve

    model, variables = _W["model"], _W["variables"]
    found = []
    for rid in targets:
        reaction = model.reactions.get_by_id(rid)
        for sign in (1, -1):
            bound = reaction.upper_bound if sign == 1 else -reaction.lower_bound
            if bound < EPSILON:
                continue
            with model:
                if sign == 1:
                    reaction.lower_bound = max(reaction.lower_bound, EPSILON)
                else:
                    reaction.upper_bound = min(reaction.upper_bound, -EPSILON)
                value = _solve(model)
                if value is None:
                    continue
                support = sorted(
                    key
                    for key, (fw, rv) in variables.items()
                    if abs(fw.primal - rv.primal) > SUPPORT_TOL
                )
            found.append(
                {
                    "target": rid,
                    "direction": sign,
                    "transports": support,
                    "l1": value,
                }
            )
    return found


def stage_bundles(inputs: Path, out: Path, prep: dict, workers: int) -> list[dict]:
    path = out / "bundles.json"
    if path.exists():
        return json.loads(path.read_text())
    wanted = sorted(set(prep["targets"]) & set(prep["potential_all"]))
    chunks = [wanted[i : i + 20] for i in range(0, len(wanted), 20)]
    start = time.time()
    bundles = []
    with ProcessPoolExecutor(
        workers,
        mp_context=multiprocessing.get_context("spawn"),
        initializer=_bundle_worker_init,
        initargs=(str(inputs),),
    ) as pool:
        for index, found in enumerate(pool.map(_bundle_task, chunks), 1):
            bundles.extend(found)
            if index % 10 == 0:
                print(f"bundles: chunk {index}/{len(chunks)}", flush=True)
    print(
        f"bundles: {len(bundles)} for {len(wanted)} targets "
        f"({time.time() - start:.0f}s)",
        flush=True,
    )
    save(path, bundles)
    return bundles


# ------------------------------------------------------------------ MILPs


def _gurobi(name: str):
    import gurobipy as gp

    model = gp.Model(name)
    model.Params.OutputFlag = 0
    model.Params.Threads = MILP_THREADS
    model.Params.MIPGap = 0.0
    model.Params.Seed = 0
    return model


def _status(model) -> dict:
    import gurobipy as gp

    names = {gp.GRB.OPTIMAL: "optimal", gp.GRB.TIME_LIMIT: "time_limit"}
    gap = model.MIPGap if model.SolCount else None
    return {
        "status": names.get(model.Status, str(model.Status)),
        "mip_gap": gap,
        "objective": model.ObjVal if model.SolCount else None,
        "bound": model.ObjBound,
        "runtime": round(model.Runtime, 2),
    }


def protocol_milp(coverage, candidates, budget: int) -> dict:
    """``select_unblockers`` with gurobipy: same model, phases and tie-break."""
    import gurobipy as gp

    covering: dict[str, list[str]] = {}
    for component in coverage:
        for name, targets in component.coverage.items():
            for target in targets:
                covering.setdefault(target, []).append(name)
    names = sorted({n for items in covering.values() for n in items})
    ranks = {c.reaction_id: RANK[c.type] for c in candidates}
    with _gurobi("protocol") as m:
        m.Params.TimeLimit = TIME_LIMIT
        y = {n: m.addVar(vtype=gp.GRB.BINARY) for n in names}
        z = {t: m.addVar(lb=0, ub=1) for t in sorted(covering)}
        for t, items in covering.items():
            m.addConstr(z[t] <= gp.quicksum(y[n] for n in items))
        m.addConstr(gp.quicksum(y.values()) <= budget)
        m.setObjective(
            gp.quicksum(z.values()) - LAMBDA * gp.quicksum(y.values()),
            gp.GRB.MAXIMIZE,
        )
        m.optimize()
        primary = _status(m)
        chosen = {n for n in names if y[n].X > 0.5}
        covered = sum(1 for t, items in covering.items() if chosen & set(items))
        # Hold coverage and cost (all prices are 1), then rank/ID tie-break.
        m.addConstr(gp.quicksum(z.values()) >= covered - 0.5)
        m.addConstr(gp.quicksum(y.values()) <= len(chosen) + 1e-6 * max(1, len(chosen)))
        order = sorted(names, key=lambda n: (ranks.get(n, 0), n))
        m.setObjective(
            gp.quicksum(p * y[n] for p, n in enumerate(order, 1)), gp.GRB.MINIMIZE
        )
        m.optimize()
        tie = _status(m)
        selected = sorted(n for n in names if y[n].X > 0.5)
    return {
        "selected": selected,
        "milp_covered": covered,
        "pool": len(names),
        "coverable": len(covering),
        "primary": primary,
        "tie_break": tie,
    }


def bundle_milp(bundles, targets: set[str], budget: int) -> dict:
    import gurobipy as gp

    usable = [b for b in bundles if b["target"] in targets]
    covered_targets = sorted({b["target"] for b in usable})
    names = sorted({t for b in usable for t in b["transports"]})
    with _gurobi("bundle") as m:
        m.Params.TimeLimit = TIME_LIMIT
        y = {n: m.addVar(vtype=gp.GRB.BINARY) for n in names}
        b = [m.addVar(lb=0, ub=1) for _ in usable]
        t = {r: m.addVar(lb=0, ub=1) for r in covered_targets}
        by_target: dict[str, list] = {r: [] for r in covered_targets}
        for var, bundle in zip(b, usable, strict=True):
            by_target[bundle["target"]].append(var)
            for n in bundle["transports"]:
                m.addConstr(var <= y[n])
        for r, items in by_target.items():
            m.addConstr(t[r] <= gp.quicksum(items))
        m.addConstr(gp.quicksum(y.values()) <= budget)
        m.setObjective(
            gp.quicksum(t.values()) - LAMBDA * gp.quicksum(y.values()),
            gp.GRB.MAXIMIZE,
        )
        m.optimize()
        primary = _status(m)
        selected = sorted(n for n in names if y[n].X > 0.5)
        chosen = set(selected)
        covered = sum(
            1
            for r in covered_targets
            if any(
                set(x["transports"]) <= chosen
                for x in usable
                if x["target"] == r
            )
        )
    return {
        "selected": selected,
        "milp_covered": covered,
        "pool": len(names),
        "coverable": len(covered_targets),
        "primary": primary,
    }


def stage_milp(inputs: Path, out: Path, prep: dict, bundles) -> dict:
    path = out / "selections.json"
    if path.exists():
        return json.loads(path.read_text())
    candidates, coverage = load_light(inputs)
    report = json.loads((inputs / "gapfill-report.json").read_text())
    milp_selected = sorted(
        rid
        for rid, status in report["candidate_coverage"].items()
        if status in {"selected", "selected-inactive", "rejected-energy-cycle"}
    )
    selections: dict = {"protocol": {}, "bundle": {}}
    check = protocol_milp(coverage, candidates, report["solver"]["budget"])
    assert check["selected"] == milp_selected, "protocol MILP does not reproduce v8"
    selections["protocol_check"] = {
        "budget": report["solver"]["budget"],
        "reproduces_v8_selection": True,
        "selected": len(check["selected"]),
        **{k: check[k] for k in ("primary", "milp_covered")},
    }
    print("protocol MILP reproduces the 126 v8 selections", flush=True)
    targets = set(prep["targets"])
    bundle_pool = len({t for b in bundles if b["target"] in targets for t in b["transports"]})
    for k in [*BUDGETS, "all"]:
        budget = 10**6 if k == "all" else k
        selections["protocol"][str(k)] = protocol_milp(coverage, candidates, budget)
        if k == "all" or k < bundle_pool:
            selections["bundle"][str(k)] = bundle_milp(bundles, targets, budget)
        else:
            selections["bundle"][str(k)] = {"same_as": "all"}
        for arm in ("protocol", "bundle"):
            row = selections[arm][str(k)]
            if "selected" in row:
                print(
                    f"milp {arm} k={k}: {len(row['selected'])} selected, "
                    f"covered {row['milp_covered']}, gap {row['primary']['mip_gap']}, "
                    f"{row['primary']['status']} {row['primary']['runtime']}s",
                    flush=True,
                )
        save(path, selections)
    return selections


def load_light(inputs: Path):
    from thg_protocol.gapfill.ptr import ComponentCoverage, PtrCandidate

    candidates = [
        PtrCandidate.from_dict(r) for r in jsonl(inputs / "ptr-candidates.jsonl")
    ]
    coverage = [
        ComponentCoverage.from_dict(r) for r in jsonl(inputs / "ptr-coverage.jsonl")
    ]
    return candidates, coverage


# --------------------------------------------------------------- evaluate


def _eval_worker_init(inputs: str, blocked: list[str]) -> None:
    pin()
    model, candidates, connectors, _ = load(Path(inputs))
    _W.update(
        source=model,
        by_id={c.reaction_id: c for c in candidates},
        connectors=connectors,
        blocked=set(blocked),
        kinds=origins(model),
    )


def _eval_task(task: tuple[str, str, list[str], bool, str]) -> dict:
    """Gate (all compartments), verify without sinks, count by origin."""
    from thg_protocol.gapfill.gate import apply_energy_cycle_gate
    from thg_protocol.gapfill.ptr import EPSILON, unblockable

    arm, k, selected, with_connectors, path = task
    if Path(path).exists():
        return json.loads(Path(path).read_text())
    start = time.time()
    source = _W["source"]
    model = source.copy()
    chosen = [_W["by_id"][rid] for rid in selected]
    connectors = _W["connectors"] if with_connectors else []
    added = [c.reaction_id for c in [*connectors, *chosen]]
    add_ptrs(model, [*connectors, *chosen])
    gate = apply_energy_cycle_gate(model, added, source=source, compartments="all")
    rejected = sorted(gate.get("rejected", {}))
    kept = [rid for rid in added if rid not in set(rejected)]
    blocked = _W["blocked"]
    active = unblockable(model, blocked | set(kept), EPSILON)
    kinds = _W["kinds"]
    ids = [r.id for r in source.reactions]
    capable = {rid for rid in ids if rid not in blocked} | (active & blocked)
    unblocked = sorted(active & blocked)
    by_origin = Counter(kinds[rid] for rid in capable)
    gained = Counter(kinds[rid] for rid in unblocked)
    copy_loc = Counter(location(source, rid) for rid in capable if kinds[rid] == "copy")
    all_loc = Counter(location(source, rid) for rid in capable)
    gate_rows = gate.get("rejection_evidence", [])
    result = {
        "arm": arm,
        "k": k,
        "selected": len(selected),
        "connectors_added": len(connectors),
        "added": len(added),
        "gate_status": gate.get("status"),
        "gate_rejected": rejected,
        "cycle_in_selection": bool(gate_rows),
        "cycle_metabolites": sorted({row["energy_metabolite"] for row in gate_rows}),
        "cycle_compartments": sorted({row["compartment"] for row in gate_rows}),
        "final_cycles": sorted(gate.get("final", {}).get("cycles", {})),
        "baseline_cycles": sorted(gate.get("baseline", {}).get("cycles", {})),
        "active_ptrs": sorted(set(kept) & active),
        "inactive_ptrs": sorted(set(kept) - active),
        "flux_capable_by_origin": dict(by_origin),
        "unblocked_by_origin": dict(gained),
        "flux_capable_copies_by_compartment": dict(copy_loc),
        "flux_capable_all_by_location": dict(all_loc),
        "flux_capable_copies": by_origin["copy"],
        "flux_capable_all": len(capable),
        "unblocked_all": len(unblocked),
        "unblocked_ids": unblocked,
        "seconds": round(time.time() - start, 1),
    }
    save(Path(path), result)
    return result


def stage_evaluate(inputs: Path, out: Path, prep: dict, selections: dict, workers: int):
    evals = out / "evals"
    evals.mkdir(exist_ok=True)
    tasks, seen = [], {}
    for arm in ("protocol", "bundle"):
        for k, row in selections[arm].items():
            if "selected" not in row:
                continue
            key = (arm, tuple(row["selected"]))
            if key in seen:  # identical selection: evaluate once
                continue
            seen[key] = k
            tasks.append(
                (arm, k, row["selected"], arm == "protocol", str(evals / f"{arm}-{k}.json"))
            )
    pool_ids = sorted(
        row["reaction_id"]
        for row in jsonl(inputs / "ptr-candidates.jsonl")
        if not row.get("present")
    )
    tasks.append(("all-addable", "all", pool_ids, False, str(evals / "all-addable.json")))
    # Largest first: they take longest.
    tasks.sort(key=lambda task: -len(task[2]))
    print(f"evaluate: {len(tasks)} selections", flush=True)
    with ProcessPoolExecutor(
        min(workers, len(tasks)),
        mp_context=multiprocessing.get_context("spawn"),
        initializer=_eval_worker_init,
        initargs=(str(inputs), prep["blocked_source"]),
    ) as pool:
        for result in pool.map(_eval_task, tasks):
            print(
                f"eval {result['arm']} k={result['k']}: {len(result['active_ptrs'])} "
                f"active, copies {result['flux_capable_copies']}, all "
                f"{result['flux_capable_all']}, cycle {result['cycle_in_selection']}, "
                f"{result['seconds']}s",
                flush=True,
            )
    save(out / "evaluation-index.json", [[t[0], t[1], len(t[2])] for t in tasks])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("inputs", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--workers", type=int, default=16)
    parser.add_argument(
        "--stage", default="all", choices=["prepare", "bundles", "milp", "evaluate", "all"]
    )
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, "src")
    prep = stage_prepare(args.inputs, args.out)
    if args.stage == "prepare":
        return
    bundles = stage_bundles(args.inputs, args.out, prep, args.workers)
    if args.stage == "bundles":
        return
    selections = stage_milp(args.inputs, args.out, prep, bundles)
    if args.stage == "milp":
        return
    stage_evaluate(args.inputs, args.out, prep, selections, args.workers)
    print("done", flush=True)


if __name__ == "__main__":
    main()
