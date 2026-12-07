"""Run one validation profile on several model versions and summarize them side by side.

Each model is loaded and validated in its own process with the pinned Gurobi
settings (``publication/ws1/run_build.py``), the ``final-standard`` profile, the
conservation exclusions of the v4 validation run and no reference model, so
every version is judged by the same rules. Loop detection is skipped to keep
the pass fast. The full reports go to ``OUT_DIR/<label>.json`` and a summary to
``OUT_DIR/summary.json``.

Usage, from the repo root:
    python compare_versions.py OUT_DIR label=path [label=path ...]
"""

import hashlib
import json
import re
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from runpy import run_path

HERE = Path(__file__).resolve().parent
EXCLUSIONS = json.loads((HERE / "draft-v4-validate.json").read_text())["validation"][
    "conservation_exclusions"
]


def describe(model):
    """Cheap counts that do not need a solver."""
    reactions = model.reactions
    with_gpr = sum(bool(r.gene_reaction_rule.strip()) for r in reactions)
    ids = [r.id for r in reactions]
    objective = [r.id for r in reactions if r.objective_coefficient]
    try:
        value = model.slim_optimize(error_value=None)
    except Exception as error:  # noqa: BLE001 - recorded, not fatal
        value = f"error: {error}"
    return {
        "reactions": len(reactions),
        "metabolites": len(model.metabolites),
        "genes": len(model.genes),
        "compartments": dict(Counter(m.compartment for m in model.metabolites)),
        "boundary_reactions": len(model.boundary),
        "exchanges": len(model.exchanges),
        "reactions_with_gpr": with_gpr,
        "thg_copies": sum(bool(re.match(r"THG_", i)) for i in ids),
        "gapfill_reactions": sum(i.startswith("GAPFILL_") for i in ids),
        "pathway_demands": sum(i.startswith("DM_") for i in ids),
        "metabolites_without_formula": sum(not m.formula for m in model.metabolites),
        "metabolites_without_charge": sum(m.charge is None for m in model.metabolites),
        "objective": objective,
        "objective_value_default_bounds": value,
    }


def validate(label, path, out_dir):
    sys.path.insert(0, "src")
    run_path("publication/ws1/run_build.py")["pin_solver"]()
    from thg_protocol.validation import load_model, validate_model

    start = time.time()
    model = load_model(path)
    if not getattr(model, "id", None):
        model.id = label
    summary = {
        "label": label,
        "path": str(path),
        "sha256": hashlib.sha256(Path(path).read_bytes()).hexdigest(),
        **describe(model),
    }
    report = validate_model(
        model,
        "final-standard",
        run_loop_detection=False,
        conservation_exclusions=EXCLUSIONS,
    )
    summary["seconds"] = round(time.time() - start, 1)
    (out_dir / f"{label}.json").write_text(
        json.dumps(report, indent=2, default=str) + "\n"
    )
    summary["checks"] = {c["id"]: c["status"] for c in report["checks"]}
    return summary


def main(out_dir, *pairs):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    jobs = [pair.split("=", 1) for pair in pairs]
    with ProcessPoolExecutor(len(jobs)) as pool:
        futures = {
            label: pool.submit(validate, label, path, out_dir)
            for label, path in jobs
        }
        summaries = {}
        for label, future in futures.items():
            try:
                summaries[label] = future.result()
            except Exception as error:  # noqa: BLE001 - one model must not stop the rest
                summaries[label] = {"label": label, "error": repr(error)}
            print(label, "done", flush=True)
    (out_dir / "summary.json").write_text(json.dumps(summaries, indent=2) + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
