"""Where the v8 default-bounds biomass gain comes from.

Optimizes the v8 reference (default bounds, Gurobi) as built, with the 2,123
Human Database reactions knocked out, and with a tested but rejected direction
rule: a reversible single-compartment reaction with a nucleoside triphosphate
on one side and Pi or PPi on the other, without water on the NTP side, is
restricted to the NTP-consuming direction. The rule is applied to the Human
Database reactions only, then to every reaction. Also lists the Human Database
reactions that carry flux in a parsimonious FBA optimum as built.

Usage, from the repo root, in the thg_standalone env:
    PYTHONPATH=src python \
        publication/manuscript/draft-v8-results/quality/biomass_check.py
"""

import hashlib
import json
from pathlib import Path

import cobra
from cobra.flux_analysis import pfba

ROOT = Path(__file__).resolve().parents[4]
REF = ROOT / (
    "runs/v8-reference/artifacts/export-reference/attempt-0001/thg-reference.json"
)
PLACEMENT = ROOT / (
    "runs/v8-reference/artifacts/add-human-database/attempt-0001/"
    "human-database-placement.json"
)
NTP = {"ATP", "GTP", "CTP", "UTP", "ITP", "dATP", "dGTP", "dCTP", "dTTP"}
PHOSPHATE = {"Pi", "PPi"}


def ntp_matches(model, hd_ids):
    """(reaction, sign) for reversible reactions the rejected NTP rule orients."""
    hits = []
    for reaction in model.reactions:
        if (
            not reaction.reversibility
            or reaction.boundary
            or len(reaction.compartments) > 1
        ):
            continue
        for sign in (-1, 1):
            left = {m.name for m, v in reaction.metabolites.items() if v * sign > 0}
            right = {m.name for m, v in reaction.metabolites.items() if v * sign < 0}
            if left & NTP and right & PHOSPHATE and "H2O" not in left:
                kind = (
                    "human_database"
                    if reaction.id in hd_ids
                    else "thg_copy"
                    if reaction.id.startswith("THG_")
                    else "human_gem"
                )
                hits.append((reaction, sign, kind))
                break
    return hits


def restrict(hits):
    for reaction, sign, _ in hits:
        if sign == -1:
            reaction.lower_bound = 0
        else:
            reaction.upper_bound = 0


def main() -> int:
    model = cobra.io.load_json_model(REF)
    model.solver = "gurobi"
    hd_ids = set(json.loads(PLACEMENT.read_text())["added"])
    hd = [r for r in model.reactions if r.id in hd_ids]
    out = {
        "model": str(REF.relative_to(ROOT)),
        "sha256": hashlib.sha256(REF.read_bytes()).hexdigest(),
        "biomass_as_built": model.slim_optimize(),
    }
    with model:
        for reaction in hd:
            reaction.knock_out()
        out["biomass_without_human_database"] = model.slim_optimize()

    solution = pfba(model)
    out["human_database_flux_at_optimum"] = [
        {
            "reaction": r.id,
            "flux": solution.fluxes[r.id],
            "equation": r.build_reaction_string(use_metabolite_names=True),
        }
        for r in sorted(hd, key=lambda r: -abs(solution.fluxes[r.id]))
        if abs(solution.fluxes[r.id]) > 1e-6
    ]

    hits = ntp_matches(model, hd_ids)
    with model:
        restrict([h for h in hits if h[2] == "human_database"])
        out["biomass_ntp_rule_human_database_only"] = model.slim_optimize()
    with model:
        restrict(hits)
        out["biomass_ntp_rule_all_reactions"] = model.slim_optimize()
    out["ntp_rule_matches"] = [
        {
            "reaction": r.id,
            "kind": kind,
            "name": r.name,
            "equation_ntp_consuming": r.build_reaction_string(use_metabolite_names=True)
            if sign == -1
            else "(written reverse) " + r.build_reaction_string(True),
        }
        for r, sign, kind in hits
    ]
    path = Path(__file__).with_name("biomass-check.json")
    path.write_text(json.dumps(out, indent=2) + "\n")
    scalars = {k: v for k, v in out.items() if not isinstance(v, list)}
    print(json.dumps(scalars, indent=1))
    print(
        "NTP rule matches by kind:",
        {
            k: sum(1 for *_, kk in hits if kk == k)
            for k in ("human_database", "human_gem", "thg_copy")
        },
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
