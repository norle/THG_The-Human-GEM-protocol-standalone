"""Biomass optimum with each curated direction reopened, on one build.

Adapted from ``draft-v5-results/quality/biomass_drop.py``: takes the run
directory instead of hardcoded v4/v5 runs and drops the v4 pFBA column. For
each reaction ``curate-directions`` made one-way, reopen it on the final
reference and re-optimise biomass under default bounds. Pinned Gurobi, as in
the validation pass.

Usage, from the repo root:
    python biomass_reopen.py RUN_DIR OUT_JSON
"""

import json
import sys
from pathlib import Path
from runpy import run_path


def _latest(run: Path, stage: str, name: str) -> Path:
    return sorted((run / "artifacts" / stage).glob(f"attempt-*/{name}"))[-1]


def main(run: str, out: str) -> None:
    sys.path.insert(0, "src")
    run_path("publication/ws1/run_build.py")["pin_solver"]()
    import cobra

    run_dir = Path(run)
    model = cobra.io.load_json_model(
        _latest(run_dir, "export-reference", "thg-reference.json")
    )
    curation = json.loads(
        _latest(run_dir, "curate-directions", "direction-curation.json").read_text()
    )
    baseline = model.slim_optimize()
    rows = []
    for applied in curation["applied"]:
        reaction = model.reactions.get_by_id(applied["reaction"])
        with model:
            reaction.bounds = (-1000, 1000)
            reopened = model.slim_optimize()
        rows.append(
            {
                "reaction": reaction.id,
                "name": reaction.name,
                "sources": applied["sources"],
                "reoriented": applied.get("reoriented", False),
                "bounds": [reaction.lower_bound, reaction.upper_bound],
                "equation": reaction.build_reaction_string(use_metabolite_names=True),
                "biomass_if_reopened": reopened,
            }
        )
    with model:
        for applied in curation["applied"]:
            model.reactions.get_by_id(applied["reaction"]).bounds = (-1000, 1000)
        all_reopened = model.slim_optimize()
    result = {
        "run": run,
        "curated": len(rows),
        "biomass": baseline,
        "biomass_all_reopened": all_reopened,
        "restoring": [
            r["reaction"] for r in rows if r["biomass_if_reopened"] > baseline + 1e-6
        ],
        "reactions": rows,
    }
    Path(out).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "reactions"}))


if __name__ == "__main__":
    main(*sys.argv[1:3])
