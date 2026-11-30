import sys

import cobra
import gurobipy

cobra.Configuration().solver = "gurobi"
cobra.Configuration().processes = 1
cobra.Configuration().tolerance = 1e-7
gurobipy.setParam("Threads", 4)
for parameter in ("FeasibilityTol", "OptimalityTol", "IntFeasTol"):
    gurobipy.setParam(parameter, 1e-7)

if sys.argv[1:] == ["--preflight"]:
    model = gurobipy.Model()
    model.optimize()
    if model.Status != gurobipy.GRB.OPTIMAL:
        raise RuntimeError(f"Gurobi preflight status {model.Status}")
else:
    from memote.suite.cli.runner import cli

    model, result = sys.argv[1:]
    sys.argv = [
        "memote", "run", "--solver", "gurobi", "--solver-timeout", "10",
        "--ignore-git", "--filename", result, model,
    ]
    cli()
