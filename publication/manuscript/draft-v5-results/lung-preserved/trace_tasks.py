"""Which reactions removed by GIMME does each failing task need? (v4 problem 5)

On the reference, every reaction the cell-specific model lacks is closed, then
reopened one at a time until the task passes again. The smallest set found by
the greedy pass is irreducible: closing any reaction in it makes the task fail.
Each task is first checked on the open reference and on the reference with all
removed reactions closed.

Usage, from the repo root:
    python trace_tasks.py REFERENCE CELL_MODEL TASK_SUITE TASK_MAPPING OUT_JSON ID...
"""

import json
import sys
from pathlib import Path
from runpy import run_path

sys.path.insert(0, "src")
run_path("publication/ws1/run_build.py")["pin_solver"]()

from thg_protocol.io.models import load_model  # noqa: E402
from thg_protocol.raven_tasks import load_task_input  # noqa: E402
from thg_protocol.tasks import run_task  # noqa: E402


def passes(model, task, closed):
    with model:
        for reaction_id in closed:
            model.reactions.get_by_id(reaction_id).bounds = (0, 0)
        return run_task(model, task)["status"] == "passed"


def needed(model, task, removed):
    """Greedy: reopen everything, then close each reaction the task can lose."""
    required = list(removed)
    for reaction_id in removed:
        trial = [item for item in required if item != reaction_id]
        closed = [item for item in removed if item not in trial]
        if passes(model, task, closed):
            required = trial
    return sorted(required)


def main(reference, cell, suite, mapping, out, *ids):
    model = load_model(reference)
    kept = {reaction.id for reaction in load_model(cell).reactions}
    removed = sorted(r.id for r in model.reactions if r.id not in kept)
    tasks = {
        task.id: task for task in load_task_input(suite, model, mapping=mapping).tasks
    }
    result = {"removed": len(removed), "tasks": {}}
    for task_id in ids:
        task = tasks[task_id]
        row = {
            "description": getattr(task, "description", None),
            "passes_on_reference": passes(model, task, []),
            "passes_with_removed_closed": passes(model, task, removed),
        }
        if row["passes_on_reference"] and not row["passes_with_removed_closed"]:
            reactions = needed(model, task, removed)
            row["needs_removed"] = {
                r: {
                    "equation": model.reactions.get_by_id(r).build_reaction_string(
                        True
                    ),
                    "gene_rule": model.reactions.get_by_id(r).gene_reaction_rule,
                    "subsystem": model.reactions.get_by_id(r).subsystem,
                }
                for r in reactions
            }
        result["tasks"][task_id] = row
        print(
            task_id,
            {k: v for k, v in row.items() if k != "needs_removed"},
            sorted(row.get("needs_removed", {})),
        )
    Path(out).write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
