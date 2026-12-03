"""Apply the corrected contractile pathway config to a reference and count
which added reactions can carry flux (find_blocked_reactions, FLUX_EPSILON).

Usage, from the repo root: python measure.py REFERENCE_JSON OUT_JSON
"""

from __future__ import annotations

import collections
import json
import sys
from runpy import run_path

sys.path.insert(0, "src")
run_path("publication/ws1/run_build.py")["pin_solver"]()

from cobra.flux_analysis import find_blocked_reactions  # noqa: E402
from cobra.io import model_from_dict  # noqa: E402

from thg_protocol.analysis.consistency import FLUX_EPSILON  # noqa: E402
from thg_protocol.pathway.workflow import implement_pathway  # noqa: E402

PATHWAYS = "files/pathways/endothelial"
CONFIG = f"{PATHWAYS}/config_glycocalyx_cytoskeleton_contractile.corrected.json"


def kind(reaction_id: str) -> str:
    if reaction_id.startswith("DM_"):
        return "DM"
    return "T" if reaction_id.startswith("T_") else "R"


def main(reference_path: str, out_path: str) -> None:
    with open(reference_path) as handle:
        reference = json.load(handle)
    with open(CONFIG) as handle:
        config = json.load(handle)
    with open(f"{PATHWAYS}/metabolite_id_database.json") as handle:
        id_database = json.load(handle)
    result = implement_pathway(reference, config, id_database)
    out = {
        "status": result["status"],
        "errors": result["errors"],
        "compartments_added": sorted(
            set(result["model"]["compartments"]) - set(reference["compartments"])
        ),
        "metabolites_added": result["metabolites_added"],
        "reactions_added": result["reactions_added"],
    }
    if result["status"] == "validated":
        model = model_from_dict(result["model"])
        ids = [reaction["id"] for reaction in config["reactions"]]
        blocked = set(
            find_blocked_reactions(
                model,
                reaction_list=model.reactions.get_by_any(ids),
                zero_cutoff=FLUX_EPSILON,
                processes=8,
            )
        )
        out["added_by_kind"] = dict(collections.Counter(map(kind, ids)))
        out["flux_capable_by_kind"] = dict(
            collections.Counter(kind(i) for i in ids if i not in blocked)
        )
        out["blocked"] = sorted(blocked)
        out["demands_flux_capable"] = sorted(
            i for i in ids if i.startswith("DM_") and i not in blocked
        )
    with open(out_path, "w") as handle:
        json.dump(out, handle, indent=1)
    print(
        {k: v for k, v in out.items() if k not in ("blocked", "demands_flux_capable")}
    )


if __name__ == "__main__":
    main(*sys.argv[1:3])
