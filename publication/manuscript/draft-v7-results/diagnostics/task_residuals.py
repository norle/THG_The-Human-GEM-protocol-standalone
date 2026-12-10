"""Residuals of chosen Full tasks under GLPK and Gurobi, alone and in suite order.

Same model preparation as ``publication/scripts/run_tasks.py`` (pinned
tolerances, Gurobi threads, forced internal bounds relaxed to 0, stored
Human-GEM name mapping). For each solver, each task runs twice:

- ``alone``: on a fresh model copy, with no earlier solve
- ``in_order``: after every Full task that precedes it in the table, on the
  shared per-solver copy, as ``run_tasks.py`` runs the table

Usage, from the repo root:
    PYTHONPATH=src python task_residuals.py MODEL OUT_JSON TASK_ID [...]
"""

import json
import os
import sys
from pathlib import Path

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "2")

import cobra  # noqa: E402

from thg_protocol.raven_tasks import import_raven_tasks  # noqa: E402
from thg_protocol.tasks import run_tasks  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
TASKS = ROOT / "files/metabolic_tasks"
KEYS = ("status", "solver_status")
DIAG = ("max_bound_violation", "max_constraint_violation", "numerical_reliability")


def load(model_path: str, solver: str):
    settings = json.loads((ROOT / "publication/benchmark_settings.json").read_text())
    if solver == "gurobi":
        import gurobipy

        gurobipy.setParam("Threads", settings["solver"]["threads"])
    cobra.Configuration().solver = solver
    model = cobra.io.load_json_model(model_path)
    for key, value in settings["solver"]["tolerances"].items():
        if key in dir(model.solver.configuration.tolerances):
            setattr(model.solver.configuration.tolerances, key, value)
    for reaction in model.reactions:
        if reaction.boundary:
            continue
        if reaction.lower_bound > 0:
            reaction.lower_bound = 0
        if reaction.upper_bound < 0:
            reaction.upper_bound = 0
    return model


def summary(result: dict) -> dict:
    diagnostics = result.get("diagnostics") or {}
    return {**{k: result.get(k) for k in KEYS}, **{k: diagnostics.get(k) for k in DIAG}}


def main(model_path: str, out: str, *ids: str) -> None:
    result = {"model": model_path, "tasks": list(ids), "solvers": {}}
    for solver in ("glpk", "gurobi"):
        model = load(model_path, solver)
        suite = import_raven_tasks(
            TASKS / "metabolicTasks_Full.txt",
            model,
            mapping=TASKS / "human_gem_names.json",
        ).suite
        order = [task.id for task in suite.tasks]
        by_id = {task.id: task for task in suite.tasks}
        alone = {i: summary(run_tasks(model, (by_id[i],))["tasks"][0]) for i in ids}
        last = max(order.index(i) for i in ids)
        report = run_tasks(model, suite.tasks[: last + 1])
        in_order = {t["id"]: summary(t) for t in report["tasks"] if t["id"] in ids}
        result["solvers"][solver] = {"alone": alone, "in_order": in_order}
        print(solver, json.dumps(result["solvers"][solver]), flush=True)
    Path(out).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:])
