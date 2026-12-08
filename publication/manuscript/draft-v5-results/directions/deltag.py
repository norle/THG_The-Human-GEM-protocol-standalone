"""eQuilibrator estimates of ΔrG'° and ΔrG'm for the curated reaction directions.

For every reaction made irreversible by direction curation (``beta1-curation.json``)
the equation is taken from the β1 model that was curated, oriented in the
curated direction (reversed when the report marks it ``reoriented``), and
estimated with component contribution (eQuilibrator API, default conditions:
pH 7.5, ionic strength 0.25 M, pMg 3, 298.15 K). ΔrG'm uses 1 mM for every
reactant except water. Protons are left to eQuilibrator's pH treatment.
Metabolites are mapped through their MetaNetX, ChEBI or KEGG annotation, in that
order. A transported solute (same chemical on both sides of a membrane) cancels,
so a transmembrane reaction is estimated by its chemistry alone and flagged;
membrane potential is not modelled.

Verdict, from ΔrG'm and its standard uncertainty σ:
  not estimable  a metabolite is unmapped, the mapped equation is unbalanced,
                 two model metabolites map to one compound (or to isomers
                 with one group decomposition, giving 0 ± 0), or σ > 1000 kJ/mol
                 (eQuilibrator's marker for groups it cannot decompose)
  favourable     ΔrG'm + 1.96σ < 0
  unfavourable   ΔrG'm - 1.96σ > 0
  uncertain      otherwise

Run in a separate env with ``equilibrator-api`` (not in thg_standalone), from
the repo root:
    python deltag.py beta1-curation.json BETA1_MODEL_JSON OUT_CSV
"""

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

from equilibrator_api import ComponentContribution, Reaction

PROTON = {"MNXM1", "MNXM01"}


def identifiers(annotation):
    def first(value):
        return value[0] if isinstance(value, list) else value

    keys = []
    if annotation.get("metanetx.chemical"):
        keys.append(f"metanetx.chemical:{first(annotation['metanetx.chemical'])}")
    if annotation.get("chebi"):
        keys.append(f"chebi:{first(annotation['chebi'])}")
    kegg = annotation.get("kegg.compound") or annotation.get("kegg")
    if kegg:
        keys.append(f"kegg:{first(kegg)}")
    return keys


def compound(cc, annotation, cache):
    for key in identifiers(annotation):
        if key not in cache:
            cache[key] = cc.get_compound(key)
        if cache[key] is not None:
            return key, cache[key]
    return None, None


def main():
    report = json.loads(Path(sys.argv[1]).read_text())
    model = json.loads(Path(sys.argv[2]).read_text())
    out = Path(sys.argv[3])
    metabolites = {item["id"]: item for item in model["metabolites"]}
    reactions = {item["id"]: item for item in model["reactions"]}
    cc = ComponentContribution()
    cache = {}
    rows = []
    for change in report["applied"]:
        identifier = change["reaction"]
        reaction = reactions[identifier]
        sign = -1 if change["reoriented"] else 1
        stoichiometry = defaultdict(float)
        unmapped = []
        compartments = set()
        names = {}
        for met_id, coefficient in reaction["metabolites"].items():
            metabolite = metabolites[met_id]
            compartments.add(metabolite["compartment"])
            annotation = metabolite.get("annotation", {})
            mnx = annotation.get("metanetx.chemical")
            if (mnx[0] if isinstance(mnx, list) else mnx) in PROTON:
                continue
            key, found = compound(cc, annotation, cache)
            if found is None:
                unmapped.append(metabolite["name"])
                continue
            stoichiometry[key] += sign * coefficient
            names[key] = (found, metabolite["name"])
        row = {
            "reaction": identifier,
            "name": reaction.get("name", ""),
            "source": ";".join(change["sources"]),
            "reoriented": change["reoriented"],
            "transmembrane": len(compartments) > 1,
            "curated_equation": "",
            "dG0_prime_kJ_mol": "",
            "dGm_prime_kJ_mol": "",
            "sigma_kJ_mol": "",
            "balanced": "",
            "verdict": "not estimable" if unmapped else "",
            "unmapped": "; ".join(unmapped),
        }
        stoichiometry = {k: v for k, v in stoichiometry.items() if abs(v) > 1e-12}
        left = [f"{-v:g} {names[k][1]}" for k, v in stoichiometry.items() if v < 0]
        right = [f"{v:g} {names[k][1]}" for k, v in stoichiometry.items() if v > 0]
        row["curated_equation"] = " + ".join(left) + " --> " + " + ".join(right)
        if not unmapped:
            equation = Reaction({names[k][0]: v for k, v in stoichiometry.items()})
            row["balanced"] = equation.is_balanced(ignore_atoms=("H",))
            standard = cc.standard_dg_prime(equation)
            physiological = cc.physiological_dg_prime(equation)
            mean = physiological.value.m_as("kJ/mol")
            sigma = physiological.error.m_as("kJ/mol")
            row["dG0_prime_kJ_mol"] = round(standard.value.m_as("kJ/mol"), 1)
            row["dGm_prime_kJ_mol"] = round(mean, 1)
            row["sigma_kJ_mol"] = round(sigma, 1)
            # Isomers that component contribution cannot tell apart (same
            # compound, or same group decomposition) give exactly 0 ± 0.
            conflated = len({names[k][0].id for k in stoichiometry}) < len(
                stoichiometry
            ) or (abs(mean) < 1e-3 and sigma < 1e-3)
            if conflated or not row["balanced"] or sigma > 1000:
                row["verdict"] = "not estimable"
            elif mean + 1.96 * sigma < 0:
                row["verdict"] = "favourable"
            elif mean - 1.96 * sigma > 0:
                row["verdict"] = "unfavourable"
            else:
                row["verdict"] = "uncertain"
        rows.append(row)
    with out.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    conditions = {
        "p_h": str(cc.p_h),
        "ionic_strength": str(cc.ionic_strength),
        "p_mg": str(cc.p_mg),
        "temperature": str(cc.temperature),
    }
    print(json.dumps(conditions))
    for row in rows:
        print(
            row["reaction"],
            row["source"],
            row["verdict"],
            row["dGm_prime_kJ_mol"],
            row["sigma_kJ_mol"],
            row["unmapped"],
        )


if __name__ == "__main__":
    main()
