"""Why the v5 biomass optimum is below v4's (Task 7 Step 1).

For each reaction direction curation made irreversible, reopen it in v5 and
re-optimise biomass under default bounds. Then report the flux through the
curated reactions in a v4 pFBA optimum. Pinned Gurobi, as in the
validation pass.

Usage, from the repo root: python biomass_drop.py OUT_JSON
"""

import glob
import json
import sys
from runpy import run_path


def _latest(run: str, stage: str, name: str) -> str:
    return sorted(glob.glob(f"runs/{run}/artifacts/{stage}/attempt-*/{name}"))[-1]


def main(out: str) -> None:
    sys.path.insert(0, "src")
    run_path("publication/ws1/run_build.py")["pin_solver"]()
    import cobra

    m4 = cobra.io.load_json_model(
        _latest("draft-v4-reference", "export-reference", "thg-reference.json")
    )
    m5 = cobra.io.load_json_model(
        _latest("draft-v5-reference", "export-reference", "thg-reference.json")
    )
    curation = json.load(
        open(
            _latest(
                "draft-v5-reference", "curate-directions", "direction-curation.json"
            )
        )
    )
    v4_fluxes = cobra.flux_analysis.pfba(m4).fluxes
    rows = []
    for applied in curation["applied"]:
        rid = applied["reaction"]
        reaction = m5.reactions.get_by_id(rid)
        with m5:
            reaction.bounds = (-1000, 1000)
            reopened = m5.slim_optimize()
        rows.append(
            {
                "reaction": rid,
                "name": reaction.name,
                "sources": applied["sources"],
                "equation": reaction.build_reaction_string(use_metabolite_names=True),
                "v4_pfba_flux": float(v4_fluxes[rid]),
                "v5_biomass_if_reopened": reopened,
            }
        )
    with m5:
        for applied in curation["applied"]:
            m5.reactions.get_by_id(applied["reaction"]).bounds = (-1000, 1000)
        all_reopened = m5.slim_optimize()
    result = {
        "v4_biomass": m4.slim_optimize(),
        "v5_biomass": m5.slim_optimize(),
        "v5_biomass_all_reopened": all_reopened,
        "restoring": [
            r["reaction"]
            for r in rows
            if r["v5_biomass_if_reopened"] > m5.slim_optimize() + 1e-6
        ],
        "reactions": rows,
    }
    with open(out, "w") as handle:
        json.dump(result, handle, indent=1)
        handle.write("\n")
    print(json.dumps({k: v for k, v in result.items() if k != "reactions"}))


if __name__ == "__main__":
    main(sys.argv[1])
